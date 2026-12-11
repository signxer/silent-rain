import Foundation
import AppKit

/// 与 Python 引擎通信的 JSON-RPC 2.0 客户端。
///
/// 设计要点：
/// - 引擎是**子进程**，通过 stdin 发请求、stdout 读响应/事件 —— 崩溃不影响 UI；
/// - stdout 只用于协议，调试信息走 stderr，避免污染 JSON 流；
/// - 事件（无 id）通过 `onEvent` 回调上抛，供 UI 实时更新日志/进度。
final class EngineClient: ObservableObject {
    struct RPCError: LocalizedError {
        let code: Int
        let message: String
        var errorDescription: String? { "引擎错误 \(code): \(message)" }
    }

    enum State: String {
        case stopped, starting, ready, failed
    }

    /// 引擎推送的事件
    enum Event {
        case log(level: String, text: String)
        case progress(done: Int, total: Int)
        case unknown(method: String, params: [String: Any])
    }

    @Published private(set) var state: State = .stopped
    @Published private(set) var version: String = "—"
    @Published private(set) var capabilities: [String] = []
    @Published private(set) var recentLogs: [String] = []
    @Published private(set) var progressDone: Int = 0
    @Published private(set) var progressTotal: Int = 0

    var onEvent: ((Event) -> Void)?

    private var process: Process?
    private var stdinPipe: Pipe?
    private var stdoutPipe: Pipe?
    private var stderrPipe: Pipe?
    private var nextID = 1
    private var pending: [Int: (Result<Any, Error>) -> Void] = [:]
    private let lock = NSLock()
    private var buffer = Data()

    // MARK: - 生命周期

    /// 启动引擎子进程。
    /// - Parameter executable: 引擎可执行路径（打包后指向内置 python 脚本封装）。
    func start(executable: URL, launcher: String = "/usr/bin/env",
               arguments: [String]) {
        guard state == .stopped || state == .failed else { return }
        state = .starting

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: launcher)
        proc.arguments = [executable.path] + arguments
        proc.environment = Self.engineEnvironment()

        let inPipe = Pipe(), outPipe = Pipe(), errPipe = Pipe()
        proc.standardInput = inPipe
        proc.standardOutput = outPipe
        proc.standardError = errPipe

