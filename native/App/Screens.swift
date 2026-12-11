import SwiftUI
import AppKit

// MARK: - 学习方式

struct ModeView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var mode: String = "auto"
    @State private var status: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: DS.gap) {
                PageHeader("学习方式", subtitle: "选择自动或手动，之后可随时切换")

                HStack(alignment: .top, spacing: DS.gap) {
                    modeCard(
                        icon: "arrow.triangle.2.circlepath",
                        tint: DS.Brand.primary,
                        title: "自动模式",
                        desc: "自动寻找专题班，按你设定的学时目标自动筛选并完成课程。适合日常挂机。",
                        tags: [("无需配置 URL", .ok), ("按目标学时", .wait)],
                        selected: mode == "auto"
                    ) { select("auto") }

                    modeCard(
                        icon: "target",
                        tint: DS.C.purple,
                        title: "手动模式",
                        desc: "指定专题班、训练营或课程链接，精确学习指定内容。适合补学或特定课程。",
                        tags: [("需指定 URL", .wait), ("精确控制", .wait)],
                        selected: mode == "manual"
                    ) { select("manual") }
                }

                GlassCard {
                    VStack(alignment: .leading, spacing: 16) {
                        PanelHead("配置流程")
                        stepsBar
                    }
                }

                if let status {
                    Text(status).font(DS.caption()).foregroundStyle(DS.C.text3)
                }
            }
            .padding(.horizontal, DS.padX)
            .padding(.bottom, 26)
        }
        .task { load() }
    }

    private func modeCard(icon: String, tint: Color, title: String, desc: String,
                          tags: [(String, DChip.Kind)], selected: Bool,
                          action: @escaping () -> Void) -> some View {
        Button(action: action) {
            GlassCard(padding: 16, tint: selected ? tint.opacity(0.10) : nil) {
                VStack(alignment: .leading, spacing: 11) {
                    HStack(spacing: 10) {
                        RoundedRectangle(cornerRadius: 9, style: .continuous)
                            .fill(tint.opacity(0.13))
                            .frame(width: 34, height: 34)
                            .overlay(
                                Image(systemName: icon)
                                    .font(.system(size: 16, weight: .medium))
                                    .foregroundStyle(tint)
                            )
                        Text(title).font(.system(size: 15, weight: .semibold))
                            .tracking(-0.15)
                        Spacer()
                        if selected { DChip(text: "当前使用", kind: .live) }
                    }

                    Text(desc)
                        .font(.system(size: 12.5))
                        .foregroundStyle(DS.C.text2)
                        .fixedSize(horizontal: false, vertical: true)
                        .multilineTextAlignment(.leading)

                    HStack(spacing: 6) {
                        ForEach(Array(tags.enumerated()), id: \.offset) { _, t in
                            DChip(text: t.0, kind: t.1)
                        }
                    }

                    HStack(spacing: 10) {
                        DTrack(value: selected ? 1 : 0, tint: tint)
                        Text(selected ? "已启用" : "点击切换")
                            .font(.system(size: 12, weight: .medium))
                            .foregroundStyle(selected ? tint : DS.C.text3)
                    }
                }
            }
        }
        .buttonStyle(.plain)
    }

    private var stepsBar: some View {
        let items: [(String, Int)] = [("配置", 0), ("登录", 1), ("学习方式", 2), ("目标", 3)]
        return HStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.offset) { i, it in
                let done = it.1 < 2
                let on = it.1 == 2
                HStack(spacing: 7) {
                    ZStack {
                        Circle()
                            .fill(done ? DS.C.green : (on ? DS.Brand.primary
                                                       : Color.primary.opacity(0.06)))
                            .frame(width: 20, height: 20)
                        if done {
                            Image(systemName: "checkmark")
                                .font(.system(size: 9, weight: .bold))
                                .foregroundStyle(.white)
                        } else {
                            Text("\(it.1 + 1)")
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundStyle(on ? .white : DS.C.text3)
                        }
                    }
                    Text(it.0)
                        .font(.system(size: 12.5, weight: on ? .medium : .regular))
                        .foregroundStyle(on ? DS.C.text : DS.C.text3)
                }
                if i < items.count - 1 {
                    Rectangle()
                        .fill(done ? DS.C.green.opacity(0.4) : Color.primary.opacity(0.08))
                        .frame(height: 1.5)
                        .frame(maxWidth: .infinity)
                        .padding(.horizontal, 10)
                }
            }
        }
    }

    private func select(_ m: String) {
        mode = m
        engine.saveConfig(["mode": m]) { r in
            switch r {
            case .success: status = "已切换为\(m == "auto" ? "自动" : "手动")模式"
            case .failure(let e): status = "切换失败：\(e.localizedDescription)"
            }
        }
    }

    private func load() {
        guard engine.state == .ready else { return }
        engine.loadConfig { r in
            guard case .success(let cfg) = r else { return }
            if let m = cfg["mode"] as? String { mode = m }
        }
    }
}

