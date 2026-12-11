import SwiftUI

/// 原生主界面。
///
/// 相比 Python/Qt 版的关键收益：
/// - 红绿灯、标题栏、Dock 全部由系统绘制（macOS 26/27 原生 Liquid Glass）；
/// - 无需自绘任何窗口装饰，跟随系统浅色/深色/强调色；
/// - 启动即是原生二进制，没有解释器与 Qt 初始化开销。
@main
struct MoistenNativeApp: App {
    @StateObject private var engine = EngineClient()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(engine)
                .frame(minWidth: 900, minHeight: 600)
        }
        .windowStyle(.titleBar)          // 原生标题栏（含红绿灯）
        .windowToolbarStyle(.unified)
        .commands {
            CommandGroup(replacing: .newItem) { }   // 单窗口应用，去掉"新建"
        }
    }
}

struct ContentView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var selectedTab: Tab = .dashboard

    enum Tab: String, CaseIterable, Identifiable {
        case dashboard = "概览"
        case learn = "学习"
        case settings = "设置"
        case logs = "日志"
        var id: String { rawValue }

        var symbol: String {
            switch self {
            case .dashboard: return "book.closed"
            case .learn: return "play.circle"
            case .settings: return "gearshape"
            case .logs: return "text.alignleft"
            }
        }
    }

    var body: some View {
        NavigationSplitView {
            List(Tab.allCases, selection: Binding(
                get: { selectedTab },
                set: { if let v = $0 { selectedTab = v } }
            )) { tab in
                Label(tab.rawValue, systemImage: tab.symbol)
                    .tag(tab)
            }
            .navigationSplitViewColumnWidth(min: 180, ideal: 200, max: 240)
            .listStyle(.sidebar)
        } detail: {
            Group {
                switch selectedTab {
                case .dashboard: DashboardView()
                case .learn: LearnView()
                case .settings: SettingsView()
                case .logs: LogsView()
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .navigationTitle("润物 Moisten")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                EngineStatusPill()
            }
        }
    }
}

// MARK: - 引擎状态指示

struct EngineStatusPill: View {
    @EnvironmentObject private var engine: EngineClient

    private var color: Color {
        switch engine.state {
        case .ready: return .green
        case .starting: return .orange
        case .failed: return .red
        case .stopped: return .secondary
        }
    }

    private var text: String {
        switch engine.state {
        case .ready: return "引擎 \(engine.version)"
        case .starting: return "引擎启动中…"
        case .failed: return "引擎异常"
        case .stopped: return "引擎未启动"
        }
    }

    var body: some View {
        HStack(spacing: 6) {
            Circle().fill(color).frame(width: 8, height: 8)
            Text(text).font(.caption).foregroundStyle(.secondary)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 5)
        .background(.regularMaterial, in: Capsule())
    }
}

// MARK: - 概览

struct DashboardView: View {
    @EnvironmentObject private var engine: EngineClient

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                OverviewCard()
                CapabilityCard()
            }
            .padding(24)
        }
        .background(.background)
        .task {
            // 首次进入时启动引擎并握手
            guard engine.state == .stopped else { return }
            guard let target = Self.resolveEngine() else {
                engine.reportMissingEngine()
                return
            }
            engine.start(executable: target.executable,
                         launcher: target.launcher,
                         arguments: target.args)
            try? await Task.sleep(for: .milliseconds(400))
            engine.handshake()
        }
    }

    /// 引擎可执行位置（按优先级）：
    /// 1. 打包后：.app/Contents/Resources/engine/MoistenEngine（自包含，无需 Python）
    /// 2. 开发时：native/Engine/dist/MoistenEngine（本地构建产物）
    /// 3. 回退：用系统 python3 跑 native/Bridge/engine_bridge.py（需已装依赖）
    static func resolveEngine() -> (launcher: String, executable: URL, args: [String])? {
        let fm = FileManager.default
        let bundled = Bundle.main.bundleURL
            .appendingPathComponent("Contents/Resources/engine/MoistenEngine")
        if fm.isExecutableFile(atPath: bundled.path) {
            return ("/usr/bin/env", bundled, [])
        }
        // 开发态：从 bundle 位置向上找仓库根
        var dir = Bundle.main.bundleURL
        for _ in 0..<8 {
            let built = dir.appendingPathComponent("native/Engine/dist/MoistenEngine")
            if fm.isExecutableFile(atPath: built.path) {
                return ("/usr/bin/env", built, [])
            }
            let script = dir.appendingPathComponent("native/Bridge/engine_bridge.py")
            if fm.fileExists(atPath: script.path) {
                return ("/usr/bin/env", URL(fileURLWithPath: "/usr/bin/python3"),
                        [script.path])
            }
            dir = dir.deletingLastPathComponent()
        }
        return nil
    }
}

