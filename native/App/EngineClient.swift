import AppKit
import Foundation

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
        guard let pipe = pipes?.input else { throw RPCError(message: "学习引擎未连接") }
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

    func shutdown() async {
        guard let child = process else { return }
        state = .stopped
        _ = try? await request("engine.shutdown", timeout: 3)
        try? pipes?.input.fileHandleForWriting.close()
        for _ in 0..<1100 where child.isRunning {
            try? await Task.sleep(for: .milliseconds(100))
        }
        if child.isRunning { child.terminate() }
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

@MainActor
final class UpdateInstaller: ObservableObject {
    @Published private(set) var progress: Double = 0
    @Published private(set) var status: String = ""
    @Published private(set) var failed: String?

    private var observation: NSKeyValueObservation?

    nonisolated static func nativeArchive(_ url: String, version: String) -> URL? {
        guard version.range(of: #"^[0-9]+(?:\.[0-9]+){1,2}$"#, options: .regularExpression) != nil else { return nil }
        let root = "https://github.com/signxer/Moisten/releases/download/"
        let file = "Moisten-\(version)-native-macOS.zip"
        guard ["v", "native-v"].contains(where: { url == root + $0 + version + "/" + file }) else { return nil }
        return URL(string: url)
    }

    func install(from url: String, expectedVersion: String) {
        guard let link = Self.nativeArchive(url, version: expectedVersion),
              Bundle.main.bundleIdentifier == "com.moisten.native" else {
            failed = "请从原生 Moisten.app 安装更新"
            return
        }
        let currentApp = Bundle.main.bundleURL
        status = "正在下载…"
        progress = 0
        failed = nil

        let task = URLSession.shared.downloadTask(with: link) { [weak self] temp, response, error in
            guard let self else { return }
            guard error == nil, let temp,
                  let response = response as? HTTPURLResponse, response.statusCode == 200 else {
                let reason = error?.localizedDescription ?? "服务器没有返回更新包"
                DispatchQueue.main.async { self.fail("下载失败：\(reason)") }
                return
            }
            DispatchQueue.main.async { self.status = "正在验证更新包…" }
            do {
                try self.replaceApp(at: currentApp, with: temp, expectedVersion: expectedVersion)
                DispatchQueue.main.async {
                    self.observation = nil
                    self.progress = 1
                    self.status = "安装完成"
                    self.relaunchApp(currentApp)
                }
            } catch {
                DispatchQueue.main.async { self.fail(error.localizedDescription) }
            }
        }
        observation = task.progress.observe(\.fractionCompleted, options: [.new]) { [weak self] _, change in
            guard let fraction = change.newValue else { return }
            DispatchQueue.main.async {
                if self?.status == "正在下载…" {
                    self?.progress = min(0.9, max(0, fraction * 0.9))
                }
            }
        }
        task.resume()
    }

    private func fail(_ message: String) {
        observation = nil
        failed = message
    }

    private nonisolated func replaceApp(at currentApp: URL, with archive: URL,
                                        expectedVersion: String) throws {
        let fm = FileManager.default
        let work = try fm.url(for: .itemReplacementDirectory, in: .userDomainMask,
                              appropriateFor: currentApp, create: true)
        let backup = work.appendingPathComponent("backup.app")
        var retainBackup = false
        defer { if !retainBackup { try? fm.removeItem(at: work) } }

        try runProcess("/usr/bin/ditto", ["-x", "-k", archive.path, work.path])
        let contents = try fm.contentsOfDirectory(at: work, includingPropertiesForKeys: [.isSymbolicLinkKey])
        let apps = contents.filter { $0.pathExtension == "app" }
        guard apps.count == 1, let newApp = apps.first,
              try newApp.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink == false,
              let bundle = Bundle(url: newApp),
              bundle.bundleIdentifier == "com.moisten.native",
              bundle.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String == expectedVersion,
              fm.isExecutableFile(atPath: newApp.appendingPathComponent("Contents/MacOS/MoistenNative").path),
              fm.isExecutableFile(atPath: newApp.appendingPathComponent("Contents/Resources/engine/MoistenEngine").path) else {
            throw EngineClient.RPCError(message: "更新包中的原生应用不完整或版本不匹配")
        }
        try runProcess("/usr/bin/codesign", ["--verify", "--deep", "--strict", newApp.path])

        try fm.moveItem(at: currentApp, to: backup)
        do {
            try fm.moveItem(at: newApp, to: currentApp)
        } catch {
            do {
                try fm.moveItem(at: backup, to: currentApp)
            } catch {
                retainBackup = true
                throw EngineClient.RPCError(message: "还原失败。原有应用保存在 \(backup.path)")
            }
            throw error
        }
    }

    private nonisolated func runProcess(_ path: String, _ args: [String]) throws {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: path)
        p.arguments = args
        try p.run()
        p.waitUntilExit()
        if p.terminationStatus != 0 {
            throw NSError(domain: "Moisten", code: Int(p.terminationStatus),
                          userInfo: [NSLocalizedDescriptionKey: "\(path) 退出码 \(p.terminationStatus)"])
        }
    }

    private func relaunchApp(_ app: URL) {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        p.arguments = ["-n", app.path]
        p.terminationHandler = { [weak self] process in
            DispatchQueue.main.async {
                if process.terminationStatus == 0 {
                    NSApplication.shared.terminate(nil)
                } else {
                    self?.fail("更新已安装，请重新打开润物")
                }
            }
        }
        do {
            try p.run()
        } catch {
            fail("更新已安装，请重新打开润物")
        }
    }
}

/// 更新信息（对应引擎 update.check 的返回）
struct UpdateInfo {
    var current: String = ""
    var latest: String = ""
    var needsUpdate: Bool = false
    var notes: String = ""
    var assets: [(name: String, url: String)] = []

    init(from dict: [String: Any]) {
        current = dict["current"] as? String ?? ""
        latest = dict["latest"] as? String ?? ""
        needsUpdate = dict["needs_update"] as? Bool ?? false
        notes = dict["notes"] as? String ?? ""
        if let list = dict["assets"] as? [[String: Any]] {
            assets = list.compactMap { a in
                guard let n = a["name"] as? String, let u = a["url"] as? String
                else { return nil }
                return (n, u)
            }
        }
    }

    var preferredDownloadURL: String? {
        assets.first(where: { $0.name == "macOS-zip" })?.url
    }
}
