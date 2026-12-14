import Foundation
import SwiftUI

enum WorkspacePage: String, CaseIterable, Identifiable {
    case dashboard, learning, account, browser, exams, appearance
    var id: Self { self }

    var title: String {
        switch self {
        case .dashboard: "学习概览"
        case .learning: "学习设置"
        case .account: "账号与登录"
        case .browser: "运行与浏览器"
        case .exams: "考试答题"
        case .appearance: "外观与更新"
        }
    }

    var icon: String {
        switch self {
        case .dashboard: "house"
        case .learning: "books.vertical"
        case .account: "person.crop.circle"
        case .browser: "macwindow"
        case .exams: "checkmark.seal"
        case .appearance: "circle.lefthalf.filled"
        }
    }
}

enum TrainingPhase: String, CaseIterable, Identifiable {
    case central, online
    var id: Self { self }
    var title: String { self == .central ? "集中培训" : "网络自学" }
    var icon: String { self == .central ? "person.2" : "book.closed" }
}

enum LearningMode: String, CaseIterable {
    case auto, manual
    var title: String { self == .auto ? "自动学习" : "手动链接" }
    var icon: String { self == .auto ? "scope" : "link" }
}

struct GoalSettings {
    enum Source: String, CaseIterable {
        case disabled, required, custom

        var title: String {
            switch self {
            case .disabled: "跳过"
            case .required: "应训学时"
            case .custom: "自定义"
            }
        }
    }

    enum Mode: String, CaseIterable {
        case target, remain
        var title: String { self == .target ? "总目标" : "追加学时" }
    }

    var source: Source
    var mode: Mode
    var value: Double

    init(_ data: [String: Any], phase: TrainingPhase) {
        let prefix = phase.rawValue
        value = numeric(data["\(prefix)_goal"]) ?? 0
        if !TrainingPhase.allCases.contains(where: {
            (numeric(data["\($0.rawValue)_goal"]) ?? 0) > 0
                || data["\($0.rawValue)_source"] as? String == "required"
        }),
           (data["goal_type"] as? String ?? "online") == prefix {
            value = numeric(data["study_goal"]) ?? 0
        }
        let required = data["\(prefix)_source"] as? String == "required"
        source = required ? .required : (value > 0 ? .custom : .disabled)
        mode = Mode(rawValue: data["\(prefix)_mode"] as? String ?? "") ?? .target
    }

    var isEnabled: Bool { source == .required || (source == .custom && value > 0) }
    var isValid: Bool { source != .custom || (value.isFinite && value > 0) }

    func patch(_ phase: TrainingPhase) -> [String: Any] {
        [
            "\(phase.rawValue)_source": source == .required ? "required" : "custom",
            "\(phase.rawValue)_mode": mode.rawValue,
            "\(phase.rawValue)_goal": source == .custom ? value : 0,
        ]
    }
}

struct WorkspaceConfiguration {
    var fields: [String: Any] = [:]

    var mode: LearningMode { LearningMode(rawValue: fields["mode"] as? String ?? "") ?? .auto }
    var urls: [String] { fields["manual_urls"] as? [String] ?? [] }
    var tags: [String] { fields["selected_tags"] as? [String] ?? [] }
    var workers: Int { Int(min(20, max(1, numeric(fields["workers"]) ?? 5))) }
    var hasRuntimeSettings: Bool { fields["workers"] != nil }
    var headless: Bool { fields["headless"] as? Bool ?? true }
    var browser: String { fields["browser"] as? String == "chromium" ? "chromium" : "chrome" }
    var chromePath: String { fields["chrome_path"] as? String ?? "" }
    var stopMode: String { fields["goal_stop_mode"] as? String == "internal" ? "internal" : "network" }
    var theme: String { fields["theme_mode"] as? String ?? "auto" }
    var colorScheme: ColorScheme? { theme == "dark" ? .dark : theme == "light" ? .light : nil }
    var reducedMotion: Bool { fields["reduced_motion"] as? Bool ?? false }
    var examsEnabled: Bool { fields["exam_enabled"] as? Bool ?? false }
    var hasExamKey: Bool { fields["has_exam_key"] as? Bool ?? false }
    var examModel: String { fields["deepseek_model"] as? String ?? "deepseek-flash" }
    var examThinking: Bool { fields["deepseek_thinking"] as? Bool ?? false }
    var examMin: Double { numeric(fields["exam_delay_min"]) ?? 10 }
    var examMax: Double { numeric(fields["exam_delay_max"]) ?? 20 }
    var configured: Bool {
        mode == .manual ? !urls.isEmpty : TrainingPhase.allCases.contains { goal($0).isEnabled }
    }