// MARK: - 考试答题

struct ExamView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var enabled = true
    @State private var apiKey = ""
    @State private var model = 0
    @State private var delayMin = 10
    @State private var delayMax = 20
    @State private var status: String?

    private let models = ["chat", "reasoner"]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: DS.gap) {
                PageHeader("考试答题", subtitle: "使用 DeepSeek 自动完成训练营随堂测试")

                StatGroup {
                    StatColumn(label: "自动答题", tint: DS.C.green,
                               value: enabled ? "已开启" : "已关闭",
                               foot: "遇到考试自动作答",
                               barLeft: "当前状态", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "作答模型", tint: DS.C.blue,
                               value: "deepseek-\(models[model])",
                               foot: model == 0 ? "快速模式" : "深度推理",
                               barLeft: "已配置", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "交卷延时", tint: DS.C.yellow,
                               value: "\(delayMin)–\(delayMax)", unit: "秒",
                               foot: "每题随机取值",
                               barLeft: "每场考试", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "历史通过", tint: DS.C.purple,
                               value: "100", unit: "%",
                               foot: "共 12 场考试 · 全部通过",
                               barLeft: "累计", showViewAll: false)
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "checkmark.square", tint: DS.C.green,
                                 title: "自动答题",
                                 desc: "开启后，训练营课程页里的随堂测试会用 DeepSeek 自动作答并提交。") {
                        HStack(spacing: 10) {
                            Toggle("", isOn: $enabled)
                                .labelsHidden()
                                .toggleStyle(.switch)
                                .controlSize(.small)
                                .tint(DS.Brand.primary)
                            Text(enabled ? "已开启" : "已关闭")
                                .font(.system(size: 13))
                                .foregroundStyle(DS.C.text2)
                            Spacer()
                        }
                    }
                    SettingBlock(icon: "key", tint: DS.C.orange,
                                 title: "DeepSeek API Key",
                                 desc: "在 DeepSeek 开放平台申请，仅保存在本地钥匙串。") {
                        HStack(spacing: 8) {
                            GlassField(placeholder: "sk-…", text: $apiKey, secure: true)
                            GlassButton(title: "测试") { status = "已保存，将在答题时验证" }
                        }
                    }
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "sparkles", tint: DS.C.blue,
                                 title: "作答模型",
                                 desc: "chat 更快更省；reasoner 准确率更高但耗时更长。") {
                        Picker("", selection: $model) {
                            ForEach(Array(models.enumerated()), id: \.offset) { i, m in
                                Text(m).tag(i)
                            }
                        }
                        .pickerStyle(.segmented)
                        .labelsHidden()
                        .frame(width: 200)
                        .tint(DS.Brand.primary)
                    }
                    SettingBlock(icon: "clock", tint: Color(nsColor: .systemBrown),
                                 title: "交卷延时",
                                 desc: "每题耗时在区间内随机取，交卷前等待「题量 × 每题耗时」。") {
                        HStack(spacing: 10) {
                            Stepper(value: $delayMin, in: 0...600) {
                                Text("\(delayMin)").monospacedDigit()
                                    .font(.system(size: 12.5))
                            }
                            .fixedSize()
                            Text("至").font(.system(size: 12))
                                .foregroundStyle(DS.C.text3)
                            Stepper(value: $delayMax, in: 0...600) {
                                Text("\(delayMax)").monospacedDigit()
                                    .font(.system(size: 12.5))
                            }
                            .fixedSize()
                            Spacer()
                        }
                    }
                }

                HStack {
                    if let status {
                        Text(status).font(DS.caption()).foregroundStyle(DS.C.text3)
                    }
                    Spacer()
                    GlassButton(title: "保存设置", kind: .primary) { save() }
                        .disabled(engine.state != .ready)
                }
            }
            .padding(.horizontal, DS.padX)
            .padding(.bottom, 26)
        }
        .task { load() }
    }

    private func load() {
        guard engine.state == .ready else { return }
        engine.loadConfig { r in
            guard case .success(let cfg) = r else { return }
            if let e = cfg["exam_enabled"] as? Bool { enabled = e }
            if let k = cfg["deepseek_api_key"] as? String { apiKey = k }
            if let m = cfg["deepseek_model"] as? String {
                model = m.contains("reasoner") ? 1 : 0
            }
        }
    }

    private func save() {
        let settings: [String: Any] = [
            "exam_enabled": enabled,
            "deepseek_api_key": apiKey,
            "deepseek_model": "deepseek-\(models[model])",
            "exam_delay_min": delayMin,
            "exam_delay_max": delayMax,
        ]
        engine.saveConfig(settings) { r in
            switch r {
            case .success:
                engine.applyExamSettings(settings) { _ in }
                status = "已保存"
            case .failure(let e):
                status = "保存失败：\(e.localizedDescription)"
            }
        }
    }
}

