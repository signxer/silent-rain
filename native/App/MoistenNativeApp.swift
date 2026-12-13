import AppKit
import SwiftUI

@main
enum MoistenEntry {
    @MainActor
    static func main() async {
        // Run the exact network stack in the signed app, without starting a learning session.
        if Array(CommandLine.arguments.dropFirst()) == ["--check-update"] {
            let current = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0.0.0"
            do {
                let release = try await NativeRelease.check(current: current)
                print("current=\(current) latest=\(release.latest) needs_update=\(release.needsUpdate)")
                print(release.preferredDownloadURL ?? "")
                print("size=\(release.size) sha256=\(release.digest)")
            } catch {
                FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
                exit(1)
            }
            return
        }
        MoistenNativeApp.main()
    }
}

@MainActor
struct MoistenNativeApp: App {
    @NSApplicationDelegateAdaptor(MoistenAppDelegate.self) private var appDelegate
    @StateObject private var model = WorkspaceModel()

    var body: some Scene {
        Window("润物", id: "workspace") {
            WorkspaceView()
                .environmentObject(model)
                .preferredColorScheme(model.configuration.colorScheme)
                .frame(minWidth: 820, minHeight: 600)
                .task {
                    appDelegate.engine = model.engine
                    await model.bootstrap()
                }
        }
        .defaultSize(width: 1160, height: 780)
        .windowToolbarStyle(.unified(showsTitle: true))
        .commands {
            CommandGroup(after: .appInfo) {
                Button("检查更新…") {
                    model.page = .appearance
                    Task { await model.checkForUpdate() }
                }
                .disabled(model.checkingUpdate || model.version == "—" || model.installationRequested)
            }
            CommandMenu("学习") {
                Button("开始学习") { Task { await model.start() } }
                    .keyboardShortcut(.return, modifiers: [.command])
                    .disabled(!model.canRun || model.active || model.installationRequested)
                Button("运行日志") {
                    model.showLogs = model.page != .dashboard || !model.showLogs
                    model.page = .dashboard
                }
                .keyboardShortcut("l", modifiers: [.command, .option])
                Button("同步学时") { Task { await model.refresh() } }
                    .keyboardShortcut("r")
                    .disabled(model.active || !model.connected || model.installationRequested)
            }
        }
    }
}

@MainActor
final class MoistenAppDelegate: NSObject, NSApplicationDelegate {
    weak var engine: EngineClient?
    private var shutdown: EngineShutdown?
    private var timer: Timer?