    func goal(_ phase: TrainingPhase) -> GoalSettings { GoalSettings(fields, phase: phase) }
}

struct AccountSettings {
    var username = ""
    var hasPassword = false
    var autoLogin = true
    var unlocked = false
    var configured: Bool { !username.isEmpty && (!autoLogin || hasPassword) }
    var needsLoginChoice: Bool { configured && autoLogin && !unlocked }

    init() {}

    init(_ data: [String: Any]) {
        username = data["username"] as? String ?? ""
        hasPassword = data["has_password"] as? Bool ?? false
        autoLogin = data["auto_login"] as? Bool ?? true
        unlocked = data["unlocked"] as? Bool ?? false
    }
}

struct InitialSetup {
    static let steps: [WorkspacePage] = [.browser, .account, .learning]
    let remaining: [WorkspacePage]

    init(_ config: WorkspaceConfiguration, _ account: AccountSettings) {
        remaining = Self.steps.filter { page in
            switch page {
            case .browser: !config.hasRuntimeSettings
            case .account: !account.configured
            case .learning: !config.configured
            default: false
            }
        }
    }
}

enum LoginIntent: String, Identifiable {
    case study = "开始学习"
    case refresh = "同步学时"
    var id: String { rawValue }
}

enum TaskStage: String, CaseIterable {
    case login = "登录", collect = "采集", study = "学习", finish = "结束"
}

struct LearningPrompt: Identifiable {
    let id: String
    let kind: String
    let payload: [String: Any]
    let deadline: Date

    init?(_ data: [String: Any]) {
        guard let id = data["prompt_id"] as? String, let kind = data["kind"] as? String else { return nil }
        self.id = id
        self.kind = kind
        self.payload = data["payload"] as? [String: Any] ?? [:]
        self.deadline = .now.addingTimeInterval(numeric(data["timeout"]) ?? 10)
    }
}

struct WorkerSnapshot: Identifiable {
    let id: Int
    let title: String
    let status: String
    let progress: Double?
    private let providedETA: String
    private let estimate: ProgressEstimate

    init?(_ data: [String: Any], previous: WorkerSnapshot?) {
        guard let id = data["wid"] as? Int else { return nil }
        self.id = id
        title = data["course"] as? String ?? previous?.title ?? "—"
        status = data["status"] as? String ?? previous?.status ?? "等待"
        progress = numeric(data["progress"]).map { min(100, max(0, $0)) }
        providedETA = data["eta"] as? String ?? ""
        let sameCourse = title == previous?.title && status != "加载中"
        var tracker = sameCourse ? previous?.estimate ?? ProgressEstimate() : ProgressEstimate()
        if let progress { tracker.record(progress / 100) }
        estimate = tracker
    }

    var active: Bool { !title.isEmpty && title != "-" && title != "—" }

    var eta: String {
        guard active, progress != 100 else { return "" }
        if !["", "-", "...", "计算中", "计算中..."].contains(providedETA) { return providedETA }
        if status == "考试答题中" { return "考试中" }
        guard ["学习中", "加载中", "查找按钮"].contains(status) else { return "" }
        guard let remaining = estimate.remaining else { return "计算中" }
        return "剩 \(compactTime(remaining))"
    }
}

private struct ProgressEstimate {
    private var samples: [(time: TimeInterval, progress: Double)] = []
    private var uptime: TimeInterval { ProcessInfo.processInfo.systemUptime }

    mutating func record(_ progress: Double) {
        if let last = samples.last {
            if progress < last.progress { samples.removeAll() }
            if progress == last.progress { return }
        }
        samples.append((uptime, progress))
        if samples.count > 20 { samples.removeFirst() }
    }

    var remaining: TimeInterval? {
        guard let first = samples.first, let last = samples.last else { return nil }
        let seconds = last.time - first.time
        let change = last.progress - first.progress
        guard last.progress < 1, seconds >= 1, change > 0 else { return nil }
        let remaining = (1 - last.progress) * seconds / change - (uptime - last.time)
        guard remaining < 7 * 24 * 3600 else { return nil }
        return max(0, remaining)
    }
}