        outPipe.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            guard !data.isEmpty else { return }
            self?.consume(data)
        }
        errPipe.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            guard !data.isEmpty, let text = String(data: data, encoding: .utf8) else { return }
            // stderr 是引擎的调试输出，转成日志事件
            self?.appendLog(text.trimmingCharacters(in: .whitespacesAndNewlines))
        }
        proc.terminationHandler = { [weak self] p in
            DispatchQueue.main.async {
                guard let self else { return }
                if self.state != .stopped { self.state = .failed }
                self.appendLog("引擎退出，code=\(p.terminationStatus)")
            }
        }

        FileHandle.standardError.write(
            "[Moisten] 启动引擎: \(launcher) \(proc.arguments?.joined(separator: " ") ?? "")\n"
                .data(using: .utf8)!)
        do {
            try proc.run()
        } catch {
            state = .failed
            appendLog("引擎启动失败: \(error.localizedDescription)")
            FileHandle.standardError.write(
                "[Moisten] 引擎启动失败: \(error.localizedDescription) path=\(executable.path)\n"
                    .data(using: .utf8)!)
            return
        }

        process = proc
        stdinPipe = inPipe
        stdoutPipe = outPipe
        stderrPipe = errPipe
    }

    /// 找不到引擎时调用：给出明确提示，避免界面停在"未启动"却无说明。
    func reportMissingEngine() {
        state = .failed
        appendLog("未找到引擎可执行文件。请确认 .app 内含 "
                  + "Contents/Resources/engine/MoistenEngine，"
                  + "或在 native/ 下执行 swift build 与引擎构建脚本。")
    }

    func stop() {
        call("engine.shutdown", params: [:]) { _ in }
        process?.terminate()
        process = nil
        stdinPipe = nil
        stdoutPipe = nil
        stderrPipe = nil
        state = .stopped
    }

    /// 探活 + 读取版本，确认链路可用
    func handshake() {
        call("engine.version", params: [:]) { [weak self] result in
            guard let self else { return }
            if case .success(let value) = result,
               let dict = value as? [String: Any],
               let v = dict["version"] as? String {
                DispatchQueue.main.async {
                    self.version = v
                    self.state = .ready
                }
                self.call("engine.capabilities", params: [:]) { r in
                    if case .success(let v) = r, let d = v as? [String: Any],
                       let feats = d["features"] as? [String] {
                        DispatchQueue.main.async { self.capabilities = feats }
                    }
                }
            } else {
                DispatchQueue.main.async {
                    self.state = .failed
                    self.appendLog("握手失败：无法读取引擎版本")
                }
            }
        }
    }

    // MARK: - RPC

    func call(_ method: String, params: [String: Any],
              completion: @escaping (Result<Any, Error>) -> Void) {
        guard let stdinPipe else {
            completion(.failure(RPCError(code: -1, message: "引擎未启动")))
            return
        }
        lock.lock()
        let id = nextID
        nextID += 1
        pending[id] = completion
        lock.unlock()

        let request: [String: Any] = [
            "jsonrpc": "2.0", "id": id, "method": method, "params": params,
        ]
        guard let data = try? JSONSerialization.data(withJSONObject: request),
              var line = String(data: data, encoding: .utf8) else {
            completion(.failure(RPCError(code: -2, message: "请求序列化失败")))
            return
        }
        line += "\n"
        stdinPipe.fileHandleForWriting.write(Data(line.utf8))
    }

    // MARK: - 业务调用

    /// 初始化引擎浏览器（首次可能较慢：下载 Chromium）
    func initLearner(headless: Bool, browser: String,
                     completion: @escaping (Result<Void, Error>) -> Void) {
        call("learner.init",
             params: ["headless": headless, "browser": browser,
                      "timeout": 300]) { result in
            switch result {
            case .success:
                DispatchQueue.main.async { completion(.success(())) }
            case .failure(let err):
                DispatchQueue.main.async { completion(.failure(err)) }
            }
        }
    }

    /// 查询学时
    func fetchStudyHours(completion: @escaping (Result<StudyHours, Error>) -> Void) {
        call("learner.study_hours", params: ["force": false]) { result in
            switch result {
            case .success(let value):
                guard let dict = value as? [String: Any] else {
                    completion(.failure(RPCError(code: -3, message: "学时返回格式异常")))
                    return
                }
                let hours = StudyHours(from: dict)
                DispatchQueue.main.async { completion(.success(hours)) }
            case .failure(let err):
                DispatchQueue.main.async { completion(.failure(err)) }
            }
        }
    }

    /// 关闭引擎浏览器
    func closeLearner() {
        call("learner.close", params: [:]) { _ in }
    }

    /// 手动模式：按 URL 学习（长任务，进度走事件流）
    func learnURLs(_ urls: [String], workers: Int,
                   completion: @escaping (Result<Void, Error>) -> Void) {
        guard !urls.isEmpty else {
            completion(.failure(RPCError(code: -4, message: "请至少输入一个 URL")))
            return
        }
        call("learner.learn_urls",
             params: ["urls": urls, "workers": workers]) { result in
            switch result {
            case .success: DispatchQueue.main.async { completion(.success(())) }
            case .failure(let e): DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    /// 请求中止当前学习任务
    func cancelLearning() {
        call("learner.cancel", params: [:]) { _ in }
    }

    /// 读配置
    func loadConfig(completion: @escaping (Result<[String: Any], Error>) -> Void) {
        call("config.get", params: [:]) { result in
            switch result {
            case .success(let v):
                let cfg = (v as? [String: Any])?["config"] as? [String: Any] ?? [:]
                DispatchQueue.main.async { completion(.success(cfg)) }
            case .failure(let e):
                DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    /// 写配置（引擎侧合并写入，不会清掉其它字段）
    func saveConfig(_ config: [String: Any],
                    completion: @escaping (Result<Void, Error>) -> Void) {
        call("config.set", params: ["config": config]) { result in
            switch result {
            case .success: DispatchQueue.main.async { completion(.success(())) }
            case .failure(let e): DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    /// 检查更新
    func checkUpdate(completion: @escaping (Result<UpdateInfo, Error>) -> Void) {
        call("update.check", params: [:]) { result in
            switch result {
            case .success(let v):
                guard let d = v as? [String: Any] else {
                    completion(.failure(RPCError(code: -5, message: "更新信息格式异常")))
                    return
                }
                DispatchQueue.main.async { completion(.success(UpdateInfo(from: d))) }
            case .failure(let e):
                DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    /// 自动模式：按标签学习
    func learnAuto(phase: String, tags: [String], workers: Int, target: Double,
                   completion: @escaping (Result<Void, Error>) -> Void) {
        call("learner.learn_auto",
             params: ["phase": phase, "tags": tags,
                      "workers": workers, "target": target]) { result in
            switch result {
            case .success: DispatchQueue.main.async { completion(.success(())) }
            case .failure(let e): DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    /// 下发考试设置
    func applyExamSettings(_ settings: [String: Any],
                           completion: @escaping (Result<Void, Error>) -> Void) {
        call("learner.apply_exam_settings", params: ["settings": settings]) { result in
            switch result {
            case .success: DispatchQueue.main.async { completion(.success(())) }
            case .failure(let e): DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    /// 登录
    func login(username: String, password: String, autoLogin: Bool,
               completion: @escaping (Result<String, Error>) -> Void) {
        call("learner.login",
             params: ["username": username, "password": password,
                      "auto_login": autoLogin]) { result in
            switch result {
            case .success(let v):
                let name = (v as? [String: Any])?["user"] as? String ?? ""
                DispatchQueue.main.async { completion(.success(name)) }
            case .failure(let e):
                DispatchQueue.main.async { completion(.failure(e)) }
            }
        }
    }

    // MARK: - 解析 stdout

    private func consume(_ data: Data) {

        lock.lock()
        buffer.append(data)
        // 按行切分（引擎保证一行一个 JSON）
        var lines: [String] = []
        while let idx = buffer.firstIndex(of: 0x0A) {
            let slice = buffer[buffer.startIndex..<idx]
            if let s = String(data: Data(slice), encoding: .utf8),
               !s.trimmingCharacters(in: .whitespaces).isEmpty {
                lines.append(s)
            }
            buffer.removeSubrange(buffer.startIndex...idx)
        }
        lock.unlock()

        for line in lines { handleLine(line) }
    }

    private func handleLine(_ line: String) {

        guard let data = line.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        else { return }

        // 事件：有 method、无 id
        if let method = obj["method"] as? String, obj["id"] == nil {
            let params = obj["params"] as? [String: Any] ?? [:]
            if method == "engine.log" {
                let text = params["text"] as? String ?? ""
                let level = params["level"] as? String ?? "info"
                DispatchQueue.main.async {
                    self.appendLog(text)
                    self.onEvent?(.log(level: level, text: text))
                }
            } else if method == "engine.progress" {
                let done = params["done"] as? Int ?? 0
                let total = params["total"] as? Int ?? 0
                DispatchQueue.main.async {
                    self.progressDone = done
                    self.progressTotal = total
                    self.onEvent?(.progress(done: done, total: total))
                }
            } else {
                DispatchQueue.main.async {
                    self.onEvent?(.unknown(method: method, params: params))
                }
            }
            return
        }

        // 响应
        guard let id = obj["id"] as? Int else { return }
        lock.lock()
        let cb = pending.removeValue(forKey: id)
        lock.unlock()
        guard let cb else { return }

        if let err = obj["error"] as? [String: Any] {
            let code = err["code"] as? Int ?? -1
            let msg = err["message"] as? String ?? "未知错误"
            DispatchQueue.main.async { cb(.failure(RPCError(code: code, message: msg))) }
        } else {
            let result = obj["result"] ?? [:]
            DispatchQueue.main.async { cb(.success(result)) }
        }
    }

    private func appendLog(_ text: String) {
        guard !text.isEmpty else { return }
        recentLogs.append(text)
        if recentLogs.count > 300 { recentLogs.removeFirst(recentLogs.count - 300) }
    }

    private static func engineEnvironment() -> [String: String] {
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"      // 关键：否则 stdout 被缓冲，事件会延迟
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env
    }
}

/// 学时数据模型（对应引擎 learner.study_hours 的返回）
struct StudyHours: Equatable {
    var central: Double = 0          // 集中培训已训
    var online: Double = 0           // 网络自学已训
    var requiredCentral: Double = 0  // 集中培训应训
    var requiredOnline: Double = 0   // 网络自学应训

    init(from dict: [String: Any]) {
        func num(_ key: String) -> Double {
            if let d = dict[key] as? Double { return d }
            if let i = dict[key] as? Int { return Double(i) }
            if let n = dict[key] as? NSNumber { return n.doubleValue }
            return 0
        }
        central = num("central")
        online = num("online")
        requiredCentral = num("required_central")
        requiredOnline = num("required_online")
    }

    var total: Double { central + online }
    var requiredTotal: Double { requiredCentral + requiredOnline }
    var progress: Double {
        requiredTotal > 0 ? min(1.0, total / requiredTotal) : 0
    }
}


/// 自更新：下载 zip → 解压 → 替换自身 .app → 重启。
///
/// 原生版的优势：不依赖 pkg/installer(8)，也不需要 root —— 直接替换
/// bundle 目录即可（前提：.app 归属当前用户）。这是 VS Code / Chrome
/// 一类应用的做法。
final class UpdateInstaller: ObservableObject {
    @Published private(set) var progress: Double = 0
    @Published private(set) var status: String = ""
    @Published private(set) var failed: String?

    private var task: URLSessionDownloadTask?

    /// 开始下载并安装。
    /// - Parameters:
    ///   - url: zip 下载地址（macOS-zip 优先）
    ///   - relaunch: 安装完成后是否自动重启（默认 true）
    func install(from url: String, relaunch: Bool = true) {
        guard let link = URL(string: url) else {
            failed = "下载地址无效"
            return
        }
        status = "正在下载…"
        progress = 0
        failed = nil

        let task = URLSession.shared.downloadTask(with: link) { [weak self] tmp, response, error in
            guard let self else { return }
            if let error {
                DispatchQueue.main.async { self.failed = "下载失败：\(error.localizedDescription)" }
                return
            }
            guard let tmp else {
                DispatchQueue.main.async { self.failed = "下载失败：未获得文件" }
                return
            }
            if let http = response as? HTTPURLResponse, http.statusCode != 200 {
                DispatchQueue.main.async { self.failed = "下载失败：HTTP \(http.statusCode)" }
                return
            }
            DispatchQueue.main.async { self.status = "正在安装…"; self.progress = 0.9 }
            self.replaceApp(with: tmp, relaunch: relaunch)
        }
        self.task = task
        task.resume()
    }

    func cancel() {
        task?.cancel()
        status = ""
        progress = 0
    }

    /// 用解压出的新 .app 替换当前 bundle，然后重启。
    private func replaceApp(with zipURL: URL, relaunch: Bool) {
        let fm = FileManager.default
        let currentApp = Bundle.main.bundleURL          // .../Moisten.app
        let work = fm.temporaryDirectory
            .appendingPathComponent("moisten-update-\(UUID().uuidString)")

        do {
            try fm.createDirectory(at: work, withIntermediateDirectories: true)
            let newZip = work.appendingPathComponent("update.zip")
            try fm.copyItem(at: zipURL, to: newZip)

            // ditto 解压：保留符号链接/权限/扩展属性（codesign 依赖）
            try runProcess("/usr/bin/ditto", ["-x", "-k", newZip.path, work.path])

            let contents = try fm.contentsOfDirectory(at: work,
                                                      includingPropertiesForKeys: nil)
            guard let newApp = contents.first(where: { $0.pathExtension == "app" }) else {
                throw NSError(domain: "Moisten", code: 1,
                              userInfo: [NSLocalizedDescriptionKey: "压缩包内没有 .app"])
            }
            // 校验新包完整性，避免替换成坏包
            let exe = newApp.appendingPathComponent("Contents/MacOS/MoistenNative")
            guard fm.isExecutableFile(atPath: exe.path) else {
                throw NSError(domain: "Moisten", code: 2,
                              userInfo: [NSLocalizedDescriptionKey: "新版本可执行文件缺失"])
            }

            // 原子替换：旧 → 备份，新 → 原位，失败则回滚
            let backup = work.appendingPathComponent("backup.app")
            try fm.moveItem(at: currentApp, to: backup)
            do {
                try fm.moveItem(at: newApp, to: currentApp)
            } catch {
                // 回滚，保证用户不会失去应用
                try? fm.moveItem(at: backup, to: currentApp)
                throw error
            }

            DispatchQueue.main.async {
                self.progress = 1.0
                self.status = "安装完成"
            }
            if relaunch { relaunchApp(currentApp) }
        } catch {
            DispatchQueue.main.async {
                self.failed = "安装失败：\(error.localizedDescription)"
            }
        }
    }

    private func runProcess(_ path: String, _ args: [String]) throws {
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
        try? p.run()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            NSApplication.shared.terminate(nil)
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

    /// 优先取 macOS-zip（免密更新），否则回落 pkg
    var preferredDownloadURL: String? {
        if let zip = assets.first(where: { $0.name == "macOS-zip" }) { return zip.url }
        return assets.first(where: { $0.name == "macOS" })?.url
    }
}
