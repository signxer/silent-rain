import SwiftUI

/// 设计系统 —— 对应 native/Design/prototype.html。
///
/// 两个硬性要求（来自用户）：
/// 1. **美术资源用 Python 版的**：品牌色从 icon.png 采样得到，
///    Logo 是 Python 版同款水滴造型。
/// 2. **尽可能用液态玻璃**：所有容器/控件走系统 `.glassEffect()`，
///    不自己模拟毛玻璃。
enum DS {

    // MARK: - 品牌色（从 Python 版 icon.png 程序化采样）

    enum Brand {
        /// 书本左页蓝（icon.png 采样）
        static let blueStart = Color(red: 70/255, green: 165/255, blue: 247/255)
        /// 书本右页青（icon.png 采样）
        static let teal = Color(red: 46/255, green: 207/255, blue: 203/255)
        /// 主色（Python ui_theme LIGHT.accent）
        static let primary = Color(red: 43/255, green: 131/255, blue: 246/255)
        static let primaryDeep = Color(red: 13/255, green: 92/255, blue: 196/255)

        static var gradient: LinearGradient {
            LinearGradient(colors: [blueStart, primary],
                           startPoint: .topLeading, endPoint: .bottomTrailing)
        }
    }

    // MARK: - 语义色

    enum C {
        static let orange = Color(nsColor: .systemOrange)
        static let yellow = Color(nsColor: .systemYellow)
        static let green = Color(nsColor: .systemGreen)
        static let red = Color(nsColor: .systemRed)
        static let blue = Color(nsColor: .systemBlue)
        static let purple = Color(nsColor: .systemPurple)

        static let text = Color.primary
        static let text2 = Color.secondary
        static let text3 = Color(nsColor: .tertiaryLabelColor)
        static let line = Color.primary.opacity(0.08)
        static let lineSoft = Color.primary.opacity(0.05)
        static let fill = Color.primary.opacity(0.055)
    }

    // MARK: - 度量

    static let rCard: CGFloat = 14
    static let rCtrl: CGFloat = 8
    static let gap: CGFloat = 12
    static let padX: CGFloat = 26

    // MARK: - 字体

    static func h1() -> Font { .system(size: 24, weight: .bold) }
    static func panelTitle() -> Font { .system(size: 13.5, weight: .semibold) }
    static func metric() -> Font {
        .system(size: 30, weight: .semibold).monospacedDigit()
    }
    static func metricMid() -> Font {
        .system(size: 22, weight: .semibold).monospacedDigit()
    }
    static func body() -> Font { .system(size: 12.5) }
    static func caption() -> Font { .system(size: 11) }
    static func micro() -> Font { .system(size: 10.5) }
}

// MARK: - 液态玻璃容器

/// 玻璃卡片。macOS 26 走系统 `.glassEffect()`，
/// 低版本回退到 `.regularMaterial`（保证仍能编译运行）。
struct GlassCard<Content: View>: View {
    var cornerRadius: CGFloat = DS.rCard
    var padding: CGFloat = 16
    var tint: Color? = nil
    var interactive: Bool = false
    @ViewBuilder var content: Content

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        content
            .padding(padding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .modifier(GlassBackground(shape: shape, tint: tint, interactive: interactive))
    }
}

/// 玻璃背景修饰器：优先用系统液态玻璃。
private struct GlassBackground<S: Shape>: ViewModifier {
    let shape: S
    let tint: Color?
    let interactive: Bool

    func body(content: Content) -> some View {
        if #available(macOS 26.0, *) {
            // 系统 Liquid Glass：
            // - .regular 是标准玻璃；.tint() 给玻璃染色；.interactive() 让
            //   玻璃跟随指针产生高光位移（更"活"）
            if let tint {
                let glass = interactive
                    ? Glass.regular.tint(tint).interactive()
                    : Glass.regular.tint(tint)
                content.glassEffect(glass, in: shape)
            } else {
                let glass = interactive
                    ? Glass.regular.interactive()
                    : Glass.regular
                content.glassEffect(glass, in: shape)
            }
        } else {
            content.background(.regularMaterial, in: shape)
        }
    }
}

/// 指标卡组：一个玻璃容器，内部用竖线分割 —— 对应原型 `.statgroup`。
struct StatGroup<Content: View>: View {
    @ViewBuilder var content: Content

    var body: some View {
        HStack(spacing: 0) {
            content
        }
        .frame(maxWidth: .infinity)
        .modifier(GlassBackground(
            shape: RoundedRectangle(cornerRadius: DS.rCard, style: .continuous),
            tint: nil, interactive: false))
    }
}