private func compactTime(_ seconds: TimeInterval) -> String {
    let seconds = Int(seconds.rounded(.up))
    if seconds < 60 { return "\(seconds) 秒" }
    if seconds < 3600 { return "\(seconds / 60) 分钟" }
    return "\(seconds / 3600) 小时 \((seconds % 3600) / 60) 分钟"
}

struct LearningLog: Identifiable {
    let id = UUID()
    let date = Date()
    let text: String
    let level: String
}

struct RunningGoal {
    let baseline: Double
    let target: Double
}

struct HoursSample {
    let at: Date
    let hours: Double
}

func numeric(_ value: Any?) -> Double? {
    let number = (value as? NSNumber)?.doubleValue
        ?? (value as? String).flatMap { Double($0.trimmingCharacters(in: CharacterSet(charactersIn: "% "))) }
    guard let number, number.isFinite else { return nil }
    return number
}

@MainActor
final class WorkspaceModel: ObservableObject {
    enum Status {
        case starting, ready, running, stopping, stopped, completed, incomplete, failed

        var title: String {
            switch self {
            case .starting: "正在连接引擎"
            case .ready: "等待开始"
            case .running: "任务运行中"
            case .stopping: "正在安全停止"
            case .stopped: "已停止"
            case .completed: "任务已结束"
            case .incomplete: "任务未全部完成"
            case .failed: "需要处理"
            }
        }
    }

    @Published var page: WorkspacePage = .dashboard {
        didSet { if page == .dashboard && showLogs { unreadLogs = 0 } }
    }
    @Published var showLogs = false {
        didSet { if showLogs { unreadLogs = 0 } }
    }
    @Published private(set) var unreadLogs = 0
    @Published private(set) var logs: [LearningLog] = []
    @Published private(set) var configuration = WorkspaceConfiguration()
    @Published private(set) var account = AccountSettings()
    @Published var pendingLogin: LoginIntent?
    @Published private(set) var status = Status.starting
    @Published private(set) var phase = ""
    @Published private(set) var taskStage: TaskStage?
    @Published private(set) var syncOnly = false
    @Published private(set) var identity = ""
    @Published private(set) var message: String?
    @Published private(set) var hours: [TrainingPhase: Double] = [:]
    @Published private(set) var required: [TrainingPhase: Double] = [:]
    @Published private(set) var internalHours = false
    @Published private(set) var cachedHours = false
    @Published private(set) var lastHoursUpdate: Date?
    @Published private(set) var hoursHistory: [HoursSample] = []
    @Published private(set) var sessionStartHours: [TrainingPhase: Double] = [:]
    @Published private(set) var workers: [Int: WorkerSnapshot] = [:]
    @Published private(set) var goals: [TrainingPhase: RunningGoal] = [:]
    @Published private(set) var manualDone = 0
    @Published private(set) var manualTotal = 0
    @Published private(set) var manualStatus = ""
    @Published private(set) var prompts: [LearningPrompt] = []
    @Published private(set) var startedAt: Date?
    @Published private(set) var endedAt: Date?
    @Published private(set) var version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "—"
    @Published private(set) var checkingUpdate = false
    @Published private(set) var update: UpdateInfo?
    @Published private(set) var updateError: String?
    @Published private(set) var connected = false
    @Published private(set) var installationRequested = false
    let engine = EngineClient()

    private var runID: String?
    private var refreshing = false
    private var restartAfterStop = false
    private var bootstrapping = false
    private var goalEstimate = ProgressEstimate()

    var active: Bool { status == .running || status == .stopping }
    var isLearning: Bool { status == .running && !refreshing }
    var fluxSymbol: FluxSymbol {
        switch status {
        case .failed, .incomplete: return .warning
        case .stopped, .stopping: return .pause
        case .completed: return .check
        case .ready: return taskStage == .finish ? .check : .book
        case .starting: return .book
        case .running:
            if phase == "syncing" || phase == "final_sync" { return .sync }
            switch taskStage {
            case .login: return .key
            case .collect: return .scan
            case .study, nil: return .book
            case .finish: return .check
            }
        }
    }
    var activityTitle: String {
        guard status == .running else { return configuration.mode.title }
        if phase == "final_sync" { return "同步结果" }
        if refreshing || phase == "syncing" { return "同步学时" }
        if phase == "browser" { return "准备中" }
        return (taskStage?.rawValue ?? "准备") + "中"
    }
    var setup: InitialSetup { InitialSetup(configuration, account) }
    var canRun: Bool { connected && setup.remaining.isEmpty }

