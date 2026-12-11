import SwiftUI
import AppKit

@main
struct MoistenNativeApp: App {
    @StateObject private var engine = EngineClient()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(engine)
                .frame(minWidth: 980, minHeight: 640)
                .background(WindowConfigurator())
        }
        .windowStyle(.hiddenTitleBar)
        .commands { CommandGroup(replacing: .newItem) { } }
    }
}

// MARK: - 导航

enum Nav: String, CaseIterable, Identifiable {
    case dashboard, mode, exam, account, runtime, appearance

    var id: String { rawValue }

    var title: String {
        switch self {
        case .dashboard: return "仪表盘"
        case .mode: return "学习方式"
        case .exam: return "考试答题"
        case .account: return "账号与登录"
        case .runtime: return "运行与浏览器"
        case .appearance: return "外观"
        }
    }

    /// 用 SF Symbols（辅助图标统一走 Apple 图标库）
    var symbol: String {
        switch self {
        case .dashboard: return "chart.bar.doc.horizontal"
        case .mode: return "square.stack.3d.up"
        case .exam: return "checkmark.square"
        case .account: return "person.crop.circle"
        case .runtime: return "gearshape"
        case .appearance: return "circle.lefthalf.filled"
        }
    }

    static let sections: [(String, [Nav])] = [
        ("学习", [.dashboard, .mode, .exam]),
        ("应用", [.account, .runtime, .appearance]),
    ]
}

// MARK: - 根视图

struct RootView: View {
    @EnvironmentObject private var engine: EngineClient
    @State private var selection: Nav = {
        if let raw = ProcessInfo.processInfo.environment["MOISTEN_START_PAGE"],
           let nav = Nav(rawValue: raw) {
            return nav
        }
        return .dashboard
    }()

    var body: some View {
        HStack(spacing: 0) {
            // 侧栏从窗口最顶端开始，红绿灯直接浮在侧栏上 —— 融为一体
            Sidebar(selection: $selection)
                .frame(width: 224)

            VStack(spacing: 0) {
                // 内容区顶部留出与红绿灯同高的空间，顶栏无分割线
                TopBar(current: selection)
                    .padding(.top, WindowMetrics.titlebarHeight)
                content
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                Footer()
            }
        }
        .background(WindowMaterial())
        .ignoresSafeArea(.container, edges: .top)
        .task { await bootstrap() }
    }

    @ViewBuilder
    private var content: some View {
        switch selection {
        case .dashboard: DashboardView()
        case .mode: ModeView()
        case .exam: ExamView()
        case .account: AccountView()
        case .runtime: RuntimeView()
        case .appearance: AppearanceView()
        }
    }

    private func bootstrap() async {
        guard engine.state == .stopped else { return }
        guard let target = EngineLocator.resolve() else {
            engine.reportMissingEngine()
            return
        }
        engine.start(executable: target.executable,
                     launcher: target.launcher,
                     arguments: target.args)
        try? await Task.sleep(for: .milliseconds(300))
        engine.handshake()
    }
}

/// 窗口底层材质：让上层玻璃有内容可透，形成真实层次
struct WindowMaterial: View {
    var body: some View {
        ZStack {
            Color(nsColor: .windowBackgroundColor)
            // 柔和的品牌色光晕，为玻璃提供底色（对应原型 .page-bg）
            GeometryReader { geo in
                RadialGradient(colors: [DS.Brand.primary.opacity(0.055), .clear],
                               center: UnitPoint(x: 0.12, y: 0.08),
                               startRadius: 0,
                               endRadius: geo.size.width * 0.6)
                RadialGradient(colors: [DS.Brand.teal.opacity(0.050), .clear],
                               center: UnitPoint(x: 0.88, y: 0.14),
                               startRadius: 0,
                               endRadius: geo.size.width * 0.55)
                RadialGradient(colors: [DS.Brand.primary.opacity(0.035), .clear],
                               center: UnitPoint(x: 0.62, y: 0.92),
                               startRadius: 0,
                               endRadius: geo.size.width * 0.5)
            }
        }
        .ignoresSafeArea()
    }
}