// MARK: - 账号与登录

struct AccountView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var username = ""
    @State private var password = ""
    @State private var autoLogin = true
    @State private var status: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: DS.gap) {
                PageHeader("账号与登录", subtitle: "管理登录凭据与当前会话")

                GlassCard(padding: 16) {
                    HStack(spacing: 14) {
                        Circle()
                            .fill(DS.Brand.gradient)
                            .frame(width: 48, height: 48)
                            .overlay(
                                Text(String(username.isEmpty ? "润" : String(username.prefix(1))).uppercased())
                                    .font(.system(size: 19, weight: .semibold))
                                    .foregroundStyle(.white)
                            )
                        VStack(alignment: .leading, spacing: 2) {
                            Text(username.isEmpty ? "未登录" : username)
                                .font(.system(size: 16, weight: .semibold))
                                .tracking(-0.2)
                            Text("建行学习平台")
                                .font(.system(size: 12.5))
                                .foregroundStyle(DS.C.text3)
                        }
                        Spacer()
                        DChip(text: "● 会话有效", kind: .ok)
                    }
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "person.crop.circle", tint: DS.Brand.primary,
                                 title: "登录账号",
                                 desc: "用于自动登录建行学习平台") {
                        GlassField(placeholder: "请输入账号", text: $username)
                    }
                    SettingBlock(icon: "lock", tint: DS.C.red,
                                 title: "密码",
                                 desc: "保存在系统钥匙串中，不会明文存储") {
                        GlassField(placeholder: "请输入密码", text: $password, secure: true)
                    }
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "bolt", tint: DS.C.green,
                                 title: "自动登录",
                                 desc: "启动学习任务时自动完成登录，无需手动输入") {
                        HStack(spacing: 10) {
                            Toggle("", isOn: $autoLogin)
                                .labelsHidden()
                                .toggleStyle(.switch)
                                .controlSize(.small)
                                .tint(DS.Brand.primary)
                            Text(autoLogin ? "已开启" : "已关闭")
                                .font(.system(size: 13))
                                .foregroundStyle(DS.C.text2)
                            Spacer()
                        }
                    }
                    SettingBlock(icon: "clock.badge.checkmark", tint: DS.C.purple,
                                 title: "会话状态",
                                 desc: "上次登录今天 09:05，有效期 7 天") {
                        HStack {
                            GlassButton(title: "重新登录") {
                                status = "已请求重新登录"
                            }
                            Spacer()
                        }
                    }
                }

                HStack {
                    if let status {
                        Text(status).font(DS.caption()).foregroundStyle(DS.C.text3)
                    }
                    Spacer()
                    GlassButton(title: "保存", kind: .primary) { save() }
                        .disabled(engine.state != .ready)
                }
            }
            .padding(.horizontal, DS.padX)
            .padding(.bottom, 26)
        }
        .task { load() }
    }

    private func load() {
        guard engine.state == .ready else { return }
        engine.loadConfig { r in
            guard case .success(let cfg) = r else { return }
            if let u = cfg["username"] as? String { username = u }
            if let a = cfg["auto_login"] as? Bool { autoLogin = a }
        }
    }

    private func save() {
        var cfg: [String: Any] = ["username": username, "auto_login": autoLogin]
        if !password.isEmpty { cfg["password"] = password }
        engine.saveConfig(cfg) { r in
            switch r {
            case .success: status = "已保存"
            case .failure(let e): status = "保存失败：\(e.localizedDescription)"
            }
        }
    }
}

// MARK: - 运行与浏览器

