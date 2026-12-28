import AppKit
import SwiftUI

private struct SettingsScaffold<Content: View>: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    let title: String
    let detail: String
    @ViewBuilder let content: Content

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageTitle(title: title, detail: detail)
                    .foregroundStyle(Tide.ink)
                    .padding(.horizontal, 22)
                    .padding(.vertical, 18)
                    .background {
                        FluxRibbon()
                            .mask(LinearGradient(stops: [.init(color: .clear, location: 0.42),
                                                         .init(color: .white, location: 0.70)],
                                                 startPoint: .leading, endPoint: .trailing))
                            .background(Tide.fog)
                    }
                    .clipShape(.rect(cornerRadius: 20))
                if model.guiding(model.page) {
                    SetupProgress()
                }
                content
            }
            .frame(maxWidth: 790)
            .animation(reduceMotion || model.configuration.reducedMotion ? nil : Tide.spring,
                       value: model.configuration.theme)
            .padding(.horizontal, Tide.contentPadding)
            .padding(.top, 22)
            .padding(.bottom, 26)
            .frame(maxWidth: .infinity)
        }
    }
}

private struct SetupProgress: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.accessibilityReduceMotion) private var reduced

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("初次设置").font(.headline)
                Spacer()
                Text("已完成 \(InitialSetup.steps.count - model.setup.remaining.count) / \(InitialSetup.steps.count)")
                    .monospacedDigit().foregroundStyle(Tide.muted)
            }
            HStack(spacing: 10) {
                ForEach(Array(InitialSetup.steps.enumerated()), id: \.element) { index, step in
                    if index > 0 { Rectangle().fill(Tide.edge).frame(height: 1) }
                    let done = !model.setup.remaining.contains(step)
                    let selected = step == model.page
                    HStack(spacing: 7) {
                        Image(systemName: done ? "checkmark.circle.fill" : "\(index + 1).circle.fill")
                            .font(.title3).foregroundStyle(done ? Tide.sea : selected ? Tide.blue : Tide.muted)
                        Text(step.title).fontWeight(selected ? .semibold : .regular)
                            .foregroundStyle(selected ? Tide.ink : Tide.muted)
                    }
                    .fixedSize()
                    .accessibilityElement(children: .combine)
                    .accessibilityLabel("\(step.title)，\(done ? "已完成" : selected ? "当前步骤" : "待设置")")
                }
            }
        }
        .padding(.horizontal, 20).padding(.vertical, 16)
        .modifier(Surface())
        .animation(reduced || model.configuration.reducedMotion ? nil : Tide.dissolve, value: model.setup.remaining)
    }
}

private struct SaveBar<Actions: View>: View {
    @EnvironmentObject private var model: WorkspaceModel
    let feedback: String?
    let busy: Bool
    @ViewBuilder let actions: Actions

    var body: some View {
        HStack {
            if busy { ProgressView().controlSize(.small) }
            if let feedback {
                Text(feedback)
                    .font(.system(size: 12))
                    .foregroundStyle(.secondary)
                    .textSelection(.enabled)
            }
            else if model.active {
                Label("保存后将安全停止当前任务，再按新设置启动。", systemImage: "arrow.triangle.2.circlepath")
                    .font(.system(size: 12)).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            Spacer()
            actions.controlSize(.large).disabled(model.status == .stopping || model.installationRequested)
        }
        .padding(.vertical, 2)
    }
}

struct LearningSettingsView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Namespace private var modes
    @State private var mode: LearningMode
    @State private var stopMode: String
    @State private var central: GoalSettings
    @State private var online: GoalSettings
    @State private var links: String
    @State private var inspectedLinks: String?
    @State private var parsed: [String] = []
    @State private var types: [String: Int] = [:]
    @State private var invalid = 0
    @State private var parsingFailed = false
    private var isParsing: Bool { mode == .manual && inspectedLinks != links && !parsingFailed }
    private var expanding: Bool { isParsing && links.localizedCaseInsensitiveContains("s.u.ccb.com/") }
    @State private var busy = false
    @State private var feedback: String?

    init(config: WorkspaceConfiguration) {
        _mode = State(initialValue: config.mode)
        _stopMode = State(initialValue: config.stopMode)
        _central = State(initialValue: config.goal(.central))
        _online = State(initialValue: config.goal(.online))
        _links = State(initialValue: config.urls.joined(separator: "\n"))
    }