/// 内容区底衬
struct PageBackground: View {
    var body: some View {
        Color.clear
    }
}

// MARK: - 顶栏

/// 窗口度量
enum WindowMetrics {
    /// 红绿灯所在标题栏的高度
    static let titlebarHeight: CGFloat = 28
    /// 红绿灯左侧占用宽度（关闭/最小化/全屏三颗 + 边距）
    static let trafficLightInset: CGFloat = 78
}

struct TopBar: View {
    let current: Nav

    var body: some View {
        HStack(spacing: 12) {
            HStack(spacing: 6) {
                Text("润物").foregroundStyle(DS.C.text2)
                Image(systemName: "chevron.right")
                    .font(.system(size: 9, weight: .semibold))
                    .foregroundStyle(DS.C.text3)
                Text(current.title).fontWeight(.medium)
            }
            .font(.system(size: 13))

            Spacer()

            // 搜索框（玻璃）
            HStack(spacing: 7) {
                Image(systemName: "magnifyingglass")
                    .font(.system(size: 11))
                Text("搜索课程、设置…").font(.system(size: 12.5))
            }
            .foregroundStyle(DS.C.text3)
            .padding(.horizontal, 11)
            .frame(width: 190, height: 32, alignment: .leading)
            .modifier(TopSearchBackground())

            GlassButton(title: "", icon: "bell") { }
                .frame(width: 32)
        }
        .padding(.horizontal, DS.padX)
        .padding(.top, 14)
        .padding(.bottom, 10)
    }
}

private struct TopSearchBackground: ViewModifier {
    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: 8, style: .continuous)
        if #available(macOS 26.0, *) {
            content.glassEffect(.regular, in: shape)
        } else {
            content.background(.regularMaterial, in: shape)
        }
    }
}

struct Footer: View {
    @EnvironmentObject private var engine: EngineClient

    var body: some View {
        HStack {
            Text("润物 Moisten v\(engine.version) · 学而不止 · 润物无声")
            Spacer()
            Text("今天也在进步 ♡")
        }
        .font(DS.micro())
        .foregroundStyle(DS.C.text3)
        .padding(.horizontal, DS.padX)
        .padding(.vertical, 8)
        .overlay(alignment: .top) {
            Rectangle().fill(DS.C.line).frame(height: 1)
        }
    }
}

// MARK: - 侧栏

struct Sidebar: View {
    @Binding var selection: Nav
    /// 液态玻璃形变动画需要共享命名空间：
    /// GlassEffectContainer 内的玻璃元素在切换时会把形状从一个位置
    /// **平滑形变**到另一个位置（而不是硬切）。
    @Namespace private var glassNS

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            // 顶部留出红绿灯高度，让红绿灯"坐"在侧栏里
            Spacer().frame(height: WindowMetrics.titlebarHeight)

            brand
                .padding(.horizontal, 16)
                .padding(.top, 2)
                .padding(.bottom, 12)

            searchBox
                .padding(.horizontal, 12)
                .padding(.bottom, 14)