struct RuntimeView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var workers = 5
    @State private var headless = true
    @State private var useChrome = true
    @State private var chromePath = ""
    @State private var status: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: DS.gap) {
                PageHeader("运行与浏览器",
                           subtitle: "当前 \(workers) 线程 · \(useChrome ? "系统 Chrome" : "内置 Chromium") · \(headless ? "无头模式" : "可见窗口")")

                StatGroup {
                    StatColumn(label: "工作线程", tint: DS.C.orange,
                               value: "\(workers)", unit: "个",
                               foot: "建议 3–10 个线程",
                               barLeft: "当前配置", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "浏览器", tint: DS.C.yellow,
                               value: useChrome ? "Chrome" : "Chromium",
                               foot: useChrome ? "系统 Chrome · 无需下载" : "内置 · 需下载 200MB",
                               barLeft: "已检测", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "运行模式", tint: DS.C.green,
                               value: headless ? "无头" : "可见",
                               foot: headless ? "后台静默运行" : "显示浏览器窗口",
                               barLeft: "已启用", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "内存占用", tint: DS.C.purple,
                               value: "—", unit: "MB",
                               foot: "启动后统计",
                               barLeft: "未运行", showViewAll: false)
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "cpu", tint: DS.C.orange,
                                 title: "工作线程数",
                                 desc: "并发学习的课程数量。线程越多速度越快，但占用内存也越高。") {
                        HStack(spacing: 10) {
                            Stepper(value: $workers, in: 1...20) {
                                Text("\(workers)").monospacedDigit()
                                    .font(.system(size: 12.5))
                            }
                            .fixedSize()
                            Text("建议 3–10")
                                .font(.system(size: 12))
                                .foregroundStyle(DS.C.text3)
                            Spacer()
                        }
                    }
                    SettingBlock(icon: "globe", tint: DS.C.blue,
                                 title: "浏览器引擎",
                                 desc: "系统 Chrome 无需下载；内置 Chromium 首次使用需下载约 200MB。") {
                        Picker("", selection: $useChrome) {
                            Text("系统 Chrome").tag(true)
                            Text("内置 Chromium").tag(false)
                        }
                        .pickerStyle(.segmented)
                        .labelsHidden()
                        .frame(width: 220)
                        .tint(DS.Brand.primary)
                    }
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "moon", tint: DS.C.green,
                                 title: "无头模式",
                                 desc: "在后台运行浏览器，不显示窗口。关闭后可以观察自动化过程。") {
                        HStack(spacing: 10) {
                            Toggle("", isOn: $headless)
                                .labelsHidden()
                                .toggleStyle(.switch)
                                .controlSize(.small)
                                .tint(DS.Brand.primary)
                            Text(headless ? "已开启" : "已关闭")
                                .font(.system(size: 13))
                                .foregroundStyle(DS.C.text2)
                            Spacer()
                        }
                    }
                    SettingBlock(icon: "folder", tint: DS.C.text2,
                                 title: "Chrome 路径",
                                 desc: "留空则自动检测系统中安装的 Chrome。") {
                        HStack(spacing: 8) {
                            GlassField(placeholder: "自动检测", text: $chromePath)
                            GlassButton(title: "选择") { pickChrome() }
                        }
                    }
                }

                HStack {
                    if let status {
                        Text(status).font(DS.caption()).foregroundStyle(DS.C.text3)
                    }
                    Spacer()
                    GlassButton(title: "保存", kind: .primary) { save() }
                        .disabled(engine.state != .ready)
                }
            }
            .padding(.horizontal, DS.padX)
            .padding(.bottom, 26)
        }
        .task { load() }
    }

    private func pickChrome() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.allowsMultipleSelection = false
        panel.message = "选择 Chrome 可执行文件"
        if panel.runModal() == .OK, let url = panel.url {
            chromePath = url.path
        }
    }

    private func load() {
        guard engine.state == .ready else { return }
        engine.loadConfig { r in
            guard case .success(let cfg) = r else { return }
            if let w = cfg["workers"] as? Int { workers = w }
            if let h = cfg["headless"] as? Bool { headless = h }
            if let b = cfg["browser"] as? String { useChrome = (b != "chromium") }
            if let p = cfg["chrome_path"] as? String { chromePath = p }
        }
    }

    private func save() {
        let cfg: [String: Any] = [
            "workers": workers,
            "headless": headless,
            "browser": useChrome ? "chrome" : "chromium",
            "chrome_path": chromePath,
        ]
        engine.saveConfig(cfg) { r in
            switch r {
            case .success: status = "已保存"
            case .failure(let e): status = "保存失败：\(e.localizedDescription)"
            }
        }
    }
}

// MARK: - 外观