    func guiding(_ step: WorkspacePage) -> Bool {
        connected && page == step && InitialSetup.steps.contains(step) && !setup.remaining.isEmpty
    }
    var currentPhase: TrainingPhase? { TrainingPhase(rawValue: phase) }
    var focusWorker: WorkerSnapshot? {
        workers.values.filter(\.active).sorted { left, right in
            let leftDone = left.progress == 100
            let rightDone = right.progress == 100
            return leftDone == rightDone ? left.id < right.id : !leftDone
        }.first
    }

    var phaseTitle: String {
        if let currentPhase {
            return taskStage == .collect ? "正在采集课程" : currentPhase.title
        }
        switch phase {
        case "browser": return "正在启动浏览器"
        case "login": return "正在登录学习平台"
        case "manual_login": return "请在浏览器中完成登录"
        case "syncing": return "正在同步学时"
        case "final_sync": return "正在同步学习结果"
        case "manual":
            if taskStage == .collect { return "正在采集学习链接" }
            return manualStatus.isEmpty ? "正在处理学习链接" : manualStatus
        default: return status.title
        }
    }

    var progress: Double? {
        if phase == "manual", manualTotal > 0 {
            return Double(manualDone) / Double(manualTotal)
        }
        guard goals.values.contains(where: { $0.target > 0 }), !hours.isEmpty else { return nil }
        var earned = 0.0
        var needed = 0.0
        for (phase, goal) in goals {
            let due = max(0, goal.target - goal.baseline)
            needed += due
            earned += min(due, max(0, (hours[phase] ?? goal.baseline) - goal.baseline))
        }
        return needed == 0 ? 1 : earned / needed
    }

    var earnedHours: Double? {
        guard !sessionStartHours.isEmpty, !hours.isEmpty else { return nil }
        return TrainingPhase.allCases.reduce(0) { $0 + max(0, (hours[$1] ?? 0) - (sessionStartHours[$1] ?? 0)) }
    }

    var sessionETA: String? {
        guard status == .running, !refreshing, phase != "manual",
              let remaining = goalEstimate.remaining else { return nil }
        return remaining < 1 ? "即将完成" : compactTime(remaining)
    }

    func bootstrap() async {
        guard !bootstrapping, !connected else { return }
        bootstrapping = true
        defer { bootstrapping = false }
        status = .starting
        message = nil
        engine.onEvent = { [weak self] in self?.receive($0, $1) }
        engine.onExit = { [weak self] in self?.engineExited($0) }
        do {
            try await engine.start()
            version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? engine.version
            try await reloadConfiguration()
            account = AccountSettings(try await engine.request("account.get"))
            connected = true
            status = .ready
            // Engine startup can finish after the user has navigated to settings.
            if page == .dashboard, let first = setup.remaining.first { page = first }
            Task { await checkForUpdate() }
        } catch {
            status = .failed
            message = error.localizedDescription
        }
    }

    func reloadConfiguration() async throws {
        let response = try await engine.request("config.get")
        configuration = WorkspaceConfiguration(fields: response["config"] as? [String: Any] ?? [:])
        if hours.isEmpty {
            for phase in TrainingPhase.allCases {
                if let value = numeric(configuration.fields["_last_\(phase.rawValue)_hours"]) {
                    hours[phase] = value
                    cachedHours = true
                }
                if let value = numeric(configuration.fields["_last_required_\(phase.rawValue)_hours"]) {
                    required[phase] = value
                }
            }
        }
    }

    private func advanceSetup() {
        let reduce = configuration.reducedMotion || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
        withAnimation(reduce ? nil : Tide.pageSwitch) {
            page = setup.remaining.first ?? .dashboard
        }
    }

    func save(_ patch: [String: Any], restart: Bool = false, setupStep step: WorkspacePage? = nil) async throws {
        let advance = step.map(guiding) == true
        _ = try await engine.request("config.set", ["config": patch])
        try await reloadConfiguration()
        if restart && active && status != .stopping {
            restartAfterStop = true
            await stop()
        } else if advance && page == step {
            advanceSetup()
        }
    }

