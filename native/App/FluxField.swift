import SwiftUI

/// One procedural surface and two travelling waves. Keep the display clock local
/// so the workspace and its live log never participate in particle frames.
struct FluxField: View {
    let symbol: FluxSymbol
    let running: Bool
    let reducedMotion: Bool
    let focus: Int?
    let pointer: CGPoint
    @Environment(\.colorScheme) private var scheme
    @Environment(\.controlActiveState) private var window
    @State private var visible = true
    @State private var start = Date()
    @State private var pulse = Date.distantPast
    @State private var flight: FluxMorph?
    @State private var resting = true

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
                                    paused: !moving || (!running && resting))) { tick in
                let time = moving ? max(0, tick.date.timeIntervalSince(start)) : 0
                let weights = moving ? flight?.weights(at: tick.date) ?? [symbol: 1] : [symbol: 1]
                let burst = moving && symbol == .check
                    ? flight.map { max(0, tick.date.timeIntervalSince($0.start) - 0.55) / 0.8 } ?? 0 : 0
                let energy = moving && running ? exp(-5 * max(0, tick.date.timeIntervalSince(pulse))) : 0
                Canvas(rendersAsynchronously: true) { context, size in
                    var frame = ParticleFrame(size: size, dark: dark)
                    frame.draw(time, pointer: moving ? pointer : .zero, weights: weights,
                               pulse: energy, burst: burst)
                    frame.paint(in: &context)
                }
            }
        }
        .onScrollVisibilityChange(threshold: 0.05) { visible = $0 }
        .onChange(of: focus) { if focus != nil { pulse = .now } }
        .onChange(of: symbol) { old, new in
            let now = Date()
            let current = flight?.weights(at: now) ?? [old: 1]
            flight = moving ? FluxMorph(target: new, start: now, source: current) : nil
            resting = !moving
        }
        .task(id: flight?.start) {
            guard flight != nil else { return }
            try? await Task.sleep(for: .milliseconds(1400))
            if !Task.isCancelled { resting = true }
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

    mutating func draw(_ time: Double, pointer: CGPoint, weights: [FluxSymbol: Double],
                       pulse: Double, burst: Double) {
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
        let count = 2 * (columns + 1) * (rows + 1)
        let book = weights[.book] ?? 0
        let patterns = weights.compactMap { shape, weight -> (FluxSymbol, [FluxPoint], Double, Double, Double)? in
            guard shape != .book, weight > 0 else { return nil }
            let angle = shape == .sync ? time * 1.4 : 0.035 * sin(time * 1.4)
            return (shape, shape.points, weight, 0.92 * cos(angle), 0.92 * sin(angle))
        }
        let spread = max(0, 1 - weights.values.reduce(0) { $0 + $1 * $1 })
        for side in [-1.0, 1.0] {
            let left = side < 0
            let tint = left ? 0 : 3
            let width = left ? 137.0 : 125.0
            let phase = time * 1.05 + side * 0.75
            for i in 0...columns {
                let u = Double(i) / Double(columns)
                let rest = 1 - u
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
                    var px = spine + 6 * sin(v * .pi) * bookScale + side * distance * bookScale
                    var py = cy + bookScale * (pageY + fold + 2.5 * sin(time * 0.9))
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
                    var tone = tint + min(2, max(0, Int((light + highlight) * 2.1)))
                    var alpha = min(1, 0.62 + light * 0.32 + highlight) * (1 - drift * 0.83) * book
                    let pointSize = 1.38 + 0.39 * light + 0.48 * scan + 0.16 * noise
                    var diameter = pointSize * book
                    if !patterns.isEmpty {
                        let id = (left ? columns - i : columns + 1 + i) * (rows + 1) + j
                        var x = (px - cx) * book
                        var y = (py - cy) * book
                        for (shape, points, weight, cosine, sine) in patterns {
                            let index = id * points.count / count
                            let p = points[index]
                            let halo = p.fringe * (9 + 8 * sin(p.seed * 34.7))
                            let dx = p.x * cosine - p.y * sine + halo * sin(p.seed + time * 0.7)
                            let dy = p.y * cosine + p.x * sine - 9 + halo * cos(p.seed * 2.15 - time * 0.52)
                            let sweep = shape == .scan ? p.y - 88 * sin(time * 2.1) : p.x - 118 * sin(time * 1.5)
                            let glow = max(0, 1 - abs(sweep) / 24)
                            let lift = 3 * sin(time * 1.6 + p.x * 0.01)
                            x += weight * bookScale * (dx + pointer.x * 4)
                            y += weight * bookScale * (dy + lift + pointer.y * 4)
                            // Several moving particles converge on each grid cell.
                            // Resolve to one sharp pixel at rest instead of stacking light.
                            let unique = id == 0 || (id - 1) * points.count / count != index
                            let opacity = (0.91 + glow * 0.2 + noise * 0.12) * (1 - p.fringe * 0.7)
                            alpha += weight * (unique ? opacity : 0)
                            diameter += weight * (1.43 + glow * 0.55 + noise * 0.15)
                            if weight >= 0.5 {
                                tone = tint + (glow > 0.55 ? 2 : (noise + p.y / 85 > 0 ? 1 : 0))
                            }
                        }
                        px = cx + x + spread * bookScale * 29 * sin(seed + time)
                        py = cy + y + spread * bookScale * 43 * cos(seed * 1.3 + time)
                        alpha += spread * 0.38
                    }
                    let d = diameter * (compact ? 1.28 : 1) * bookScale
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