    func applicationDockMenu(_ sender: NSApplication) -> NSMenu? {
        let menu = NSMenu()
        let item = menu.addItem(withTitle: "强制退出润物", action: #selector(forceQuit), keyEquivalent: "")
        item.target = self
        item.toolTip = "立即退出，尚未保存的学习进度可能丢失"
        return menu
    }

    @objc private func forceQuit() {
        if let shutdown {
            shutdown.force()
            finishQuit()
        } else {
            engine?.forceShutdown()
            NSApp.terminate(nil)
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if shutdown != nil { return .terminateLater }
        guard let child = engine?.beginShutdown() else { return .terminateNow }
        shutdown = EngineShutdown(child)
        // AppKit waits in a nested run loop for our reply. Poll in that mode
        // too, even when the main dispatch queue cannot service another task.
        let timer = Timer(timeInterval: 0.1, target: self, selector: #selector(checkShutdown),
                          userInfo: nil, repeats: true)
        self.timer = timer
        RunLoop.main.add(timer, forMode: .common)
        RunLoop.main.add(timer, forMode: .modalPanel)
        return .terminateLater
    }

    @objc private func checkShutdown() {
        if shutdown?.finished() == true { finishQuit() }
    }

    private func finishQuit() {
        timer?.invalidate()
        timer = nil
        shutdown = nil
        NSApp.reply(toApplicationShouldTerminate: true)
    }
}

struct WorkspaceView: View {
    @EnvironmentObject private var model: WorkspaceModel
    @Environment(\.accessibilityReduceMotion) private var accessibilityReduceMotion
    @Environment(\.colorScheme) private var theme
    @State private var themeError: String?
    @State private var columns: NavigationSplitViewVisibility = .all
    @State private var entryOffset: CGFloat = 0
    @StateObject private var updater = UpdateInstaller()

    var reducedMotion: Bool { accessibilityReduceMotion || model.configuration.reducedMotion }

    private var sidebarSelection: Binding<WorkspacePage> {
        Binding(get: { model.page }, set: { destination in
            guard destination != model.page else { return }
            let pages = WorkspacePage.allCases
            let forward = (pages.firstIndex(of: destination) ?? 0) > (pages.firstIndex(of: model.page) ?? 0)
            let keyboard = NSApp.currentEvent?.type == .keyDown
            entryOffset = reducedMotion || keyboard ? 0 : (forward ? 12 : -12)
            withAnimation(keyboard ? nil : reducedMotion ? Tide.dissolve : Tide.pageSwitch) {
                model.page = destination
            }
        })
    }

    @ViewBuilder private var detailPage: some View {
        switch model.page {
        case .dashboard: DashboardView(reducedMotion: reducedMotion)
        case .learning: LearningSettingsView(config: model.configuration)
        case .account: AccountView(settings: model.account).id(model.account.username)
        case .browser: BrowserSettingsView(config: model.configuration)
        case .exams: ExamSettingsView(config: model.configuration)
        case .appearance: AppearanceView(updater: updater)
        }
    }

    var body: some View {
        NavigationSplitView(columnVisibility: $columns) {
            sidebar
                .navigationSplitViewColumnWidth(min: 180, ideal: 204, max: 246)
        } detail: {
            ZStack {
                detailPage
                    .id(model.page)
                    .transition(.asymmetric(
                        insertion: reducedMotion ? .opacity : .offset(y: entryOffset).combined(with: .opacity),
                        removal: .opacity))
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .clipped()
            .background(Tide.canvas)
            .safeAreaInset(edge: .leading, spacing: 0) {
                if columns == .detailOnly {
                    compactSidebar
                        .transition(reducedMotion ? .opacity : .move(edge: .leading).combined(with: .opacity))
                }
            }
            .navigationTitle(model.page.title)
            .toolbar {
                ToolbarItemGroup(placement: .primaryAction) {
                    Button {
                        Task { await model.refresh() }
                    } label: {
                        Label("同步学时", systemImage: "arrow.clockwise")
                    }
                    .help("同步学时")
                    .disabled(!model.connected || model.active || model.installationRequested)
                    Button {
                        let shouldOpen = model.page != .dashboard || !model.showLogs
                        model.page = .dashboard
                        withAnimation(reducedMotion ? Tide.dissolve : Tide.spring) {
                            model.showLogs = shouldOpen
                        }
                    } label: {
                        Label(model.showLogs ? "收起日志" : "运行日志",
                              systemImage: model.showLogs ? "rectangle.bottomthird.inset.filled" : "terminal")
                    }
                    .badge(model.unreadLogs)
                    .help("显示或收起运行日志")
                }
            }
        }
        .navigationSplitViewStyle(.balanced)
        .tint(Tide.accent)
        .alert("未能更改外观", isPresented: Binding(get: { themeError != nil }, set: { if !$0 { themeError = nil } })) {
            Button("好") { themeError = nil }
        } message: {
            Text(themeError ?? "")
        }
        .sheet(item: $model.pendingLogin) { intent in
            LoginChoiceView(intent: intent)
        }
        .sheet(isPresented: hasPrompts) {
            PendingLearningPrompts()
                .interactiveDismissDisabled()
        }
        .onChange(of: updater.failureID) {
            model.finishInstallation()
        }
        .preferredColorScheme(model.configuration.colorScheme)
    }

    private var hasPrompts: Binding<Bool> {
        Binding(get: { !model.prompts.isEmpty }, set: { _ in })
    }

    private var compactSidebar: some View {
        GlassEffectContainer(spacing: 4) {
            VStack(spacing: 12) {
                Button {
                    withAnimation(reducedMotion ? nil : .snappy) { columns = .all }
                } label: {
                    TideMark().scaleEffect(0.72).frame(width: 40, height: 40)
                        .contentShape(.circle)
                }
                .buttonStyle(.plain)
                .glassEffect(.regular.interactive(), in: .circle)
                .help("展开侧边栏")
                .accessibilityLabel("展开侧边栏")
                SidebarPages(selection: sidebarSelection, compact: true, hasUpdate: model.update?.needsUpdate == true,
                             reducedMotion: reducedMotion)
                Spacer()
                Button {
                    Task {
                        do { try await model.save(["theme_mode": theme == .dark ? "light" : "dark"]) }
                        catch { themeError = error.localizedDescription }
                    }
                } label: {
                    Image(systemName: theme == .dark ? "sun.max" : "moon").frame(width: 38, height: 38)
                        .contentShape(.circle)
                }
                .buttonStyle(.plain)
                .glassEffect(.regular.interactive(), in: .circle)
                .disabled(!model.connected)
                .help("切换明暗外观")
                .accessibilityLabel("切换明暗外观")
            }
        }
        .padding(.vertical, 12)
        .frame(width: 58)
        .background(Tide.canvas)
    }

    private var sidebar: some View {
        VStack(alignment: .leading, spacing: 15) {
            HStack(spacing: 10) {
                TideMark()
                VStack(alignment: .leading, spacing: 1) {
                    Text("润物").font(.system(size: 18, weight: .semibold))
                    Text("Moisten").font(.system(size: 11, weight: .medium)).tracking(0.25)
                        .foregroundStyle(.secondary)
                }
            }
            .padding(.leading, 16)
            .padding(.top, 10)

            SidebarPages(selection: sidebarSelection, compact: false, hasUpdate: model.update?.needsUpdate == true,
                         reducedMotion: reducedMotion)
                .padding(.horizontal, 10)
            Spacer(minLength: 0)

            HStack(spacing: 4) {
                Button { sidebarSelection.wrappedValue = .account } label: {
                    HStack(spacing: 8) {
                        ZStack {
                            Circle().fill(LinearGradient(colors: [Tide.cyan.opacity(0.3), Tide.blue.opacity(0.27)],
                                                         startPoint: .topLeading, endPoint: .bottomTrailing))
                            if let first = model.identity.first {
                                Text(String(first)).font(.system(size: 14, weight: .medium))
                            } else {
                                Image(systemName: "person.fill")
                            }
                        }
                        .frame(width: 32, height: 32)
                        VStack(alignment: .leading, spacing: 3) {
                            Text(model.identity.isEmpty ? "账号与登录" : model.identity)
                                .font(.system(size: 12, weight: .semibold)).lineLimit(1)
                            HStack(spacing: 4) {
                                Circle().fill(model.connected ? Tide.accent : Color.secondary).frame(width: 6, height: 6)
                                Text(model.connected ? "引擎已连接" : model.status.title)
                                    .font(.system(size: 10)).foregroundStyle(.secondary).lineLimit(1)
                            }
                        }
                        Spacer(minLength: 0)
                    }
                    .contentShape(.rect)
                }
                .buttonStyle(.plain)
                Button {
                    Task {
                        do { try await model.save(["theme_mode": theme == .dark ? "light" : "dark"]) }
                        catch { themeError = error.localizedDescription }
                    }
                } label: {
                    Image(systemName: theme == .dark ? "sun.max" : "moon")
                        .contentTransition(reducedMotion ? .identity : .symbolEffect(.replace))
                        .frame(width: 20, height: 25)
                }
                .buttonStyle(.plain)
                .frame(width: 34, height: 34)
                .glassEffect(.regular.interactive(), in: .circle)
                .help(theme == .dark ? "切换至浅色" : "切换至深色")
                .accessibilityLabel(theme == .dark ? "切换至浅色" : "切换至深色")
                .disabled(!model.connected)
            }
            .padding(.top, 14)
            .overlay(alignment: .top) { Divider() }
            .padding([.horizontal, .bottom], 13)
        }
    }
}

// Both layouts use the same action. The entire row, including the update
// indicator and the space after the title, belongs to a single button.
struct SidebarPages: View {
    @Binding var selection: WorkspacePage
    let compact: Bool
    let hasUpdate: Bool
    var reducedMotion = false
    @Namespace private var indicator

    var body: some View {
        VStack(alignment: compact ? .center : .leading, spacing: compact ? 6 : 3) {
            ForEach(WorkspacePage.allCases) { page in
                if compact {
                    if page == .account { Divider().frame(width: 26).padding(.vertical, 5) }
                } else if page == .dashboard || page == .account {
                    Text(page == .dashboard ? "学习" : "应用")
                        .font(.system(size: 12, weight: .semibold))
                        .foregroundStyle(.secondary)
                        .padding(.leading, 10)
                        .padding(.top, page == .account ? 12 : 0)
                        .padding(.bottom, 2)
                        .accessibilityAddTraits(.isHeader)
                }
                row(page)
            }
        }
    }

    private func row(_ page: WorkspacePage) -> some View {
        let selected = page == selection
        let updated = page == .appearance && hasUpdate
        return Button {
            selection = page
        } label: {
            HStack(spacing: 8) {
                Image(systemName: page.icon)
                    .font(.system(size: compact ? 16 : 15, weight: .medium))
                    .foregroundStyle(selected ? Tide.accent : Tide.muted)
                    .frame(width: 20)
                if !compact {
                    Text(page.title)
                        .font(.system(size: 13, weight: selected ? .semibold : .regular))
                        .lineLimit(1)
                    Spacer(minLength: 0)
                    if updated {
                        ViewThatFits(in: .horizontal) {
                            Text("新版本").font(.system(size: 10, weight: .medium)).fixedSize()
                            Circle().frame(width: 7, height: 7)
                        }
                        .foregroundStyle(Tide.accent)
                    }
                }
            }
            .padding(.horizontal, compact ? 0 : 10)
            .frame(width: compact ? 38 : nil, height: 36)
            .frame(maxWidth: compact ? nil : .infinity, alignment: .leading)
            .background {
                if selected {
                    let highlight = RoundedRectangle(cornerRadius: compact ? 19 : 11)
                        .fill(Tide.accent.opacity(compact ? 0.2 : 0.15))
                        .allowsHitTesting(false)
                    if reducedMotion {
                        highlight.transition(.opacity)
                    } else {
                        highlight.matchedGeometryEffect(id: "selection", in: indicator)
                    }
                }
            }
            .contentShape(.rect)
        }
        .buttonStyle(.plain)
        .glassEffect(compact ? .regular.tint(selected ? Tide.sea.opacity(0.3) : nil).interactive() : .identity,
                     in: .circle)
        .overlay(alignment: .topTrailing) {
            if compact && updated {
                Circle().fill(Tide.sea).frame(width: 7, height: 7)
                    .padding(2).allowsHitTesting(false)
            }
        }
        .help(updated ? "外观与更新 · 新版本" : page.title)
        .accessibilityLabel(page.title)
        .accessibilityValue(updated ? "有新版本" : "")
        .accessibilityIdentifier(page.rawValue)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

enum EngineLocator {
    struct Target {
        let executable: URL
        let arguments: [String]
    }

    static func resolve() -> Target? {
        let fm = FileManager.default
        #if DEBUG
        if let fixture = ProcessInfo.processInfo.environment["MOISTEN_TEST_ENGINE"],
           fm.isExecutableFile(atPath: fixture) {
            return Target(executable: URL(fileURLWithPath: fixture), arguments: [])
        }
        #endif
        let bundled = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/engine/MoistenEngine")
        if fm.isExecutableFile(atPath: bundled.path) {
            return Target(executable: bundled, arguments: [])
        }
        let workingDirectory = URL(fileURLWithPath: fm.currentDirectoryPath, isDirectory: true)
        for origin in [Bundle.main.bundleURL, workingDirectory] {
            var dir = origin
            for _ in 0..<12 {
                let built = dir.appendingPathComponent("native/Engine/dist/MoistenEngine/MoistenEngine")
                if fm.isExecutableFile(atPath: built.path) {
                    return Target(executable: built, arguments: [])
                }
                let script = dir.appendingPathComponent("native/Bridge/engine_bridge.py")
                if fm.fileExists(atPath: script.path) {
                    return Target(executable: URL(fileURLWithPath: "/usr/bin/env"),
                                  arguments: ["python3", script.path])
                }
                let parent = dir.deletingLastPathComponent()
                if parent.path == dir.path { break }
                dir = parent
            }
        }
        return nil
    }
}