    func saveAccount(username: String, password: String, autoLogin: Bool) async throws {
        let advance = guiding(.account)
        account = AccountSettings(try await engine.request("account.save", [
            "username": username, "password": autoLogin ? password : "", "auto_login": autoLogin,
        ], timeout: 180))
        if active && status != .stopping {
            restartAfterStop = true
            await stop()
        } else if advance && page == .account {
            advanceSetup()
        }
    }

    func start() async {
        guard !active, connected, !installationRequested else { return }
        if let next = setup.remaining.first { page = next; return }
        page = .dashboard
        await requestLogin(for: .study)
    }

    func refresh() async {
        guard !active, connected, !installationRequested else { return }
        guard configuration.hasRuntimeSettings else { page = .browser; return }
        guard account.configured else { page = .account; return }
        await requestLogin(for: .refresh)
    }

    private func requestLogin(for intent: LoginIntent) async {
        guard pendingLogin == nil else { return }
        if account.needsLoginChoice {
            pendingLogin = intent
            return
        }
        await run(refresh: intent == .refresh)
    }

    func continueLogin(_ intent: LoginIntent, manual: Bool) async throws {
        guard pendingLogin == intent, connected, !active, !installationRequested else { return }
        if !manual {
            let result = try await engine.request("account.unlock", ["username": account.username], timeout: 180)
            guard pendingLogin == intent, connected, !installationRequested else { return }
            account = AccountSettings(result)
        }
        pendingLogin = nil
        await run(refresh: intent == .refresh, manual: manual)
    }

    private func run(refresh: Bool, manual: Bool = false) async {
        let id = UUID().uuidString
        runID = id
        refreshing = refresh
        syncOnly = refresh
        taskStage = .login
        prompts = []
        message = nil
        status = .running
        phase = "browser"
        if !refresh {
            startedAt = .now
            endedAt = nil
            sessionStartHours = [:]
            hoursHistory = []
            goals = [:]
            workers = [:]
            manualTotal = 0
            manualDone = 0
            manualStatus = ""
            goalEstimate = ProgressEstimate()
        }
        do {
            _ = try await engine.request(refresh ? "learner.refresh_hours" : "learner.start",
                                         ["run_id": id, "manual_login": manual])
        } catch {
            guard runID == id else { return }
            runID = nil
            status = .failed
            if !refreshing { endedAt = .now }
            message = error.localizedDescription
        }
    }

    func stop() async {
        guard let id = runID, status == .running else { return }
        status = .stopping
        prompts = []
        do {
            _ = try await engine.request("learner.cancel", ["run_id": id])
        } catch {
            guard runID == id else { return }
            status = .running
            message = error.localizedDescription
        }
    }

    func reply(_ prompt: LearningPrompt, with value: Any) async {
        guard let id = runID, status == .running, prompts.contains(where: { $0.id == prompt.id }) else { return }
        do {
            _ = try await engine.request("learner.prompt_reply", [
                "run_id": id, "prompt_id": prompt.id, "value": value,
            ])
        } catch {
            message = error.localizedDescription
        }
    }

    func checkForUpdate() async {
        guard !checkingUpdate, !installationRequested, version != "—" else { return }
        checkingUpdate = true
        updateError = nil
        defer { checkingUpdate = false }
        do {
            update = try await NativeRelease.check(current: version)
        } catch {
            // Some networks filter URLSession and the system curl backend differently.
            let reason = error.localizedDescription
            if connected, let result = try? await engine.request("update.check", [
                "channel": "native", "current": version,
            ], timeout: 18) {
                update = UpdateInfo(from: result)
            } else {
                update = nil
                updateError = reason
            }
        }
    }

    func prepareForInstall() async -> Bool {
        guard !installationRequested else { return false }
        installationRequested = true
        restartAfterStop = false
        if status == .running { await stop() }
        for _ in 0..<900 {
            if !active { return true }
            try? await Task.sleep(for: .milliseconds(100))
        }
        installationRequested = false
        return false
    }

    func finishInstallation() {
        installationRequested = false
    }