/// 指标列（指标卡组内的一列）
struct StatColumn: View {
    let label: String
    let tint: Color
    let value: String
    var unit: String? = nil
    var foot: String = ""
    var spark: [Double]? = nil
    var barLeft: String = ""
    var showViewAll: Bool = true
    /// 文字型值（如"已开启""Chrome"）用较小的字号，避免挤压布局
    private var isNumeric: Bool {
        value.rangeOfCharacter(from: CharacterSet(charactersIn: "0123456789—")) != nil
        && !value.contains("开") && !value.contains("关闭")
    }
    private var valueFont: Font {
        if value == "—" { return .system(size: 40, weight: .medium).monospacedDigit() }
        if isNumeric {
            // 纯数字（可能含 . - % 等）
            let onlyDigits = value.allSatisfy {
                $0.isNumber || ".,-–—%".contains($0)
            }
            if onlyDigits {
                return .system(size: 40, weight: .medium).monospacedDigit()
            }
        }
        // 文字型：22px
        return .system(size: 22, weight: .semibold)
    }

    var body: some View {
        VStack(spacing: 0) {
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: 7) {
                    Circle().fill(tint).frame(width: 8, height: 8)
                    Text(label).font(.system(size: 13))
                }

                // 数字 + 迷你图同一行（对应原型：图在数字右侧、底部对齐）
                HStack(alignment: .bottom, spacing: 8) {
                    // 统一的数字行高度，保证文字型与数字型卡片视觉一致
                    HStack(alignment: .firstTextBaseline, spacing: 3) {
                        Text(value)
                            .font(valueFont)
                            .tracking(isNumeric ? -1.4 : -0.3)
                            .foregroundStyle(value == "—" ? DS.C.text3 : DS.C.text)
                            .lineLimit(1)
                            .minimumScaleFactor(0.55)
                            .layoutPriority(2)          // 数字优先保留宽度
                        if let unit {
                            Text(unit).font(.system(size: 15))
                                .foregroundStyle(DS.C.text3)
                                .fixedSize()
                                .layoutPriority(1)
                        }
                    }
                    .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                    if let spark, spark.count > 1 {
                        SparklineFill(values: spark, tint: tint)
                            .frame(width: 64, height: 30)
                            .padding(.bottom, 4)
                    }
                }
                .frame(height: 46, alignment: .bottom)
                .padding(.top, 14)

                Text(foot)
                    .font(.system(size: 12.5))
                    .foregroundStyle(DS.C.text3)
                    .padding(.top, 11)
                    .lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)

                Spacer(minLength: 0)
            }
            .padding(.horizontal, 17)
            .padding(.vertical, 15)
            .frame(maxWidth: .infinity, alignment: .leading)

            // 底栏：浅色薄层 + View All
            HStack(spacing: 8) {
                Text(barLeft)
                    .font(.system(size: 12))
                    .foregroundStyle(DS.C.text3)
                    .lineLimit(1)
                Spacer(minLength: 4)
                if showViewAll {
                    HStack(spacing: 4) {
                        Text("查看")
                        Image(systemName: "arrow.right")
                            .font(.system(size: 10, weight: .semibold))
                    }
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(DS.Brand.primary)
                }
            }
            .padding(.horizontal, 17)
            .padding(.vertical, 7)
            .background(Color.primary.opacity(0.028))
        }
    }
}

/// 指标列之间的竖分隔线
struct StatDivider: View {
    var body: some View {
        Rectangle()
            .fill(Color.primary.opacity(0.075))
            .frame(width: 1)
    }
}

// MARK: - 迷你折线（带填充渐变）

struct SparklineFill: View {
    let values: [Double]
    var tint: Color

    var body: some View {
        GeometryReader { geo in
            let maxV = max(values.max() ?? 1, 0.0001)
            let step = values.count > 1
                ? geo.size.width / CGFloat(values.count - 1) : 0
            let pts: [CGPoint] = values.enumerated().map { i, v in
                CGPoint(x: CGFloat(i) * step,
                        y: geo.size.height - CGFloat(v / maxV) * (geo.size.height - 3))
            }
            ZStack {
                // 线下渐变填充
                Path { p in
                    guard let first = pts.first else { return }
                    p.move(to: CGPoint(x: first.x, y: geo.size.height))
                    p.addLine(to: first)
                    for pt in pts.dropFirst() { p.addLine(to: pt) }
                    p.addLine(to: CGPoint(x: pts.last!.x, y: geo.size.height))
                    p.closeSubpath()
                }
                .fill(LinearGradient(colors: [tint.opacity(0.22), tint.opacity(0)],
                                     startPoint: .top, endPoint: .bottom))
                // 折线
                Path { p in
                    guard let first = pts.first else { return }
                    p.move(to: first)
                    for pt in pts.dropFirst() { p.addLine(to: pt) }
                }
                .stroke(tint, style: StrokeStyle(lineWidth: 1.6,
                                                 lineCap: .round, lineJoin: .round))
            }
        }
    }
}

