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
    static let pageSwitch = Animation.timingCurve(0.23, 1, 0.32, 1, duration: 0.22)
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
    @Environment(\.colorScheme) private var scheme
    private static func load(_ name: String) -> NSImage {
        let source = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent(name + ".png")
        let icon = Bundle.main.url(forResource: name, withExtension: "png") ?? source
        return NSImage(contentsOf: icon) ?? NSApp.applicationIconImage
    }
    private static let light = load("icon")
    private static let dark = load("icon-dark")

    var body: some View {
        Image(nsImage: scheme == .dark ? Self.dark : Self.light)
            .resizable().interpolation(.high)
            .frame(width: 48, height: 48)
            .accessibilityHidden(true)
    }
}