    func receive(_ method: String, _ payload: [String: Any]) {
        if let id = payload["run_id"] as? String, id != runID { return }
        switch method {
        case "engine.log":
            guard let text = payload["text"] as? String, !text.isEmpty else { return }
            logs.append(LearningLog(text: text, level: payload["level"] as? String ?? "info"))
            if logs.count > 500 { logs.removeFirst(logs.count - 500) }
            if !showLogs || page != .dashboard { unreadLogs = min(100, unreadLogs + 1) }
        case "engine.stage":
            phase = payload["phase"] as? String ?? ""
            switch phase {
            case "browser", "login", "manual_login": taskStage = .login
            case "syncing", "central", "online", "manual": taskStage = .collect
            case "final_sync": taskStage = .finish
            default: break
            }
            if !refreshing, TrainingPhase(rawValue: phase) != nil || phase == "manual" || phase == "final_sync" {
                workers.removeAll()
                if let progress { goalEstimate.record(progress) }
            }
            message = nil
        case "engine.identity":
            identity = payload["name"] as? String ?? ""
        case "engine.download":
            message = payload["text"] as? String
        case "engine.goal":
            guard let name = payload["phase"] as? String, let phase = TrainingPhase(rawValue: name),
                  let target = numeric(payload["target"]), let baseline = numeric(payload["baseline"]) else { return }
            goals[phase] = target > 0 ? RunningGoal(baseline: baseline, target: target) : nil
        case "engine.hours":
            for phase in TrainingPhase.allCases {
                if let value = numeric(payload[phase.rawValue]) { hours[phase] = value }
                if let value = numeric(payload["required_\(phase.rawValue)"]), value > 0 { required[phase] = value }
            }
            internalHours = payload["internal"] as? Bool ?? false
            cachedHours = payload["cached"] as? Bool ?? false
            if !cachedHours && TrainingPhase.allCases.contains(where: { payload[$0.rawValue] != nil }) {
                lastHoursUpdate = .now
                if !refreshing, TrainingPhase.allCases.allSatisfy({ payload[$0.rawValue] != nil }) {
                    let total = hours.values.reduce(0, +)
                    if hoursHistory.last?.hours != total {
                        hoursHistory.append(HoursSample(at: .now, hours: total))
                        if hoursHistory.count > 40 { hoursHistory.removeFirst() }
                    }
                }
            }
            if !refreshing && sessionStartHours.isEmpty {
                sessionStartHours = hours
            }
            if !refreshing, phase != "manual", let progress {
                goalEstimate.record(progress)
            }
        case "engine.progress":
            if let total = payload["manual_total"] as? Int {
                if total > 0 { manualTotal = total }
                manualDone = payload["manual_done"] as? Int ?? manualDone
                manualStatus = payload["manual_status"] as? String ?? ""
                if manualDone > 0 || manualStatus == "正在考试" { taskStage = .study }
            } else if let id = payload["wid"] as? Int, let worker = WorkerSnapshot(payload, previous: workers[id]) {
                workers[id] = worker
                if worker.active && taskStage == .collect { taskStage = .study }
            }
        case "engine.prompt":
            if status == .running, let prompt = LearningPrompt(payload) { prompts.append(prompt) }
        case "engine.prompt_closed":
            prompts.removeAll { $0.id == payload["prompt_id"] as? String }
        case "engine.finished":
            finish(payload)
        default: break
        }
    }

    private func finish(_ payload: [String: Any]) {
        runID = nil
        prompts = []
        if !refreshing { endedAt = .now }
        switch payload["status"] as? String {
        case "stopped":
            status = .stopped
            message = "学习进度已保留"
        case "goal_reached":
            // 目标已在首次同步时达成，不把未执行的课程采集和学习标为完成。
            syncOnly = true
            taskStage = .finish
            status = .completed
            message = "已达到设定的学习目标"
        case "completed", "incomplete":
            let succeeded = payload["success"] as? Int ?? 0
            let failed = payload["failed"] as? Int ?? 0
            status = payload["status"] as? String == "incomplete" || failed > 0 ? .incomplete : .completed
            if status == .completed { taskStage = .finish }
            message = "已完成 \(succeeded) 项 · 失败 \(failed) 项"
        case "refreshed":
            taskStage = .finish
            status = .ready
            message = "学时已同步"
        case "unconfigured":
            status = .incomplete
            message = "请检查学习目标和应训学时"
        default:
            status = .failed
            message = payload["message"] as? String ?? "任务运行失败"
        }
        refreshing = false
        let restart = restartAfterStop
        restartAfterStop = false
        Task {
            try? await reloadConfiguration()
            if restart { await start() }
        }
    }

    private func engineExited(_ error: String) {
        runID = nil
        pendingLogin = nil
        connected = false
        prompts = []
        restartAfterStop = false
        status = .failed
        if startedAt != nil { endedAt = .now }
        message = error
    }
}