// MARK: - 图标（SF Symbols）

/// 统一图标的包装：字号、字重、颜色一致。
struct SIcon: View {
    let name: String
    var size: CGFloat = 13
    var weight: Font.Weight = .regular
    var color: Color = DS.C.text2

    var body: some View {
        Image(systemName: name)
            .font(.system(size: size, weight: weight))
            .foregroundStyle(color)
            .frame(width: size + 3)
    }
}

// MARK: - 面板标题

struct PanelHead<Trailing: View>: View {
    let title: String
    var subtitle: String? = nil
    @ViewBuilder var trailing: Trailing

    init(_ title: String, subtitle: String? = nil,
         @ViewBuilder trailing: () -> Trailing = { EmptyView() }) {
        self.title = title
        self.subtitle = subtitle
        self.trailing = trailing()
    }

    var body: some View {
        HStack(alignment: .top) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.system(size: 15, weight: .semibold)).tracking(-0.15)
                if let subtitle {
                    Text(subtitle).font(.system(size: 12.5)).foregroundStyle(DS.C.text3)
                }
            }
            Spacer()
            trailing
        }
    }
}

// MARK: - 进度条

struct DTrack: View {
    var value: Double
    var tint: Color = DS.Brand.primary
    var height: CGFloat = 5

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .leading) {
                Capsule().fill(Color.primary.opacity(0.09))
                Capsule()
                    .fill(tint)
                    .frame(width: max(0, min(1, value)) * geo.size.width)
            }
        }
        .frame(height: height)
    }
}

// MARK: - 环形

struct DRing: View {
    var value: Double
    var size: CGFloat = 88
    var tint: Color = DS.C.orange
    var tint2: Color = DS.C.yellow

    var body: some View {
        ZStack {
            Circle().stroke(Color.primary.opacity(0.07), lineWidth: 8)
            Circle()
                .trim(from: 0, to: max(0.001, min(1, value)))
                .stroke(
                    AngularGradient(colors: [tint, tint2, tint],
                                    center: .center,
                                    startAngle: .degrees(-90),
                                    endAngle: .degrees(270)),
                    style: StrokeStyle(lineWidth: 8, lineCap: .round))
                .rotationEffect(.degrees(-90))
            HStack(spacing: 0) {
                Text("\(Int((value * 100).rounded()))")
                    .font(.system(size: 19, weight: .semibold).monospacedDigit())
                    .tracking(-0.5)
                Text("%").font(.system(size: 10)).foregroundStyle(DS.C.text3)
            }
        }
        .frame(width: size, height: size)
    }
}

// MARK: - 设置块

struct SettingBlock<Control: View>: View {
    let icon: String
    let tint: Color
    let title: String
    let desc: String
    var highlighted: Bool = false
    var extra: AnyView? = nil
    @ViewBuilder var control: Control

    var body: some View {
        GlassCard(padding: 16, tint: highlighted ? tint.opacity(0.10) : nil) {
            VStack(alignment: .leading, spacing: 10) {
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .fill(tint.opacity(0.13))
                    .frame(width: 32, height: 32)
                    .overlay(
                        Image(systemName: icon)
                            .font(.system(size: 15, weight: .medium))
                            .foregroundStyle(tint)
                    )
                VStack(alignment: .leading, spacing: 4) {
                    Text(title).font(.system(size: 14, weight: .semibold))
                        .tracking(-0.15)
                    Text(desc)
                        .font(.system(size: 12.5))
                        .foregroundStyle(DS.C.text2)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 2)
                control
            }
        }
    }
}

// MARK: - 玻璃控件

/// 玻璃按钮
struct GlassButton: View {
    enum Kind { case primary, plain }
    let title: String
    var kind: Kind = .plain
    var icon: String? = nil
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 5) {
                if let icon {
                    Image(systemName: icon).font(.system(size: 11, weight: .medium))
                }
                Text(title)
                    .font(.system(size: 12.5, weight: kind == .primary ? .medium : .regular))
            }
            .padding(.horizontal, 13)
            .frame(height: 30)
        }
        .buttonStyle(.plain)
        .modifier(GlassButtonBackground(primary: kind == .primary))
    }
}

private struct GlassButtonBackground: ViewModifier {
    let primary: Bool

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: DS.rCtrl, style: .continuous)
        if primary {
            content
                .background(DS.Brand.primary, in: shape)
                .foregroundStyle(.white)
                .shadow(color: DS.Brand.primary.opacity(0.32), radius: 4, y: 1)
        } else {
            if #available(macOS 26.0, *) {
                content
                    .glassEffect(.regular.interactive(), in: shape)
                    .foregroundStyle(DS.C.text)
            } else {
                content
                    .background(.regularMaterial, in: shape)
                    .foregroundStyle(DS.C.text)
            }
        }
    }
}