struct OverviewCard: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var hours: StudyHours?
    @State private var loading = false
    @State private var message: String?

    private func fmt(_ v: Double) -> String {
        v == v.rounded() ? String(format: "%.0f", v) : String(format: "%.2f", v)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text("今日概览").font(.title2.weight(.semibold))
                Spacer()
                Button {
                    Task { await refresh() }
                } label: {
                    Label("刷新", systemImage: "arrow.clockwise")
                }
                .disabled(loading || engine.state != .ready)
            }

            HStack(spacing: 16) {
                MetricTile(title: "集中培训",
                           value: hours.map { fmt($0.central) } ?? "—",
                           unit: "学时", tint: .blue)
                MetricTile(title: "网络自学",
                           value: hours.map { fmt($0.online) } ?? "—",
                           unit: "学时", tint: .teal)
                MetricTile(title: "完成进度",
                           value: hours.map { String(format: "%.0f", $0.progress * 100) } ?? "—",
                           unit: "%", tint: .purple)
            }

            if let hours, hours.requiredTotal > 0 {
                VStack(alignment: .leading, spacing: 6) {
                    ProgressView(value: hours.progress)
                    Text("已训 \(fmt(hours.total)) / 应训 \(fmt(hours.requiredTotal)) 学时")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }

            if let message {
                Text(message).font(.caption).foregroundStyle(.orange)
            } else if hours == nil && !loading {
                Text("点击「刷新」从学习中心拉取学时")
                    .font(.caption).foregroundStyle(.secondary)
            }
            if loading {
                HStack(spacing: 8) {
                    ProgressView().controlSize(.small)
                    Text("正在读取学时…").font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    /// 先确保浏览器已就绪，再查询学时
    private func refresh() async {
        guard engine.state == .ready else { return }
        loading = true
        message = nil
        defer { loading = false }

        // 1) 初始化浏览器（幂等，已创建则直接复用）
        await withCheckedContinuation { (cont: CheckedContinuation<Void, Never>) in
            engine.initLearner(headless: true, browser: "chromium") { result in
                if case .failure(let err) = result { message = err.localizedDescription }
                cont.resume()
            }
        }
        guard message == nil else { return }

        // 2) 查学时
        await withCheckedContinuation { (cont: CheckedContinuation<Void, Never>) in
            engine.fetchStudyHours { result in
                switch result {
                case .success(let h): hours = h
                case .failure(let err): message = err.localizedDescription
                }
                cont.resume()
            }
        }
    }
}

struct MetricTile: View {
    let title: String
    let value: String
    let unit: String
    let tint: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            HStack(alignment: .firstTextBaseline, spacing: 4) {
                Text(value).font(.system(size: 28, weight: .semibold, design: .rounded))
                Text(unit).font(.caption).foregroundStyle(.secondary)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(tint.opacity(0.12), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}

struct CapabilityCard: View {
    @EnvironmentObject private var engine: EngineClient

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("引擎状态").font(.title3.weight(.semibold))
            LabeledContent("状态", value: engine.state.rawValue)
            LabeledContent("版本", value: engine.version)
            LabeledContent("平台", value: "macOS 原生")
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}

// MARK: - 设置 / 日志

struct SettingsView: View {
    @State private var workers: Double = 5
    @State private var headless = true
    @State private var useSystemChrome = true

    var body: some View {
        Form {
            Section("学习") {
                Stepper(value: Binding(get: { Int(workers) },
                                       set: { workers = Double($0) }),
                        in: 1...20) {
                    Text("并发线程：\(Int(workers))")
                }
                Toggle("无头模式", isOn: $headless)
                Toggle("使用系统 Chrome", isOn: $useSystemChrome)
            }
            Section("说明") {
                Text("本页为实验性原生界面原型，配置项尚未接入引擎。")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
        .padding()
    }
}

struct LogsView: View {
    @EnvironmentObject private var engine: EngineClient

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 2) {
                    ForEach(Array(engine.recentLogs.enumerated()), id: \.offset) { idx, line in
                        Text(line)
                            .font(.system(.caption, design: .monospaced))
                            .textSelection(.enabled)
                            .id(idx)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(12)
            }
            .background(.background.secondary)
            .onChange(of: engine.recentLogs.count) { _, newValue in
                if newValue > 0 { proxy.scrollTo(newValue - 1, anchor: .bottom) }
            }
        }
    }
}

// MARK: - 学习

struct LearnView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var urlText = ""
    @State private var username = ""
    @State private var password = ""
    @State private var workers = 3
    @State private var running = false
    @State private var status: String?
    @State private var isError = false

    private var urls: [String] {
        urlText.split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                credentialsCard
                urlCard
                actionCard
            }
            .padding(24)
        }
        .background(.background)
    }

    private var credentialsCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("账号").font(.title3.weight(.semibold))
            TextField("用户名", text: $username)
                .textFieldStyle(.roundedBorder)
            SecureField("密码", text: $password)
                .textFieldStyle(.roundedBorder)
            Text("留空则使用已保存的登录态（浏览器会话缓存）。")
                .font(.caption).foregroundStyle(.secondary)
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private var urlCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("学习地址").font(.title3.weight(.semibold))
                Spacer()
                Text("每行一个，共 \(urls.count) 个")
                    .font(.caption).foregroundStyle(.secondary)
            }
            TextEditor(text: $urlText)
                .font(.system(.body, design: .monospaced))
                .frame(minHeight: 140)
                .padding(8)
                .background(.background.secondary,
                            in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            Text("支持课程页、专题班详情页与考试页地址。")
                .font(.caption).foregroundStyle(.secondary)
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private var actionCard: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 12) {
                Stepper("并发：\(workers)", value: $workers, in: 1...20)
                    .frame(maxWidth: 200)

                Button(action: start) {
                    Label("开始学习", systemImage: "play.fill")
                        .frame(minWidth: 96)
                }
                .buttonStyle(.borderedProminent)
                .disabled(running || engine.state != .ready || urls.isEmpty)

                Button(action: { engine.cancelLearning() }) {
                    Label("停止", systemImage: "stop.fill")
                }
                .disabled(!running)
            }

            if engine.progressTotal > 0 {
                ProgressView(value: Double(engine.progressDone),
                             total: Double(engine.progressTotal))
                Text("进度 \(engine.progressDone) / \(engine.progressTotal)")
                    .font(.caption).foregroundStyle(.secondary)
            } else if running {
                HStack(spacing: 8) {
                    ProgressView().controlSize(.small)
                    Text("运行中…（详见日志页）")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }

            if let status {
                Text(status)
                    .font(.caption)
                    .foregroundStyle(isError ? .orange : .secondary)
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func start() {
        running = true
        status = nil
        isError = false

        // 1) 确保浏览器就绪
        engine.initLearner(headless: true, browser: "chromium") { initResult in
            if case .failure(let e) = initResult {
                running = false; isError = true
                status = "浏览器启动失败：\(e.localizedDescription)"
                return
            }
            // 2) 可选登录
            let beginLearning = {
                engine.learnURLs(urls, workers: workers) { result in
                    running = false
                    switch result {
                    case .success:
                        status = "学习任务已结束"
                    case .failure(let e):
                        isError = true
                        status = "学习失败：\(e.localizedDescription)"
                    }
                }
            }
            if username.isEmpty && password.isEmpty {
                beginLearning()
            } else {
                engine.login(username: username, password: password,
                             autoLogin: true) { loginResult in
                    switch loginResult {
                    case .success(let name):
                        status = name.isEmpty ? "已登录" : "已登录：\(name)"
                        beginLearning()
                    case .failure(let e):
                        running = false; isError = true
                        status = "登录失败：\(e.localizedDescription)"
                    }
                }
            }
        }
    }
}
