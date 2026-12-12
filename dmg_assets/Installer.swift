// Regenerate from the project root with swift dmg_assets/Installer.swift.
import AppKit

let canvas = NSSize(width: 680, height: 412)
let bounds = NSRect(origin: .zero, size: canvas)
func color(_ rgb: Int, _ alpha: CGFloat = 1) -> NSColor {
    NSColor(srgbRed: CGFloat(rgb >> 16) / 255, green: CGFloat((rgb >> 8) & 255) / 255,
            blue: CGFloat(rgb & 255) / 255, alpha: alpha)
}
func label(_ string: String, y: CGFloat, size: CGFloat, weight: NSFont.Weight, ink: Int) {
    let text = NSAttributedString(string: string, attributes: [
        .font: NSFont.systemFont(ofSize: size, weight: weight), .foregroundColor: color(ink)])
    text.draw(at: .init(x: (canvas.width - text.size().width) / 2, y: y))
}
func paint() {
    NSGradient(colors: [color(0xE1EFFF), color(0xF6FBFF), color(0xD2F8F7)])!
        .draw(in: bounds, angle: 25)
    for x in stride(from: 0, through: 680, by: 3) {
        let u = Double(x) / 680
        for row in 0...36 {
            let v = Double(row) / 36
            let y = 355 + 60*sin(6*u - 0.8 + v*2) - 51*cos(4*u+v) + v*66
            let ink = u < 0.5 ? 0x1976FF : 0x00A4B2
            color(ink, (0.62 - 0.46*v) * min(1, abs(u - 0.5)*3)).setFill()
            NSRect(x: Double(x), y: y, width: 1.45, height: 1.45).fill()
        }
    }
    for x in stride(from: 10, through: 680, by: 14) {
        for y in stride(from: 8, through: 140, by: 14) {
            color(0x198BD9, max(0, abs(Double(x)-340)/600 - 0.29)).setFill()
            NSRect(x: x, y: y, width: 1, height: 1).fill()
        }
    }
    label("安装 Moisten", y: 45, size: 30, weight: .bold, ink: 0x102A48)
    label("将左侧的 Moisten 拖入右侧的「应用程序」文件夹", y: 94, size: 15, weight: .medium, ink: 0x3A5672)
    for x in [170.0, 510.0] {
        let tile = NSBezierPath(roundedRect: .init(x: x-77, y: 146, width: 154, height: 177),
                                xRadius: 34, yRadius: 34)
        color(0xFFFFFF, 0.52).setFill()
        tile.fill()
        color(0xFFFFFF, 0.95).setStroke()
        tile.stroke()
    }
    // The real Finder icons and localized labels remain interactive over these tiles.
    for i in 0..<15 {
        color(0x0774DA, 0.16 + 0.055*Double(i)).setFill()
        NSBezierPath(ovalIn: .init(x: 276 + 8*i, y: 213, width: 4, height: 4)).fill()
    }
    let arrow = NSBezierPath()
    arrow.move(to: .init(x: 383, y: 200))
    arrow.line(to: .init(x: 399, y: 215))
    arrow.line(to: .init(x: 383, y: 230))
    arrow.lineWidth = 4
    arrow.lineCapStyle = .round
    arrow.lineJoinStyle = .round
    color(0x0678CD).setStroke()
    arrow.stroke()
    label("拖动安装", y: 239, size: 12, weight: .semibold, ink: 0x2264A3)
}
for scale in [1, 2] {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 680*scale, pixelsHigh: 412*scale,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    rep.size = canvas
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx.cgContext, flipped: true)
    ctx.cgContext.translateBy(x: 0, y: 412)
    ctx.cgContext.scaleBy(x: 1, y: -1)
    paint()
    NSGraphicsContext.restoreGraphicsState()
    let suffix = scale == 1 ? "" : "@2x"
    try rep.representation(using: .png, properties: [:])!.write(
        to: URL(fileURLWithPath: "dmg_assets/dmg_background" + suffix + ".png"))
}