/// 玻璃输入框
struct GlassField: View {
    let placeholder: String
    @Binding var text: String
    var secure: Bool = false

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 7, style: .continuous)
        Group {
            if secure {
                SecureField(placeholder, text: $text)
            } else {
                TextField(placeholder, text: $text)
            }
        }
        .textFieldStyle(.plain)
        .font(.system(size: 12.5))
        .padding(.horizontal, 10)
        .frame(height: 30)
        .modifier(GlassFieldBackground(shape: shape))
    }
}

private struct GlassFieldBackground<S: Shape>: ViewModifier {
    let shape: S

    func body(content: Content) -> some View {
        if #available(macOS 26.0, *) {
            content.glassEffect(.regular, in: shape)
        } else {
            content.background(.regularMaterial, in: shape)
        }
    }
}

/// 标签
struct DChip: View {
    enum Kind { case ok, live, wait }
    let text: String
    var kind: Kind = .wait

    var body: some View {
        Text(text)
            .font(.system(size: 11.5, weight: .medium))
            .padding(.horizontal, 9)
            .padding(.vertical, 3)
            .background(bg, in: RoundedRectangle(cornerRadius: 6, style: .continuous))
            .foregroundStyle(fg)
    }

    private var fg: Color {
        switch kind {
        case .ok: return Color(nsColor: .systemGreen).opacity(0.9)
        case .live: return DS.Brand.primaryDeep
        case .wait: return DS.C.text2
        }
    }
    private var bg: Color {
        switch kind {
        case .ok: return DS.C.green.opacity(0.13)
        case .live: return DS.Brand.primary.opacity(0.12)
        case .wait: return Color.primary.opacity(0.06)
        }
    }
}

/// 页面标题
struct PageHeader<Trailing: View>: View {
    let title: String
    let subtitle: String
    @ViewBuilder var trailing: Trailing

    init(_ title: String, subtitle: String,
         @ViewBuilder trailing: () -> Trailing = { EmptyView() }) {
        self.title = title
        self.subtitle = subtitle
        self.trailing = trailing()
    }

    var body: some View {
        HStack(alignment: .bottom) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(DS.h1()).tracking(-0.55)
                Text(subtitle).font(.system(size: 13.5)).foregroundStyle(DS.C.text2)
            }
            Spacer()
            trailing
        }
    }
}

// MARK: - 品牌 Logo（Python 版水滴造型）

/// 复刻 Python 版 icon.png 的水滴书本造型。
/// 用 Path 绘制，保证任意尺寸清晰。
struct BrandMark: View {
    var size: CGFloat = 30

    var body: some View {
        RoundedRectangle(cornerRadius: size * 0.28, style: .continuous)
            .fill(DS.Brand.gradient)
            .frame(width: size, height: size)
            .overlay(
                WaterDropShape()
                    .stroke(Color.white, style: StrokeStyle(lineWidth: size * 0.075,
                                                            lineCap: .round,
                                                            lineJoin: .round))
                    .frame(width: size * 0.52, height: size * 0.62)
            )
            .shadow(color: DS.Brand.primary.opacity(0.32), radius: 3, y: 1)
    }
}

/// 水滴轮廓（与 Python 版 Logo 一致）
struct WaterDropShape: Shape {
    func path(in rect: CGRect) -> Path {
        var p = Path()
        let w = rect.width, h = rect.height
        let cx = rect.midX
        // 上尖下圆的水滴
        p.move(to: CGPoint(x: cx, y: rect.minY))
        p.addCurve(to: CGPoint(x: rect.maxX, y: rect.minY + h * 0.62),
                   control1: CGPoint(x: cx + w * 0.30, y: rect.minY + h * 0.22),
                   control2: CGPoint(x: rect.maxX, y: rect.minY + h * 0.40))
        p.addCurve(to: CGPoint(x: cx, y: rect.maxY),
                   control1: CGPoint(x: rect.maxX, y: rect.minY + h * 0.86),
                   control2: CGPoint(x: cx + w * 0.28, y: rect.maxY))
        p.addCurve(to: CGPoint(x: rect.minX, y: rect.minY + h * 0.62),
                   control1: CGPoint(x: cx - w * 0.28, y: rect.maxY),
                   control2: CGPoint(x: rect.minX, y: rect.minY + h * 0.86))
        p.addCurve(to: CGPoint(x: cx, y: rect.minY),
                   control1: CGPoint(x: rect.minX, y: rect.minY + h * 0.40),
                   control2: CGPoint(x: cx - w * 0.30, y: rect.minY + h * 0.22))
        p.closeSubpath()
        return p
    }
}