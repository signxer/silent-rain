import AppKit
import Foundation

/// Bound the wait for this app's own child, including engines that ignore SIGTERM.
@MainActor
final class EngineShutdown {
    private let child: Process
    private let start: ContinuousClock.Instant
    private var sentTerminate = false

    init(_ child: Process, start: ContinuousClock.Instant = .now) {
        self.child = child
        self.start = start
    }

    func finished(at now: ContinuousClock.Instant = .now) -> Bool {
        guard child.isRunning else { return true }
        let elapsed = start.duration(to: now)
        if elapsed >= .seconds(11) {
            force()
            return true
        }
        if !sentTerminate && elapsed >= .seconds(10) {
            sentTerminate = true
            child.terminate()
        }
        return false
    }

    func force() {
        let pid = child.processIdentifier
        if pid > 0 && child.isRunning { Darwin.kill(pid, SIGKILL) }
    }
}

@MainActor
final class EngineClient: ObservableObject {
    struct RPCError: LocalizedError {
        let message: String
        var errorDescription: String? { message }
    }

    enum State {
        case stopped, starting, ready, failed
    }

    @Published private(set) var state = State.stopped
    @Published private(set) var version = "—"

    var onEvent: ((String, [String: Any]) -> Void)?
    var onExit: ((String) -> Void)?
    private var process: Process?
    private var pipes: (input: Pipe, output: Pipe, error: Pipe)?
    private var generation = UUID()
    private var nextID = 0
    private var pending: [Int: (Result<[String: Any], Error>) -> Void] = [:]
    private var buffer = Data()
    // A busy engine can fill its input pipe. Keep writes in order off the UI thread.
    private let writer = DispatchQueue(label: "com.moisten.engine.input")

    func start() async throws {
        guard state != .ready else { return }
        guard let target = EngineLocator.resolve() else {
            state = .failed
            throw RPCError(message: "未找到内置学习引擎")
        }

        state = .starting
        let token = UUID()
        generation = token
        buffer.removeAll()
        let child = Process()
        let input = Pipe(), output = Pipe(), error = Pipe()
        child.executableURL = target.executable
        child.arguments = target.arguments
        var environment = ProcessInfo.processInfo.environment
        environment["PYTHONUNBUFFERED"] = "1"
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        child.environment = environment
        child.standardInput = input
        child.standardOutput = output
        child.standardError = error

        output.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil }
            DispatchQueue.main.async {
                guard let self, self.generation == token else { return }
                if data.isEmpty {
                    self.didExit()
                } else {
                    self.consume(data)
                }
            }
        }
        error.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil }
            // Diagnostics are kept off the user-facing log.
            try? FileHandle.standardError.write(contentsOf: data)
        }

        do {
            try child.run()
            process = child
            pipes = (input, output, error)
            let response = try await request("engine.version", timeout: 15)
            guard state == .starting else { return }
            version = response["version"] as? String ?? "—"
            state = .ready
        } catch {
            state = .failed
            if child.isRunning { child.terminate() }
            throw error
        }
    }

    func request(_ method: String, _ params: [String: Any] = [:],
                 timeout: TimeInterval = 15) async throws -> [String: Any] {
        guard state != .stopped, let pipe = pipes?.input else { throw RPCError(message: "学习引擎未连接") }
        nextID += 1
        let id = nextID
        let request: [String: Any] = ["jsonrpc": "2.0", "id": id, "method": method, "params": params]
        var bytes = try JSONSerialization.data(withJSONObject: request)
        bytes.append(0x0A)
        return try await withCheckedThrowingContinuation { continuation in
            pending[id] = { continuation.resume(with: $0) }
            writer.async { [weak self, bytes] in
                do {
                    try pipe.fileHandleForWriting.write(contentsOf: bytes)
                } catch {
                    DispatchQueue.main.async { [weak self] in
                        self?.pending.removeValue(forKey: id)?(.failure(error))
                    }
                }
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + timeout) { [weak self] in
                self?.pending.removeValue(forKey: id)?(.failure(RPCError(message: "学习引擎响应超时")))
            }
        }
    }

    // AppKit may already be running its termination loop. Neither the shutdown
    // request nor closing stdin should wait for a reply on the main queue.
    func beginShutdown() -> Process? {
        guard let child = process, child.isRunning else { return nil }
        guard state != .stopped else { return child }
        state = .stopped
        if let input = pipes?.input.fileHandleForWriting {
            writer.async {
                let line = #"{"jsonrpc":"2.0","id":0,"method":"engine.shutdown"}"# + "\n"
                try? input.write(contentsOf: Data(line.utf8))
                try? input.close()
            }
        }
        return child
    }

    func forceShutdown() {
        state = .stopped
        if let process { EngineShutdown(process).force() }
        process = nil
    }

    private func didExit() {
        pipes = nil
        process = nil
        let message = "学习引擎已退出"
        let callbacks = pending.values
        pending.removeAll()
        for callback in callbacks { callback(.failure(RPCError(message: message))) }
        guard state != .stopped else { return }
        state = .failed
        onExit?(message)
    }

    private func consume(_ data: Data) {
        buffer.append(data)
        while let end = buffer.firstIndex(of: 0x0A) {
            let line = Data(buffer[..<end])
            buffer.removeSubrange(...end)
            guard let object = try? JSONSerialization.jsonObject(with: line) as? [String: Any] else { continue }
            if let id = object["id"] as? Int {
                let callback = pending.removeValue(forKey: id)
                if let error = object["error"] as? [String: Any] {
                    callback?(.failure(RPCError(message: error["message"] as? String ?? "引擎操作失败")))
                } else {
                    callback?(.success(object["result"] as? [String: Any] ?? [:]))
                }
            } else if let method = object["method"] as? String {
                onEvent?(method, object["params"] as? [String: Any] ?? [:])
            }
        }
    }
}