            ScrollView {
                GlassEffectContainer(spacing: 6) {
                    VStack(alignment: .leading, spacing: 2) {
                        ForEach(Array(Nav.sections.enumerated()), id: \.offset) { _, sec in
                            Text(sec.0.uppercased())
                                .font(.system(size: 10.5, weight: .semibold))
                                .foregroundStyle(DS.C.text3)
                                .tracking(0.6)
                                .padding(.horizontal, 10)
                                .padding(.top, 8)
                                .padding(.bottom, 4)

                            ForEach(sec.1) { item in
                                navRow(item)
                            }
                        }
                    }
                    .padding(.horizontal, 8)
                }
            }
            .scrollContentBackground(.hidden)
            .animation(.spring(response: 0.34, dampingFraction: 0.78), value: selection)
        }
        .background(SidebarGlass())
    }

    private var brand: some View {
        HStack(spacing: 9) {
            BrandMark(size: 30)
            VStack(alignment: .leading, spacing: -1) {
                Text("润物").font(.system(size: 14, weight: .semibold))
                Text("Moisten").font(.system(size: 10)).foregroundStyle(DS.C.text3)
            }
            Spacer()
            SIcon(name: "sidebar.left", size: 13, color: DS.C.text3)
        }
    }

    private var searchBox: some View {
        HStack(spacing: 7) {
            Image(systemName: "magnifyingglass").font(.system(size: 11))
            Text("搜索").font(.system(size: 12.5))
            Spacer()
            HStack(spacing: 2) {
                kbd("⌘"); kbd("K")
            }
        }
        .foregroundStyle(DS.C.text3)
        .padding(.horizontal, 9)
        .frame(height: 30)
        .modifier(SidebarSearchBackground())
    }

    private func kbd(_ s: String) -> some View {
        Text(s)
            .font(.system(size: 9.5, weight: .medium))
            .frame(minWidth: 15, minHeight: 15)
            .background(Color.primary.opacity(0.05),
                        in: RoundedRectangle(cornerRadius: 3.5, style: .continuous))
    }

    @ViewBuilder
    private func navRow(_ item: Nav) -> some View {
        let isOn = selection == item
        let shape = RoundedRectangle(cornerRadius: 8, style: .continuous)

        if #available(macOS 26.0, *) {
            // 选中项做成一块"液态玻璃"：
            // 切换时它会从旧位置形变滑到新位置（glassEffectID 的作用），
            // interactive() 让它跟随指针产生高光。
            Button {
                selection = item
            } label: {
                navLabel(item, isOn: isOn)
                    // 选中态：轻浓度品牌色玻璃（tint 只用 0.10，避免变成实心蓝块）
                    .glassEffect(
                        isOn ? Glass.regular.tint(DS.Brand.primary.opacity(0.10))
                                  .interactive()
                             : Glass.identity,
                        in: shape
                    )
                    .glassEffectID(item.rawValue, in: glassNS)
            }
            .buttonStyle(.plain)
            .contentShape(Rectangle())
        } else {
            Button {
                selection = item
            } label: {
                navLabel(item, isOn: isOn)
                    .background(isOn ? AnyShapeStyle(.thickMaterial)
                                     : AnyShapeStyle(Color.clear), in: shape)
            }
            .buttonStyle(.plain)
            .contentShape(Rectangle())
        }
    }

    private func navLabel(_ item: Nav, isOn: Bool) -> some View {
        HStack(spacing: 9) {
            Image(systemName: item.symbol)
                .font(.system(size: 12.5))
                .frame(width: 17)
                .foregroundStyle(isOn ? DS.Brand.primary : DS.C.text2)
            Text(item.title)
                .font(.system(size: 13.5, weight: isOn ? .semibold : .regular))
                .foregroundStyle(isOn ? DS.Brand.primaryDeep : DS.C.text)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 10)
        .frame(height: 34)
    }
}

/// 导航行选中态：玻璃胶囊（选中时浮起）
private struct NavRowBackground: ViewModifier {
    let selected: Bool

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: 8, style: .continuous)
        if selected {
            if #available(macOS 26.0, *) {
                content.glassEffect(.regular.interactive(), in: shape)
            } else {
                content.background(.thickMaterial, in: shape)
            }
        } else {
            content
        }
    }
}

private struct SidebarSearchBackground: ViewModifier {
    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: 7, style: .continuous)
        if #available(macOS 26.0, *) {
            content.glassEffect(.regular, in: shape)
        } else {
            content.background(.regularMaterial, in: shape)
        }
    }
}