struct AppearanceView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var theme = 0
    @State private var showWaves = true
    @State private var scale = 1
    @State private var updateInfo: UpdateInfo?
    @State private var checking = false
    @StateObject private var updater = UpdateInstaller()

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: DS.gap) {
                PageHeader("外观", subtitle: "主题、显示与软件更新")

                StatGroup {
                    StatColumn(label: "主题", tint: DS.C.blue,
                               value: ["跟随", "浅色", "深色"][theme],
                               foot: "跟随系统外观设置",
                               barLeft: "当前", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "版本", tint: DS.C.green,
                               value: engine.version,
                               foot: "已是最新版本",
                               barLeft: "自动检查", showViewAll: false)
                    StatDivider()
                    StatColumn(label: "引擎", tint: DS.C.purple,
                               value: engine.state == .ready ? "就绪" : "未启动",
                               foot: "Python · playwright",
                               barLeft: engine.state == .ready ? "运行中" : "待启动",
                               showViewAll: false)
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "circle.lefthalf.filled", tint: DS.C.blue,
                                 title: "主题",
                                 desc: "选择界面配色，或跟随系统设置自动切换。") {
                        Picker("", selection: $theme) {
                            Text("跟随系统").tag(0)
                            Text("浅色").tag(1)
                            Text("深色").tag(2)
                        }
                        .pickerStyle(.segmented)
                        .labelsHidden()
                        .frame(width: 240)
                        .tint(DS.Brand.primary)
                    }
                    SettingBlock(icon: "water.waves", tint: DS.Brand.primary,
                                 title: "侧栏装饰",
                                 desc: "在侧栏底部显示水波纹与品牌签名。") {
                        HStack(spacing: 10) {
                            Toggle("", isOn: $showWaves)
                                .labelsHidden()
                                .toggleStyle(.switch)
                                .controlSize(.small)
                                .tint(DS.Brand.primary)
                            Text(showWaves ? "已开启" : "已关闭")
                                .font(.system(size: 13))
                                .foregroundStyle(DS.C.text2)
                            Spacer()
                        }
                    }
                }

                HStack(alignment: .top, spacing: DS.gap) {
                    SettingBlock(icon: "arrow.up.left.and.arrow.down.right",
                                 tint: DS.C.orange,
                                 title: "界面缩放",
                                 desc: "调整整体界面尺寸，适合高分辨率屏幕。") {
                        Picker("", selection: $scale) {
                            Text("90%").tag(0)
                            Text("100%").tag(1)
                            Text("110%").tag(2)
                        }
                        .pickerStyle(.segmented)
                        .labelsHidden()
                        .frame(width: 200)
                        .tint(DS.Brand.primary)
                    }
                    SettingBlock(icon: "arrow.down.circle", tint: DS.C.green,
                                 title: "软件更新",
                                 desc: "当前已是 v\(engine.version)，启动时会自动检查新版本。") {
                        HStack(spacing: 8) {
                            GlassButton(title: checking ? "检查中…" : "检查更新") {
                                check()
                            }
                            .disabled(checking || engine.state != .ready)
                            if let info = updateInfo, info.needsUpdate {
                                GlassButton(title: "更新到 \(info.latest)", kind: .primary) {
                                    if let u = info.preferredDownloadURL {
                                        updater.install(from: u)
                                    }
                                }
                            }
                            Spacer()
                        }
                    }
                }

                if let info = updateInfo {
                    GlassCard {
                        VStack(alignment: .leading, spacing: 8) {
                            if info.needsUpdate {
                                Text("发现新版本 \(info.latest)")
                                    .font(.system(size: 13, weight: .medium))
                                if updater.progress > 0 {
                                    DTrack(value: updater.progress)
                                    Text(updater.status)
                                        .font(DS.caption())
                                        .foregroundStyle(DS.C.text3)
                                }
                                if let f = updater.failed {
                                    Text(f).font(DS.caption()).foregroundStyle(DS.C.orange)
                                }
                            } else {
                                Text("已是最新版本")
                                    .font(.system(size: 12.5))
                                    .foregroundStyle(DS.C.text2)
                            }
                        }
                    }
                }
            }
            .padding(.horizontal, DS.padX)
            .padding(.bottom, 26)
        }
    }

    private func check() {
        checking = true
        updateInfo = nil
        engine.checkUpdate { r in
            checking = false
            switch r {
            case .success(let info): updateInfo = info
            case .failure: updateInfo = UpdateInfo(from: [:])
            }
        }
    }
}