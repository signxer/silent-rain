import SwiftUI

/// One procedural surface and two travelling waves. Keep the display clock local
/// so the workspace and its live log never participate in particle frames.
struct FluxField: View {
    let running: Bool
    let completed: Bool
    let reducedMotion: Bool
    let focus: Int?
    let pointer: CGPoint
    @Environment(\.colorScheme) private var scheme
    @Environment(\.controlActiveState) private var window
    @State private var visible = true
    @State private var start = Date()
    @State private var pulse = Date.distantPast
    @State private var finish: Date?

    var body: some View {
        let dark = scheme == .dark
        let moving = visible && window == .key && !reducedMotion
        ZStack {
            Tide.fog
            RadialGradient(colors: [Tide.blue.opacity(dark ? 0.31 : 0.18), .clear],
                           center: .init(x: 0.66, y: 0.64), startRadius: 0, endRadius: 280)
            RadialGradient(colors: [Tide.cyan.opacity(0.19), .clear],
                           center: .init(x: 0.86, y: 0.38), startRadius: 0, endRadius: 210)
            TimelineView(.animation(minimumInterval: 1 / 24.0,
                                    paused: !moving || (!running && finish == nil))) { tick in
                let time = moving && running ? max(0, tick.date.timeIntervalSince(start)) : 0
                let burst = moving ? finish.map { tick.date.timeIntervalSince($0) / 1.2 } ?? 0 : 0
                let energy = moving && running ? exp(-5 * max(0, tick.date.timeIntervalSince(pulse))) : 0
                let intro = moving && running ? 1 - pow(1 - min(1, time / 0.72), 4) : 1
                Canvas(rendersAsynchronously: true) { context, size in
                    var frame = ParticleFrame(size: size, dark: dark)
                    frame.draw(time, pointer: moving ? pointer : .zero, intro: intro,
                               pulse: energy, burst: burst)
                    frame.paint(in: &context)
                }
            }
        }
        .onScrollVisibilityChange(threshold: 0.05) { visible = $0 }
        .onChange(of: running) { if running { start = .now } }
        .onChange(of: focus) { if focus != nil { pulse = .now } }
        .task(id: completed) {
            guard completed, !reducedMotion else { finish = nil; return }
            finish = .now
            try? await Task.sleep(for: .milliseconds(1250))
            if !Task.isCancelled { finish = nil }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

private struct ParticleFrame {
    let size: CGSize
    let dark: Bool
    // Quantize opacity to batch the full mesh into at most 48 Core Graphics draws.
    private var buckets = Array(repeating: [CGRect](), count: 48)
    private static let night = [0x286BFF,0x42ABFF,0x9CEBFF,0x03AFBF,0x23E5D6,0xA0FFF2]
    private static let day = [0x164BD8,0x137AE1,0x299DEE,0x007E9E,0x00ACB3,0x00C7B0]

    init(size: CGSize, dark: Bool) {
        self.size = size
        self.dark = dark
    }

    private mutating func dot(_ x: Double, _ y: Double, _ width: Double, _ tone: Int, _ alpha: Double) {
        guard alpha > 0.025 else { return }
        let index = min(7, Int(alpha * 8)) * 6 + tone
        buckets[index].append(CGRect(x: x, y: y, width: width, height: width))
    }

    func paint(in context: inout GraphicsContext) {
        let palette = dark ? Self.night : Self.day
        context.withCGContext { cg in
            if dark { cg.setBlendMode(.plusLighter) }
            for (index, rects) in buckets.enumerated() where !rects.isEmpty {
                let rgb = palette[index % 6]
                cg.setFillColor(red: CGFloat(rgb >> 16) / 255,
                                green: CGFloat((rgb >> 8) & 255) / 255,
                                blue: CGFloat(rgb & 255) / 255,
                                alpha: (CGFloat(index / 6) + 0.5) / 8)
                cg.fill(rects)
            }
        }
    }

    mutating func draw(_ time: Double, pointer: CGPoint, intro: Double, pulse: Double, burst: Double) {
        let w = Double(size.width), h = Double(size.height)
        let compact = w < 780
        let cx = w * (compact ? 0.765 : 0.736), cy = h * 0.455
        let scale = 0.93 * min(h / 366, w / 865)
        for i in 0..<180 {
            let a = Double(i) / 180, x = w * (0.30 + 0.71 * a)
            let weight = min(1, max(0, (a - 0.14) * 3.6)) * min(1, max(0.14, (abs(x - cx) - 72 * scale) / 65))
            for layer in 0...1 {
                for j in 0..<18 {
                    let v = Double(j) / 18
                    let wave = 0.15 * sin(a * 9 + v * 1.92 + time * 0.31 + Double(layer) * 2.3)
                    let y = cy + h * (0.1 + 0.24 * v - 0.21 * a + wave + 0.08 * cos(v * 4 - a * 5 + time * 0.37) - Double(layer) * 0.08)
                    dot(x, y, (1.35 - v * 0.55) * scale, layer == 0 ? 4 : 2, (0.42 - v * 0.32) * weight)
                }
            }
        }
        // Each sheet is parameterized from the spine (u=0) to the fore-edge
        // (u=1). The two cubic profiles approximate the original book icon.
        let columns = compact ? 38 : 50
        let rows = compact ? 52 : 66
        let bookScale = min(w / 920, h / 312)
        let release = sin(min(1, max(0, burst)) * .pi)
        let scatter = (1 - intro) * 46
        for side in [-1.0, 1.0] {
            let left = side < 0
            let tint = left ? 0 : 3
            let width = left ? 137.0 : 125.0
            let phase = time * 1.05 + side * 0.75
            for i in 0...columns {
                let u = Double(i) / Double(columns)
                let rest = 1 - u
                let open = min(1, max(0, intro * 1.35 - u * 0.35))
                let arch = sin(u * .pi)
                let top = -53 - 53 * (1 - rest * rest * rest) - 5 * u
                let bottom = 109 - (left ? 43 : 37) * (1 - rest * rest * rest) - 5 * u
                let lift = u * (10 * sin(phase - 2 * u) + 7 * pointer.y + 9 * pulse + release * 10)
                let sweep = 4.5 * u - time * 1.7 + 0.3 * side
                let depth = 1 + side * pointer.x * 0.055 + 0.025 * cos(phase - u)
                let spine = cx + 5 * bookScale
                for j in 0...rows {
                    let v = Double(j) / Double(rows)
                    let corner = max(0, 1 - min(v, 1 - v) * 5)
                    let rounding = (v < 0.5 ? 12.0 : 17.0) * corner * corner * u * u
                    let curl = arch * (9 * sin(phase - 4 * u + 2 * v) + side * 4 * pointer.x)
                    let seam = 0.75 + (1 - v) * 2 + 1.5 * sin(v * .pi)
                    let distance = seam + (width * u - rounding + curl) * depth
                    let pageY = top + (bottom - top) * v - lift * (1 - 0.4 * v)
                    let fold = 11 * arch * sin(phase - u * 4 + v * 1.4)
                    var px = spine + 6 * sin(v * .pi) * bookScale + side * distance * bookScale * (0.63 + 0.37 * open)
                    var py = cy + bookScale * (pageY + fold + 2.5 * sin(time * 0.9))
                    if scatter > 0 {
                        px += scatter * sin(Double(i * 54 + j * 17))
                        py += scatter * sin(Double(i * 34 + j * 81))
                    }
                    // Density falls away at every boundary. The page has no drawn contour.
                    let drift = max(0, 1 - min(u * 15, (1 - u) * 5, v * 9, (1 - v) * 9))
                    let seed = Double(i * 271 + j * 79) * side
                    let noise = sin(seed * 34.7)
                    let dispersion = drift * drift * (0.55 + 0.45 * noise) * (0.32 + 0.55 * u)
                    px += dispersion * 25 * sin(seed + time * 0.7) * bookScale
                    py += dispersion * 18 * cos(seed * 2.15 - time * 0.52) * bookScale
                    let scan = pow(max(0, cos(sweep + v * 0.98)), 14)
                    let light = 0.54 * (1 - v) + 0.28 * u + 0.22 * sin(5 * u - v * 2 + phase)
                    let highlight = scan * 0.48 + release * 0.35
                    let tone = tint + min(2, max(0, Int((light + highlight) * 2.1)))
                    let alpha = min(1, 0.62 + light * 0.32 + highlight) * open * (1 - drift * 0.83)
                    let pointSize = 1.38 + 0.39 * light + 0.48 * scan + 0.16 * noise
                    let d = pointSize * (compact ? 1.28 : 1) * bookScale
                    dot(px, py, d, tone, alpha)
                    if burst > 0 && burst < 1 && (i * 11 + j * 7).isMultiple(of: 17) {
                        let step = burst * (36 + 24 * sin(Double(i + j * 3))) * bookScale
                        dot(px + side * step, py - step * (0.5 + v), d, tint + 2, 1 - burst)
                    }
                }
            }
        }
    }
}

/// A quieter, static variation for settings and the log header.
struct FluxRibbon: View {
    var body: some View {
        Canvas { context, size in
            for layer in 0..<2 {
                var points = Path()
                for i in 0..<150 {
                    let u = Double(i) / 150
                    for j in 0..<12 {
                        let v = Double(j) / 12
                        let wave = sin(11 * u + 2.5 * v + Double(layer) * 2.6)
                        let y = size.height * (0.40 + 0.27 * wave + v * 0.24)
                        points.addRect(CGRect(x: size.width * u, y: y, width: 1.4, height: 1.4))
                    }
                }
                context.fill(points, with: .linearGradient(
                    Gradient(colors: [.clear, Tide.blue.opacity(0.32), Tide.sea.opacity(0.74)]),
                    startPoint: .zero, endPoint: CGPoint(x: size.width, y: 0)))
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}