    var body: some View {
        SettingsScaffold(title: "学习设置", detail: "按培训目标安排课程，或直接学习指定链接。") {
            GlassEffectContainer(spacing: 10) {
                HStack(spacing: 12) {
                    modeButton(.auto, detail: "集中培训与网络自学")
                    modeButton(.manual, detail: "课程、专题班、训练营与考试")
                }
            }

            if mode == .auto {
                VStack(spacing: 12) {
                    SectionSurface(title: "达到目标时的停止依据", icon: "stop.circle") {
                        Picker("停止依据", selection: $stopMode) {
                            Text("平台学时（联网）").tag("network")
                            Text("程序内部计数").tag("internal")
                        }
                        .pickerStyle(.segmented)
                        .labelsHidden()
                        Text("平台学时可能延迟更新，按平台停止可能多学。内部计数从本次起始学时累加，整门课程完成后计入采集到的学时。最终以平台为准。")
                            .font(.system(size: 12)).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    goalCard(.central, settings: $central)
                    goalCard(.online, settings: $online)
                }
                .transition(.opacity)
            } else {
                manualEditor
                    .transition(.opacity)
            }

        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            SaveBar(feedback: expanding ? "短链接展开后即可保存或开始学习" : learningFeedback, busy: busy || (isParsing && !expanding)) {
                if !model.active {
                    Button(model.guiding(.learning) ? "仅保存" : "保存") { Task { await save(start: false) } }
                        .buttonStyle(.glass)
                        .disabled(model.guiding(.learning) && !validTask)
                }
                Button(model.active ? "保存并重新开始" : "保存并开始") {
                    Task { await save(start: true) }
                }
                .buttonStyle(.glassProminent)
                .disabled(!validTask || !model.configuration.hasRuntimeSettings || !model.account.configured
                          || model.status == .stopping || model.installationRequested)
            }
            .disabled(!model.connected || busy || isParsing || (mode == .manual && parsingFailed) || !validInput)
            .frame(maxWidth: 790)
            .padding(.horizontal, Tide.contentPadding)
            .padding(.vertical, 13)
            .frame(maxWidth: .infinity)
            .background(.regularMaterial)
        }
        .task(id: links) { await inspectLinks(links) }
        .onChange(of: expanding, initial: true) { _, pending in model.resolvingLinks = pending }
        .onDisappear { model.resolvingLinks = false }
        .animation(reduceMotion || model.configuration.reducedMotion ? nil : Tide.spring, value: central.source)
        .animation(reduceMotion || model.configuration.reducedMotion ? nil : Tide.spring, value: online.source)
    }

    private var learningFeedback: String? {
        if !validInput { return "自定义学时需大于 0。" }
        if model.guiding(.learning) && !validTask {
            return mode == .manual ? "请添加有效链接。" : "请选择至少一项目标。"
        }
        return feedback
    }

    private var validInput: Bool {
        mode == .manual || (central.isValid && online.isValid)
    }

    private var validTask: Bool {
        mode == .manual ? !parsed.isEmpty : central.isEnabled || online.isEnabled
    }

    private func modeButton(_ choice: LearningMode, detail: String) -> some View {
        let selected = choice == mode
        return Button {
            withAnimation(reduceMotion || model.configuration.reducedMotion ? Tide.dissolve : Tide.spring) {
                mode = choice
                feedback = nil
            }
        } label: {
            HStack(alignment: .top, spacing: 11) {
                Image(systemName: choice.icon)
                    .font(.system(size: 18, weight: .medium))
                    .foregroundStyle(Tide.accent)
                    .frame(width: 24)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 5) {
                    Text(choice.title).font(.system(size: 14, weight: .semibold))
                    Text(detail).font(.system(size: 11)).foregroundStyle(.secondary)
                }
                Spacer(minLength: 0)
                if selected {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundStyle(Tide.accent)
                        .accessibilityHidden(true)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(16)
            .contentShape(.rect(cornerRadius: 18))
            .glassEffect(selected ? .regular.tint(Tide.accent.opacity(0.20)).interactive() : .regular.interactive(),
                         in: .rect(cornerRadius: 18))
        }
        .buttonStyle(.plain)
        .glassEffectID(choice.rawValue, in: modes)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    private func goalCard(_ phase: TrainingPhase, settings: Binding<GoalSettings>) -> some View {
        SectionSurface(title: phase.title, icon: phase.icon) {
            SettingLine(title: "目标来源", detail: settings.wrappedValue.source == .required
                        ? "从学习中心读取该类别的应训学时。" : "") {
                Picker("目标来源", selection: settings.source) {
                    ForEach(GoalSettings.Source.allCases, id: \.self) { option in
                        Text(option.title).tag(option)
                    }
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .accessibilityLabel("\(phase.title)目标来源")
            }
            if settings.wrappedValue.source != .disabled {
                Divider()
                SettingLine(title: "目标方式", detail: "总目标包含已训学时。追加学时从本次开始计算。") {
                    Picker("目标方式", selection: settings.mode) {
                        ForEach(GoalSettings.Mode.allCases, id: \.self) { option in
                            Text(option.title).tag(option)
                        }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                }
            }
            if settings.wrappedValue.source == .custom {
                Divider()
                SettingLine(title: "目标学时", detail: settings.wrappedValue.isValid ? "" : "请输入大于 0 的学时。") {
                    TextField("学时", value: settings.value, format: .number.precision(.fractionLength(0...2)))
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 92)
                }
            }
            if phase == .central, !model.configuration.tags.isEmpty,
               settings.wrappedValue.source != .disabled {
                Divider()
                Label(model.configuration.tags.joined(separator: "、"), systemImage: "tag")
                    .font(.system(size: 11))
                    .foregroundStyle(.secondary)
                    .accessibilityLabel("上次使用的标签")
            }
        }
    }

    private var manualEditor: some View {
        SectionSurface(title: "学习链接", icon: "link") {
            Text("每行一个链接。粘贴建行学习短链接后会自动展开。")
                .font(.system(size: 12))
                .foregroundStyle(.secondary)
            TextEditor(text: $links)
                .font(.system(size: 12, design: .monospaced))
                .scrollContentBackground(.hidden)
                .padding(8)
                .frame(minHeight: 160)
                .background(Tide.canvas, in: .rect(cornerRadius: 11))
                .accessibilityLabel("学习链接，每行一个")
                .accessibilityIdentifier("learning-links")
            HStack(spacing: 7) {
                if expanding {
                    if reduceMotion || model.configuration.reducedMotion {
                        Image(systemName: "link")
                    } else {
                        ProgressView().controlSize(.small).tint(Color.accentColor)
                    }
                }
                Text(linkSummary)
                    .font(.system(size: 11, weight: .medium))
                    .foregroundStyle(expanding ? Color.accentColor : (invalid > 0 ? Color.orange : Color.secondary))
                if parsingFailed {
                    Button("重试") { Task { await inspectLinks(links) } }
                }
            }
            .animation(reduceMotion || model.configuration.reducedMotion ? nil : .easeOut(duration: 0.18), value: expanding)
        }
    }

    private var linkSummary: String {
        if parsingFailed { return "链接识别失败" }
        if isParsing { return expanding ? "正在展开短链接…" : "正在识别链接…" }
        if links.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { return "等待输入链接" }
        let counts = types.keys.sorted().compactMap { name in
            types[name].flatMap { $0 > 0 ? "\(name) \($0)" : nil }
        }
        let hint = types["短链接", default: 0] > 0 ? ["短链接暂未展开，开始时重试"] : []
        let errors = invalid > 0 ? ["无效 \(invalid)"] : []
        return (["已识别 \(parsed.count) 个"] + counts + errors + hint).joined(separator: " · ")
    }

    private func inspectLinks(_ text: String) async {
        parsingFailed = false
        if inspectedLinks == text { return }
        do {
            try await Task.sleep(for: .milliseconds(300))
            let reply = try await model.engine.request("input.parse_urls", ["text": text, "expand": true])
            guard !Task.isCancelled, links == text else { return }
            parsed = reply["urls"] as? [String] ?? []
            types = reply["types"] as? [String: Int] ?? [:]
            invalid = reply["invalid"] as? Int ?? 0
            let expanded = reply["text"] as? String ?? text
            inspectedLinks = expanded
            if expanded != text { links = expanded }
        } catch {
            if !Task.isCancelled && links == text { parsingFailed = true }
        }
    }

    private func save(start: Bool) async {
        guard !busy, mode != .manual || inspectedLinks == links else { return }
        busy = true
        defer { busy = false }
        do {
            var patch = central.patch(.central).merging(online.patch(.online)) { _, new in new }
            patch["mode"] = mode.rawValue
            patch["manual_urls"] = parsed
            patch["goal_stop_mode"] = stopMode
            patch["study_goal"] = 0
            let wasActive = model.active
            try await model.save(patch, restart: true, setupStep: .learning)
            feedback = "已保存"
            if start {
                model.page = .dashboard
                if !wasActive { await model.start() }
            }
        } catch {
            feedback = error.localizedDescription
        }
    }
}

struct LoginChoiceView: View {
    @EnvironmentObject private var model: WorkspaceModel
    let intent: LoginIntent
    @State private var busy = false
    @State private var feedback: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack(spacing: 14) {
                Image(systemName: "key.fill")
                    .font(.title2)
                    .foregroundStyle(Tide.accent)
                    .frame(width: 46, height: 46)
                    .glassEffect(.regular.tint(Tide.sea.opacity(0.12)), in: .circle)
                VStack(alignment: .leading, spacing: 4) {
                    Text("选择登录方式").font(.title2.bold()).accessibilityAddTraits(.isHeader)
                    Text("登录学习平台后继续\(intent.rawValue)").foregroundStyle(Tide.muted)
                }
            }
            Text("选择“使用已存密码”后，润物的登录组件 MoistenEngine 可能会请求读取钥匙串中“Moisten”保存的学习平台密码。")
            Text("如果 macOS 弹出授权窗口，请只在系统窗口输入“登录”钥匙串密码（通常是 Mac 开机密码）。选择“允许”即可，无需选择“始终允许”。")
                .foregroundStyle(Tide.muted)
            Label("本次手动登录会打开浏览器，不读取钥匙串，也不改变登录设置。", systemImage: "safari")
                .font(.callout).foregroundStyle(Tide.muted)
            if let feedback {
                Text(feedback).foregroundStyle(.secondary).accessibilityAddTraits(.isStaticText)
            }
            HStack(spacing: 10) {
                Button("取消", role: .cancel) { model.pendingLogin = nil }
                    .keyboardShortcut(.cancelAction)
                Spacer()
                if busy { ProgressView().controlSize(.small) }
                Button("本次手动登录") { proceed(manual: true) }
                    .buttonStyle(.glass)
                Button("使用已存密码") { proceed(manual: false) }
                    .buttonStyle(.glassProminent)
            }
            .controlSize(.large)
            .disabled(busy)
        }
        .fixedSize(horizontal: false, vertical: true)
        .foregroundStyle(Tide.ink)
        .frame(width: 440)
        .padding(26)
        .interactiveDismissDisabled(busy)
    }

    private func proceed(manual: Bool) {
        guard !busy else { return }
        busy = true
        Task {
            defer { busy = false }
            do { try await model.continueLogin(intent, manual: manual) }
            catch { feedback = error.localizedDescription }
        }
    }
}

private struct PasswordEntry: View {
    let prompt: String
    @Binding var password: String
    @State private var revealed = false
    @FocusState private var editing: Bool
    @Environment(\.controlActiveState) private var windowState

    var body: some View {
        HStack(spacing: 4) {
            Group {
                if revealed {
                    TextField(prompt, text: $password)
                        .autocorrectionDisabled()
                        .privacySensitive()
                } else {
                    SecureField(prompt, text: $password)
                }
            }
            .textFieldStyle(.plain)
            .focused($editing)
            .accessibilityLabel("密码")
            .frame(minWidth: 0, maxWidth: .infinity)

            Button {
                revealed.toggle()
                editing = true
            } label: {
                Image(systemName: revealed ? "eye.slash" : "eye")
                    .foregroundStyle(.secondary)
                    .frame(width: 26, height: 24)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(password.isEmpty)
            .help(revealed ? "隐藏密码" : "显示本次输入的密码")
            .accessibilityLabel(revealed ? "隐藏密码" : "显示本次输入的密码")
        }
        .padding(.leading, 7)
        .padding(.trailing, 3)
        .frame(width: 220)
        .background(Color(nsColor: .textBackgroundColor), in: .rect(cornerRadius: 6))
        .overlay {
            RoundedRectangle(cornerRadius: 6)
                .strokeBorder(editing ? Color.accentColor : Color(nsColor: .separatorColor),
                              lineWidth: editing ? 2 : 1)
                .allowsHitTesting(false)
        }
        .onChange(of: password.isEmpty) { if password.isEmpty { revealed = false } }
        .onChange(of: windowState) { if windowState != .key { revealed = false } }
    }
}

struct AccountView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @State private var username: String
    @State private var password = ""
    @State private var autoLogin: Bool
    @State private var busy = false
    @State private var feedback: String?

    init(settings: AccountSettings) {
        _username = State(initialValue: settings.username)
        _autoLogin = State(initialValue: settings.autoLogin)
    }

    var body: some View {
        SettingsScaffold(title: "账号与登录", detail: "设置登录方式并复用已保存的浏览器会话。") {
            SectionSurface(title: "学习平台账号", icon: "person.crop.circle") {
                SettingLine(title: "统一认证账号") {
                    TextField("账号", text: $username)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 220)
                }
                Divider()
                SettingLine(title: "登录方式", detail: autoLogin
                            ? "自动填写已保存的账号和密码。"
                            : "在浏览器中登录，润物不会读取钥匙串。") {
                    Picker("登录方式", selection: $autoLogin) {
                        Text("自动登录").tag(true)
                        Text("手动登录").tag(false)
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .frame(width: 220)
                }
                if autoLogin {
                    Divider()
                    SettingLine(title: "密码", detail: keptPassword ? "已保存密码。输入新密码可更换。" : "") {
                        PasswordEntry(prompt: keptPassword ? "已保存" : "输入密码", password: $password)
                    }
                    Label(password.isEmpty && keptPassword
                          ? "启动时不会读取密码。开始学习或同步学时时，可选择使用已存密码或手动登录。"
                          : "保存时，MoistenEngine 会将学习平台密码存入 Mac 钥匙串。若系统要求授权，请只在系统窗口输入钥匙串密码。",
                          systemImage: "lock.shield")
                        .font(.callout).foregroundStyle(Tide.muted)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            SaveBar(feedback: feedback, busy: busy) {
                Button(saveTitle) {
                    Task { await save() }
                }
                    .buttonStyle(.glassProminent)
                    .disabled(!valid || busy || !model.connected)
            }
        }
    }

    private var saveTitle: String {
        if model.active { return "保存并重新开始" }
        if model.guiding(.account) { return "保存并继续" }
        return autoLogin && !password.isEmpty ? "保存到钥匙串" : "保存账号"
    }

    private var keptPassword: Bool {
        username.trimmingCharacters(in: .whitespacesAndNewlines) == model.account.username && model.account.hasPassword
    }

    private var valid: Bool {
        !username.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            && (!autoLogin || keptPassword || !password.isEmpty)
    }

    private func save() async {
        busy = true
        defer { busy = false }
        do {
            try await model.saveAccount(username: username, password: password, autoLogin: autoLogin)
            feedback = "已保存"
            password = ""
        } catch {
            feedback = error.localizedDescription
        }
    }
}

struct BrowserSettingsView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @State private var workers: Int
    @State private var headless: Bool
    @State private var browser: String
    @State private var path: String
    @State private var busy = false
    @State private var feedback: String?

    init(config: WorkspaceConfiguration) {
        _workers = State(initialValue: config.workers)
        _headless = State(initialValue: config.headless)
        _browser = State(initialValue: config.browser)
        _path = State(initialValue: config.chromePath)
    }

    var body: some View {
        SettingsScaffold(title: "运行与浏览器", detail: "控制并发数量、浏览器和窗口显示方式。") {
            SectionSurface(title: "运行方式", icon: "slider.horizontal.3") {
                SettingLine(title: "并发线程数", detail: "可同时处理 1–20 个学习任务。") {
                    Stepper(value: $workers, in: 1...20) {
                        Text("\(workers) 个").monospacedDigit()
                    }
                    .frame(width: 100)
                    .accessibilityLabel("并发线程数")
                }
                Divider()
                SettingLine(title: "后台运行", detail: "自动登录时可隐藏浏览器窗口。") {
                    Toggle("后台运行", isOn: $headless)
                        .toggleStyle(.switch)
                        .labelsHidden()
                }
            }
            SectionSurface(title: "浏览器", icon: "macwindow") {
                SettingLine(title: "浏览器来源", detail: "内置 Chromium 首次使用时会自动下载。") {
                    Picker("浏览器来源", selection: $browser) {
                        Text("本地 Chrome").tag("chrome")
                        Text("内置 Chromium").tag("chromium")
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                }
                if browser == "chrome" {
                    Divider()
                    SettingLine(title: "Chrome 路径", detail: "留空时自动查找本机安装位置。") {
                        HStack {
                            TextField("自动查找", text: $path)
                                .textFieldStyle(.roundedBorder)
                                .frame(width: 185)
                                .accessibilityLabel("Chrome 路径")
                            Button("选择…", action: chooseBrowser).buttonStyle(.glass)
                        }
                    }
                }
            }
            SaveBar(feedback: feedback, busy: busy) {
                Button(model.active ? "保存并重新开始" : model.guiding(.browser) ? "保存并继续" : "保存") {
                    Task { await save() }
                }
                .buttonStyle(.glassProminent)
                .disabled(busy || !model.connected)
            }
        }
    }

    private func chooseBrowser() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.prompt = "选择"
        panel.begin { result in
            if result == .OK, let url = panel.url {
                path = url.pathExtension == "app"
                    ? Bundle(url: url)?.executableURL?.path ?? url.path
                    : url.path
            }
        }
    }

    private func save() async {
        busy = true
        defer { busy = false }
        do {
            try await model.save([
                "workers": workers, "headless": headless, "browser": browser,
                "chrome_path": browser == "chrome" ? path.trimmingCharacters(in: .whitespacesAndNewlines) : "",
            ], restart: true, setupStep: .browser)
            feedback = "已保存"
        } catch {
            feedback = error.localizedDescription
        }
    }
}

struct ExamSettingsView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @State private var enabled: Bool
    @State private var key = ""
    @State private var examModel: String
    @State private var thinking: Bool
    @State private var minimum: Double
    @State private var maximum: Double
    @State private var busy = false
    @State private var feedback: String?

    init(config: WorkspaceConfiguration) {
        _enabled = State(initialValue: config.examsEnabled)
        _examModel = State(initialValue: config.examModel)
        _thinking = State(initialValue: config.examThinking)
        _minimum = State(initialValue: config.examMin)
        _maximum = State(initialValue: config.examMax)
    }

    var body: some View {
        SettingsScaffold(title: "考试答题", detail: "管理 DeepSeek 连接、答题方式和交卷等待时间。") {
            SectionSurface(title: "答题方式", icon: "checkmark.seal") {
                SettingLine(title: "自动答题", detail: "启用后，符合条件的考试使用已配置的模型。") {
                    Toggle("自动答题", isOn: $enabled).toggleStyle(.switch).labelsHidden()
                }
                Divider()
                SettingLine(title: "DeepSeek API Key", detail: model.configuration.hasExamKey ? "留空可继续使用已保存的密钥。" : "") {
                    SecureField(model.configuration.hasExamKey ? "已保存" : "输入 API Key", text: $key)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 220)
                }
                Divider()
                SettingLine(title: "模型") {
                    TextField("模型", text: $examModel)
                        .textFieldStyle(.roundedBorder)
                        .frame(width: 175)
                }
                Divider()
                SettingLine(title: "深度思考") {
                    Toggle("深度思考", isOn: $thinking).toggleStyle(.switch).labelsHidden()
                }
            }
            SectionSurface(title: "交卷延时", icon: "timer") {
                SettingLine(title: "每题等待范围", detail: "按题量计算整场交卷等待时间。可填写 0–600 秒。") {
                    HStack(spacing: 7) {
                        TextField("最短秒数", value: $minimum, format: .number)
                            .accessibilityLabel("每题最短秒数")
                        Text("–").foregroundStyle(.secondary)
                        TextField("最长秒数", value: $maximum, format: .number)
                            .accessibilityLabel("每题最长秒数")
                        Text("秒").foregroundStyle(.secondary)
                    }
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 175)
                }
            }
            SaveBar(feedback: feedback, busy: busy) {
                Button("测试连接") { Task { await test() } }
                    .buttonStyle(.glass)
                    .disabled(cleanKey.isEmpty && !model.configuration.hasExamKey)
                Button(model.active ? "保存并重新开始" : "保存") { Task { await save() } }
                    .buttonStyle(.glassProminent)
                    .disabled(!valid)
            }
            .disabled(busy || !model.connected)
        }
    }

