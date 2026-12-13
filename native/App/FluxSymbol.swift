import Foundation

struct FluxPoint {
    let x, y, fringe, seed: Double
}

enum FluxSymbol: CaseIterable {
    case book, key, scan, sync, check, pause, warning

    /// Sample each silhouette in column order so neighboring book particles
    /// travel together. This table is shared across windows and display frames.
    private static let patterns: [Self: [FluxPoint]] = {
        var result: [Self: [FluxPoint]] = [:]
        for shape in allCases where shape != .book {
            var points: [FluxPoint] = []
            for i in -55...55 {
                for j in -44...44 {
                    let x = Double(i) * 2.5, y = Double(j) * 2.5
                    guard shape.contains(x, y) else { continue }
                    // Sample depth once. Feather thin scanner marks as well as wide strokes.
                    var depth = 0.0
                    for d in [2.5, 5, 7.5, 10] {
                        guard shape.contains(x - d, y), shape.contains(x + d, y),
                              shape.contains(x, y - d), shape.contains(x, y + d) else { break }
                        depth += 1
                    }
                    let seed = Double(i * 271 + j * 79)
                    let fringe = pow(1 - depth / 4, 2)
                    points.append(FluxPoint(x: x, y: y, fringe: fringe, seed: seed))
                }
            }
            result[shape] = points
        }
        return result
    }()

    var points: [FluxPoint] { Self.patterns[self] ?? [] }

    private func contains(_ x: Double, _ y: Double) -> Bool {
        func segment(_ ax: Double, _ ay: Double, _ bx: Double, _ by: Double, _ radius: Double) -> Bool {
            let dx = bx - ax, dy = by - ay
            let u = min(1, max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            return hypot(x - ax - u * dx, y - ay - u * dy) <= radius
        }
        switch self {
        case .key:
            let ring = hypot(x + 55, y + 40)
            return (ring <= 60 && ring >= 29)
                || segment(-16, -10, 98, 77, 16)
                || segment(58, 47, 39, 72, 12)
                || segment(91, 72, 73, 96, 12)
        case .scan:
            let a = abs(x), b = abs(y)
            let corner = (a >= 68 && a <= 111 && b >= 76 && b <= 92)
                || (a >= 95 && a <= 111 && b >= 51 && b <= 92)
            // Three rows of data with a staggered trailing edge.
            let row = Int((y + 60) / 42)
            let line = abs(y - Double(row - 1) * 42) <= 10
            return corner || (line && (abs(x + 64) <= 10 || (x >= -38 && x <= (row == 2 ? 34 : 76))))
        case .sync:
            let a = y > 0 ? -x : x, b = -abs(y)
            let arc = abs(hypot(a, b) - 77) <= 12 && b <= -12 && (a < 0 || b < -38)
            let arrow = b >= -39 - (a - 26) * 0.46 && b <= -9 + (a - 79) * 0.57
                && b <= -9 - (a - 79) * 4.3
            return arc || arrow
        case .check:
            let ring = hypot(x, y)
            return segment(-83, 0, -26, 56, 17) || segment(-26, 56, 94, -67, 17)
                || (abs(ring - 100) < 5 && (x < 0 || y > 0) && abs(y) > 22)
        case .pause:
            return segment(-38, -66, -38, 66, 19) || segment(38, -66, 38, 66, 19)
        case .warning:
            return segment(0, -76, 0, 20, 17) || hypot(x, y - 72) < 19
                || abs(hypot(x, y) - 104) < 6
        case .book: return false
        }
    }
}

/// Snapshot the current mix on interruption, including mid-flight changes such
/// as a fast login followed immediately by syncing and course collection.
struct FluxMorph {
    static let duration = 0.85
    let target: FluxSymbol
    let start: Date
    let source: [FluxSymbol: Double]

    func weights(at date: Date) -> [FluxSymbol: Double] {
        let t = min(1, max(0, date.timeIntervalSince(start) / Self.duration))
        if t == 1 { return [target: 1] }
        let blend = t * t * (3 - 2 * t)
        var weights = source.mapValues { $0 * (1 - blend) }
        weights[target, default: 0] += blend
        return weights
    }
}
