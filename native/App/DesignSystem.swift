import SwiftUI

enum Tide {
    static let cyan = Color(red: 0.24, green: 0.89, blue: 0.84)
    static let blue = Color(red: 0.23, green: 0.53, blue: 0.96)
    private static func adaptive(_ light: Int, _ dark: Int) -> Color {
        Color(nsColor: NSColor(name: nil) { appearance in
            let rgb = appearance.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua ? dark : light
            return NSColor(srgbRed: CGFloat(rgb >> 16) / 255,
                           green: CGFloat((rgb >> 8) & 255) / 255,
                           blue: CGFloat(rgb & 255) / 255, alpha: 1)
        })
    }

    static let accent = adaptive(0x006F78, 0x70E2D9)
    static let canvas = adaptive(0xF5F8FB, 0x0B1927)
    static let surface = adaptive(0xFFFFFF, 0x142939)
    static let ink = adaptive(0x122E43, 0xECF6FA)
    static let fog = adaptive(0xEFF7FF, 0x081529)
    static let muted = adaptive(0x526B7B, 0xA3BACC)
    static let sea = adaptive(0x0AABA8, 0x42D2C6)
    static let edge = Color.primary.opacity(0.09)
    static let radius: CGFloat = 22
    static let contentPadding: CGFloat = 28
    static let spring = Animation.spring(duration: 0.32, bounce: 0.08)
    static let dissolve = Animation.easeInOut(duration: 0.16)
}

struct Surface: ViewModifier {
    var cornerRadius = Tide.radius

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        content
            .background(Tide.surface, in: shape)
            .overlay { shape.strokeBorder(Tide.edge, lineWidth: 1).allowsHitTesting(false) }
    }
}

extension View {
    func surface(cornerRadius: CGFloat = Tide.radius) -> some View {
        modifier(Surface(cornerRadius: cornerRadius))
    }
}

struct PageTitle: View {
    let title: String
    let detail: String

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title)
                .font(.system(size: 31, weight: .semibold))
                .tracking(-0.7)
                .accessibilityAddTraits(.isHeader)
            Text(detail)
                .font(.system(size: 13))
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct PanelTitle: View {
    let title: String
    let icon: String

    var body: some View {
        Label(title, systemImage: icon)
            .font(.system(size: 15, weight: .semibold))
            .accessibilityAddTraits(.isHeader)
    }
}

struct SectionSurface<Content: View>: View {
    let title: String
    let icon: String
    @ViewBuilder let content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            PanelTitle(title: title, icon: icon)
            content
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .surface()
    }
}

struct SettingLine<Control: View>: View {
    let title: String
    var detail = ""
    @ViewBuilder let control: Control

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .center, spacing: 24) {
                copy.layoutPriority(1)
                Spacer(minLength: 0)
                control.fixedSize(horizontal: true, vertical: false)
            }
            VStack(alignment: .leading, spacing: 9) {
                copy
                control
            }
        }
    }

    private var copy: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.system(size: 13, weight: .semibold))
            if !detail.isEmpty {
                Text(detail).font(.system(size: 12)).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

struct EmptyPanel: View {
    let icon: String
    let title: String
    let detail: String

    var body: some View {
        VStack(spacing: 7) {
            Image(systemName: icon)
                .font(.system(size: 22, weight: .light))
                .foregroundStyle(Tide.accent)
                .accessibilityHidden(true)
            Text(title).font(.system(size: 13, weight: .semibold))
            Text(detail).font(.system(size: 12)).foregroundStyle(.secondary)
        }
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity)
        .padding(.vertical, 20)
    }
}

func hoursText(_ value: Double) -> String {
    value.formatted(.number.precision(.fractionLength(0...2)))
}

struct SignalDot: View {
    let tint: Color

    var body: some View {
        Circle().fill(tint)
            .frame(width: 7, height: 7)
            .padding(4)
            .background(tint.opacity(0.13), in: .circle)
            .accessibilityHidden(true)
    }
}

struct TideMark: View {
    private static let image: NSImage = {
        let source = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("icon.png")
        let icon = Bundle.main.url(forResource: "icon", withExtension: "png") ?? source
        return NSImage(contentsOf: icon) ?? NSApp.applicationIconImage
    }()

    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let artwork = Image(nsImage: Self.image).resizable().interpolation(.high)
        ZStack {
            if scheme == .dark {
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .fill(LinearGradient(colors: [Color(red: 0.12, green: 0.25, blue: 0.39),
                                                  Color(red: 0.025, green: 0.06, blue: 0.14)],
                                         startPoint: .topLeading, endPoint: .bottomTrailing))
                    .overlay { RoundedRectangle(cornerRadius: 10).strokeBorder(.white.opacity(0.16), lineWidth: 0.7) }
                    .frame(width: 39, height: 39)
                artwork.mask(BookSilhouette())
                    .shadow(color: Tide.cyan.opacity(0.35), radius: 4)
            } else {
                artwork
            }
        }
        .frame(width: 48, height: 48)
        .overlay {
            Canvas { context, _ in
                context.fill(Path(CGRect(x: 32, y: 11, width: 2, height: 2)), with: .color(Tide.sea))
                context.fill(Path(CGRect(x: 36, y: 8, width: 2, height: 2)), with: .color(Tide.blue))
                context.fill(Path(CGRect(x: 36, y: 13, width: 1, height: 1)), with: .color(Tide.cyan))
            }
        }
        .accessibilityHidden(true)
    }
}

/// Mask the light tile only. Both appearances share the original 1024 pt artwork.
private struct BookSilhouette: Shape {
    func path(in rect: CGRect) -> Path {
        var path = Path()
        path.move(to: CGPoint(x: 275, y: 349))
        path.addQuadCurve(to: CGPoint(x: 313, y: 313), control: CGPoint(x: 275, y: 314))
        path.addCurve(to: CGPoint(x: 526, y: 413), control1: CGPoint(x: 396, y: 317), control2: CGPoint(x: 484, y: 354))
        path.addCurve(to: CGPoint(x: 729, y: 309), control1: CGPoint(x: 568, y: 351), control2: CGPoint(x: 663, y: 313))
        path.addQuadCurve(to: CGPoint(x: 747, y: 328), control: CGPoint(x: 747, y: 308))
        path.addLine(to: CGPoint(x: 747, y: 592))
        path.addQuadCurve(to: CGPoint(x: 696, y: 647), control: CGPoint(x: 747, y: 641))
        path.addCurve(to: CGPoint(x: 523, y: 713), control1: CGPoint(x: 602, y: 657), control2: CGPoint(x: 550, y: 681))
        path.addCurve(to: CGPoint(x: 327, y: 633), control1: CGPoint(x: 504, y: 664), control2: CGPoint(x: 421, y: 641))
        path.addQuadCurve(to: CGPoint(x: 275, y: 583), control: CGPoint(x: 275, y: 629))
        path.closeSubpath()
        return path.applying(CGAffineTransform(translationX: rect.minX, y: rect.minY)
            .scaledBy(x: rect.width / 1024, y: rect.height / 1024))
    }
}