/// 侧栏材质。
///
/// 之前用 `.sidebar` 材质，叠在窗口底色上会偏灰（实测 #E6E7E3，还带一点绿），
/// 观感发闷。改用更亮的组合：
/// - `.underWindowBackground` 提供柔和的底层
/// - 再叠一层半透明白，把整体提亮到接近系统浅色侧栏（约 #F5F6F8）
struct SidebarGlass: View {
    var body: some View {
        ZStack {
            // 用 .active 而不是 .followsWindowActiveState：
            // 后者在窗口失焦时会整片变灰，截图和切换应用时观感很差。
            VisualEffect(material: .underWindowBackground,
                         blending: .behindWindow, state: .active)
            // 提亮层：让侧栏显得明快，而主区仍是纯白，保留层次
            Color.white.opacity(0.55)
            // 极淡的品牌色，避免纯灰（与主区光晕呼应）
            LinearGradient(
                colors: [DS.Brand.primary.opacity(0.030),
                         DS.Brand.teal.opacity(0.022)],
                startPoint: .top, endPoint: .bottom)
        }
        .ignoresSafeArea()
    }
}

/// NSVisualEffectView 的 SwiftUI 包装
struct VisualEffect: NSViewRepresentable {
    var material: NSVisualEffectView.Material
    var blending: NSVisualEffectView.BlendingMode
    var state: NSVisualEffectView.State

    func makeNSView(context: Context) -> NSVisualEffectView {
        let v = NSVisualEffectView()
        v.material = material
        v.blendingMode = blending
        v.state = state
        return v
    }
    func updateNSView(_ nsView: NSVisualEffectView, context: Context) {
        nsView.material = material
        nsView.blendingMode = blending
        nsView.state = state
    }
}

/// 窗口尺寸
struct WindowConfigurator: NSViewRepresentable {
    func makeNSView(context: Context) -> NSView {
        let v = NSView()
        DispatchQueue.main.async {
            guard let w = v.window else { return }
            w.minSize = NSSize(width: 980, height: 640)
            // 内容延伸到标题栏下，红绿灯浮在侧栏之上
            w.styleMask.insert(.fullSizeContentView)
            w.titlebarAppearsTransparent = true
            w.titleVisibility = .hidden
            w.titlebarSeparatorStyle = .none      // 去掉标题栏下面的那条线
            w.isMovableByWindowBackground = true
            if let screen = w.screen {
                let visible = screen.visibleFrame
                let size = NSSize(width: min(1240, visible.width - 100),
                                  height: min(840, visible.height - 100))
                var f = w.frame
                f.size = size
                f.origin = NSPoint(x: visible.midX - size.width / 2,
                                   y: visible.midY - size.height / 2)
                w.setFrame(f, display: true)
            }
        }
        return v
    }
    func updateNSView(_ nsView: NSView, context: Context) {}
}

/// 引擎定位
enum EngineLocator {
    struct Target {
        let launcher: String
        let executable: URL
        let args: [String]
    }

    static func resolve() -> Target? {
        let fm = FileManager.default
        let bundled = Bundle.main.bundleURL
            .appendingPathComponent("Contents/Resources/engine/MoistenEngine")
        if fm.isExecutableFile(atPath: bundled.path) {
            return Target(launcher: "/usr/bin/env", executable: bundled, args: [])
        }
        var dir = Bundle.main.bundleURL
        for _ in 0..<8 {
            let built = dir.appendingPathComponent("native/Engine/dist/MoistenEngine")
            if fm.isExecutableFile(atPath: built.path) {
                return Target(launcher: "/usr/bin/env", executable: built, args: [])
            }
            let script = dir.appendingPathComponent("native/Bridge/engine_bridge.py")
            if fm.fileExists(atPath: script.path) {
                return Target(launcher: "/usr/bin/env",
                              executable: URL(fileURLWithPath: "/usr/bin/python3"),
                              args: [script.path])
            }
            dir = dir.deletingLastPathComponent()
        }
        return nil
    }
}