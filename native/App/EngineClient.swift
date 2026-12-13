import AppKit
import CryptoKit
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

@MainActor
final class UpdateInstaller: ObservableObject {
    @Published private(set) var progress: Double = 0
    @Published private(set) var status: String = ""
    @Published private(set) var failed: String?
    @Published private(set) var failureID = 0


    nonisolated static func nativeArchive(_ url: String, version: String) -> URL? {
        guard version.range(of: #"^[0-9]+(?:\.[0-9]+){1,2}$"#, options: .regularExpression) != nil else { return nil }
        let root = "https://github.com/signxer/Moisten/releases/download/"
        let file = "Moisten-\(version)-native-macOS.zip"
        guard ["v", "native-v"].contains(where: { url == root + $0 + version + "/" + file }) else { return nil }
        return URL(string: url)
    }

    func install(from url: String, expectedVersion: String, digest: String, size: Int) {
        failed = nil
        progress = 0
        status = ""
        let app = Bundle.main.bundleURL
        guard Self.isWritableInstallation(app) else {
            fail("当前位置不可更新。请退出应用，将 Moisten 拖到「应用程序」或个人应用程序文件夹后再试。")
            return
        }
        guard let link = Self.nativeArchive(url, version: expectedVersion),
              Bundle.main.bundleIdentifier == "com.moisten.native" else {
            fail("请从原生 Moisten.app 安装更新")
            return
        }
        download(link, version: expectedVersion, digest: digest, size: size)
    }

    nonisolated static func isWritableInstallation(_ url: URL) -> Bool {
        let values = try? url.resourceValues(forKeys: [.volumeIsReadOnlyKey, .isSymbolicLinkKey])
        return values?.volumeIsReadOnly == false && values?.isSymbolicLink == false
            && !url.pathComponents.contains("AppTranslocation")
            && FileManager.default.isWritableFile(atPath: url.deletingLastPathComponent().path)
    }

    private func download(_ link: URL, version: String, digest: String, size: Int) {
        let app = Bundle.main.bundleURL
        status = "正在下载更新包…"
        Task {
            let temp = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".zip")
            defer { try? FileManager.default.removeItem(at: temp) }
            do {
                try await ArchiveTransfer.download(link, size: size, digest: digest, destination: temp) { source, fraction in
                    await MainActor.run {
                        self.progress = fraction * 0.9
                        self.status = fraction == 1 ? "正在验证更新包…" :
                            "\(source.rawValue) · 正在下载更新包 \(Int(fraction * 100))%"
                    }
                }
                status = "正在安装更新…"
                try await Task.detached(priority: .userInitiated) {
                    try Self.replaceApp(at: app, with: temp, expectedVersion: version)
                }.value
                progress = 1
                status = "安装完成，正在重新启动…"
                Self.scheduleTermination()
            } catch {
                fail(error.localizedDescription)
            }
        }
    }

    // Leave the updater task before AppKit enters its nested termination loop.
    // A dispatch back to the main queue would still occupy the same executor.
    static func scheduleTermination(_ terminate: @escaping @MainActor @Sendable () -> Void = {
        NSApplication.shared.terminate(nil)
    }) {
        RunLoop.main.perform {
            MainActor.assumeIsolated { terminate() }
        }
    }

    nonisolated static func verifyArchive(_ file: URL, digest: String, size: Int) throws {
        let data = try Data(contentsOf: file, options: .mappedIfSafe)
        guard size > 0, data.count == size,
              SHA256.hash(data: data).map({ String(format: "%02x", $0) }).joined() == digest else {
            throw EngineClient.RPCError(message: "文件大小或 SHA-256 校验失败，原有应用未更改。请重新下载。")
        }
    }

    private func fail(_ message: String) {
        failed = message
        failureID += 1
    }

    nonisolated static func replaceApp(at currentApp: URL, with archive: URL,
                                       expectedVersion: String,
                                       relaunch: (URL) throws -> Void = scheduleRelaunch) throws {
        let fm = FileManager.default
        let work = try fm.url(for: .itemReplacementDirectory, in: .userDomainMask,
                              appropriateFor: currentApp, create: true)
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

        // Swap on the same volume. There is no interval with a missing Moisten.app.
        try exchange(currentApp, newApp)
        do {
            try relaunch(currentApp)
        } catch {
            do {
                try exchange(currentApp, newApp)
            } catch {
                retainBackup = true
                throw EngineClient.RPCError(message: "还原失败。原有应用保存在 \(newApp.path)")
            }
            throw error
        }
    }

    private nonisolated static func exchange(_ installed: URL, _ backup: URL) throws {
        let result = installed.withUnsafeFileSystemRepresentation { a in
            backup.withUnsafeFileSystemRepresentation { b in
                renamex_np(a, b, UInt32(RENAME_SWAP))
            }
        }
        if result != 0 { throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO) }
    }

    private nonisolated static func runProcess(_ path: String, _ args: [String]) throws {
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

    private nonisolated static func scheduleRelaunch(_ app: URL) throws {
        // LaunchServices can otherwise give focus back to the instance that is quitting.
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/bin/sh")
        process.arguments = ["-c", """
            count=0
            while kill -0 "$1" 2>/dev/null; do
                [ "$count" -lt 150 ] || exit 1
                sleep 1
                count=$((count+1))
            done
            exec /usr/bin/open "$2"
            """, "Moisten", String(ProcessInfo.processInfo.processIdentifier), app.path]
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        try process.run()
    }
}

/// 更新信息（对应引擎 update.check 的返回）
struct UpdateInfo {
    var current: String = ""
    var latest: String = ""
    var needsUpdate: Bool = false
    var notes: String = ""
    var digest = ""
    var size = 0
    var preferredDownloadURL: String?

    init(from dict: [String: Any]) {
        current = dict["current"] as? String ?? ""
        latest = dict["latest"] as? String ?? ""
        needsUpdate = dict["needs_update"] as? Bool ?? false
        notes = dict["notes"] as? String ?? ""
        if let list = dict["assets"] as? [[String: Any]],
           let zip = list.first(where: { $0["name"] as? String == "macOS-zip" }),
           let url = zip["url"] as? String, let sha = zip["sha256"] as? String,
           let bytes = zip["size"] as? Int, bytes > 0, sha.count == 64,
           UpdateInstaller.nativeArchive(url, version: latest) != nil {
            preferredDownloadURL = url
            digest = sha
            size = bytes
        }
    }
}