    private var cleanKey: String { key.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var valid: Bool {
        (0...600).contains(minimum) && (minimum...600).contains(maximum)
            && (!enabled || !cleanKey.isEmpty || model.configuration.hasExamKey)
    }

    private var patch: [String: Any] {
        var fields: [String: Any] = [
            "exam_enabled": enabled, "deepseek_model": examModel.trimmingCharacters(in: .whitespacesAndNewlines),
            "deepseek_thinking": thinking, "exam_delay_min": minimum, "exam_delay_max": maximum,
        ]
        if !cleanKey.isEmpty { fields["deepseek_api_key"] = cleanKey }
        return fields
    }

    private func test() async {
        busy = true
        defer { busy = false }
        feedback = "正在测试连接…"
        do {
            let response = try await model.engine.request("exam.test_connection", patch, timeout: 72)
            feedback = "\(response["model"] as? String ?? "模型") 响应正常"
        } catch {
            feedback = error.localizedDescription
        }
    }

    private func save() async {
        busy = true
        defer { busy = false }
        do {
            try await model.save(patch, restart: true)
            key = ""
            feedback = "已保存"
        } catch {
            feedback = error.localizedDescription
        }
    }
}

struct AppearanceView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @ObservedObject var updater: SparkleUpdater
    @State private var feedback: String?
    @State private var saving = false

    var body: some View {
        SettingsScaffold(title: "外观与更新", detail: "选择显示方式并管理原生版软件更新。") {
            appearanceSettings
            updateSettings
        }
    }

    private var appearanceSettings: some View {
        SectionSurface(title: "显示", icon: "circle.lefthalf.filled") {
            SettingLine(title: "主题") {
                Picker("主题", selection: appearanceBinding("theme_mode", model.configuration.theme)) {
                    Text("跟随系统").tag("auto")
                    Text("浅色").tag("light")
                    Text("深色").tag("dark")
                }
                .pickerStyle(.segmented)
                .labelsHidden()
            }
            Divider()
            SettingLine(title: "减少动态效果", detail: "静止粒子光场，关闭课程轮播和位移动效。") {
                Toggle("减少动态效果", isOn: appearanceBinding("reduced_motion", model.configuration.reducedMotion))
                    .toggleStyle(.switch)
                    .labelsHidden()
            }
            if let feedback {
                Text(feedback).font(.system(size: 12)).foregroundStyle(.secondary)
            }
        }
        .disabled(saving || !model.connected)
    }

    private var updateSettings: some View {
        SectionSurface(title: "软件更新", icon: "arrow.down.circle") {
            SettingLine(title: "当前版本 \(model.version)", detail: updater.status) {
                Button(updater.availableVersion.map { "查看更新 \($0)" } ?? "检查更新…") {
                    updater.check()
                }
                .buttonStyle(.borderedProminent)
                .disabled(!updater.canCheck || model.installationRequested)
            }
            SettingLine(title: "自动检查更新", detail: "安装前会请你确认，并先停止学习任务。") {
                Toggle("自动检查更新", isOn: Binding(
                    get: { updater.automatic },
                    set: { updater.setAutomatic($0) }
                )).labelsHidden().toggleStyle(.switch).disabled(!updater.started)
            }
            if updater.failed {
                Link("前往发布页手动下载", destination: URL(string: "https://signxer.github.io/Moisten/")!)
            }
        }
    }

    private func appearanceBinding<Value>(_ key: String, _ value: Value) -> Binding<Value> {
        Binding(get: { value }, set: { new in
            Task {
                saving = true
                defer { saving = false }
                do {
                    try await model.save([key: new])
                    feedback = nil
                } catch {
                    feedback = error.localizedDescription
                }
            }
        })
    }

}

struct PendingLearningPrompts: View {
    @EnvironmentObject private var model: WorkspaceModel
    @State private var selectedID: String?

    var body: some View {
        if let prompt = model.prompts.first(where: { $0.id == selectedID }) ?? model.prompts.first {
            VStack(alignment: .leading, spacing: 0) {
                if model.prompts.count > 1 {
                    Picker("待确认事项", selection: Binding(
                        get: { prompt.id },
                        set: { selectedID = $0 }
                    )) {
                        ForEach(model.prompts) { item in
                            Text(item.payload["name"] as? String ?? "学习设置").tag(item.id)
                        }
                    }
                    .padding(.horizontal, 23)
                    .padding(.top, 20)
                }
                LearningPromptView(prompt: prompt)
                    .id(prompt.id)
            }
        }
    }
}

private struct LearningPromptView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @State private var selectedTags: Set<String>
    @State private var submitting = false
    @State private var confirmStop = false
    let prompt: LearningPrompt

    init(prompt: LearningPrompt) {
        self.prompt = prompt
        _selectedTags = State(initialValue: Set(prompt.payload["saved"] as? [String] ?? []))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            PageTitle(title: title, detail: subtitle)
            if prompt.kind == "tag_select" { tags }
            HStack {
                Label {
                    Text(prompt.deadline, style: .timer).monospacedDigit()
                } icon: {
                    Image(systemName: "hourglass")
                }
                .font(.system(size: 12))
                .foregroundStyle(.secondary)
                .accessibilityLabel("剩余确认时间")
                Spacer()
                actions
            }
            .disabled(submitting)
            Button("停止学习…") { confirmStop = true }
                .buttonStyle(.borderless)
                .foregroundStyle(.secondary)
        }
        .padding(23)
        .frame(minWidth: 430, idealWidth: 480, maxWidth: 560)
        .alert("停止学习？", isPresented: $confirmStop) {
            Button("继续学习", role: .cancel) {}
            Button("停止", role: .destructive) { Task { await model.stop() } }
        } message: {
            Text("当前任务会在安全检查点停止，已完成的学习进度会保留。")
        }
    }

    private var title: String {
        switch prompt.kind {
        case "tag_confirm", "tag_select": "选择课程标签"
        case "resume": "从断点继续"
        case "exam_retry": "考试未通过"
        case "exam_passed": "考试已通过"
        case "exam_unanswered": "有题目未作答"
        default: "确认操作"
        }
    }

    private var subtitle: String {
        let name = prompt.payload["name"] as? String ?? "当前考试"
        switch prompt.kind {
        case "tag_confirm":
            let saved = prompt.payload["saved"] as? [String] ?? []
            return "上次选择：\(saved.joined(separator: "、"))"
        case "tag_select": return "选择要学习的标签。跳过会学习全部课程。"
        case "resume": return "上次学习到第 \(page) 页。"
        case "exam_unanswered":
            let unanswered = prompt.payload["unanswered"] as? Int ?? 0
            let total = prompt.payload["total"] as? Int ?? 0
            return "「\(name)」有 \(unanswered)/\(total) 题未作答。"
        default:
            let detail = prompt.payload["detail"] as? String ?? ""
            return detail.isEmpty ? name : "\(name) · \(detail)"
        }
    }

    private var page: Int { prompt.payload["page"] as? Int ?? 1 }

    private var tags: some View {
        let categories = prompt.payload["categories"] as? [String: [String]] ?? [:]
        return ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                ForEach(categories.keys.sorted(), id: \.self) { category in
                    Text(category).font(.system(size: 12, weight: .semibold))
                    ForEach(Array(Set(categories[category] ?? [])).sorted(), id: \.self) { tag in
                        Toggle(tag, isOn: Binding(
                            get: { selectedTags.contains(tag) },
                            set: { if $0 { selectedTags.insert(tag) } else { selectedTags.remove(tag) } }
                        ))
                        .toggleStyle(.checkbox)
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(height: 220)
    }

    @ViewBuilder private var actions: some View {
        switch prompt.kind {
        case "tag_confirm":
            choice("跳过", "skip")
            choice("重新选择", "choose")
            defaultChoice("使用上次选择", "use")
        case "tag_select":
            choice("跳过", [String]())
            defaultChoice("应用标签", selectedTags.sorted())
        case "resume":
            choice("从第 1 页开始", false)
            defaultChoice("继续第 \(page) 页", true)
        case "exam_unanswered":
            choice("放弃本场", false)
            defaultChoice("按未答提交", true)
        case "exam_passed":
            choice("再考一次", true)
            defaultChoice("跳过", false)
        case "exam_retry":
            choice("重考一次", true)
            defaultChoice("不重考", false)
        default:
            defaultChoice("关闭", false)
        }
    }

    private func choice(_ title: String, _ value: Any) -> some View {
        Button(title) { reply(value) }.buttonStyle(.glass)
    }

    private func defaultChoice(_ title: String, _ value: Any) -> some View {
        Button(title) { reply(value) }
            .buttonStyle(.glassProminent)
            .keyboardShortcut(.defaultAction)
    }

    private func reply(_ value: Any) {
        submitting = true
        Task {
            await model.reply(prompt, with: value)
            submitting = false
        }
    }
}
