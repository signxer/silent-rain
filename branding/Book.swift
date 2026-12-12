// Moisten · a fan of three bent leaves and a dissolving fore-edge.
// Original artwork, authored in a 1024-unit coordinate space. No base bitmap.
import AppKit

func color(_ hex: Int, _ alpha: CGFloat = 1) -> NSColor {
    .init(srgbRed: CGFloat(hex >> 16)/255, green: CGFloat((hex >> 8)&255)/255,
          blue: CGFloat(hex&255)/255, alpha: alpha)
}
extension NSBezierPath {
    func start(_ x: CGFloat, _ y: CGFloat) { move(to: CGPoint(x:x,y:y)) }
    func to(_ x: CGFloat, _ y: CGFloat) { line(to: CGPoint(x:x,y:y)) }
    func bend(_ x: CGFloat, _ y: CGFloat, _ a: CGFloat, _ b: CGFloat, _ c: CGFloat, _ d: CGFloat) {
        curve(to: .init(x:c,y:d),controlPoint1: .init(x:x,y:y),controlPoint2: .init(x:a,y:b))
    }
    func shade(_ stops: [Int], _ angle: CGFloat = 90) {
        NSGradient(colors: stops.map { color($0) })!.draw(in:self, angle:angle)
    }
}
func draw(dark: Bool, compact: Bool) {
    let plate = NSBezierPath(roundedRect:.init(x:100,y:100,width:824,height:824),xRadius:190,yRadius:190)
    plate.shade(dark ? [0x1F4773,0x0F2452,0x080E2C] : [0xFCFFFF,0xEAF4FF,0xCDDEF9],70)
    NSGraphicsContext.saveGraphicsState()
    plate.addClip()
    func light(_ x: CGFloat, _ y: CGFloat, _ r: CGFloat, _ tint: Int, _ opacity: CGFloat) {
        NSGradient(starting:color(tint,opacity),ending:color(tint,0))!.draw(
            fromCenter:CGPoint(x:x,y:y),radius:0,toCenter:CGPoint(x:x,y:y),radius:r,options:[])
    }
    light(366,710,328,0x065AFF,dark ? 0.65:0.23)
    light(725,496,345,0x00EFD5,dark ? 0.23:0.16)
    light(288,78,560,0x8DEBFF,dark ? 0.14:0.38)
    if !compact {
        plate.lineWidth = 11
        color(0xFFFFFF,dark ? 0.18:0.66).setStroke()
        plate.stroke()
    }

    // Low, fully open outer covers. The two inner leaves rise at different angles.
    let cover = NSBezierPath()
    cover.start(202,422)
    cover.bend(201,398,213,388,235,392)
    cover.bend(360,403,453,471,512,536)
    cover.bend(582,472,669,402,788,388)
    cover.bend(811,385,823,396,822,420)
    cover.to(822,649)
    cover.bend(822,671,813,682,789,685)
    cover.bend(660,696,596,722,540,764)
    cover.bend(521,779,504,779,481,764)
    cover.bend(424,721,349,692,234,686)
    cover.bend(212,684,202,670,202,649)
    cover.close()
    cover.shade(dark ? [0x628BFF,0x3D67FB,0x2091FA,0x18E4DA] : [0x1858E9,0x1624A7,0x0251AB,0x009CBB],7)
    let lower = NSBezierPath()
    lower.start(235,395)
    lower.bend(235,376,246,368,266,373)
    lower.bend(363,389,455,439,511,535)
    lower.bend(577,445,646,391,757,369)
    lower.bend(778,365,790,374,790,395)
    lower.to(790,618)
    lower.bend(791,636,785,644,767,648)
    lower.bend(651,664,592,690,513,751)
    lower.bend(443,699,371,662,257,649)
    lower.bend(240,647,235,637,235,619)
    lower.close()
    lower.shade([0x69EAFF,0x0979FF,0x3432D7,0x00B2DA,0x50FFE7],1)

    let left = NSBezierPath()
    left.start(281,309)
    left.bend(281,288,293,282,310,288)
    left.bend(399,317,466,363,509,442)
    left.to(509,742)
    left.bend(464,666,386,630,304,610)
    left.bend(288,606,281,596,281,579)
    left.close()
    left.shade([0x86E7FF,0x49C2FF,0x248BFF,0x1955EB,0x1920A0],64)
    let right = NSBezierPath()
    right.start(516,441)
    right.bend(560,361,635,313,722,285)
    right.bend(737,280,747,288,747,304)
    right.to(747,573)
    right.bend(747,596,741,605,721,611)
    right.bend(633,634,565,671,516,742)
    right.close()
    right.shade([0xAAFFF6,0x45F9E0,0x00D5CB,0x00A2C7,0x055ABC],117)
    let page = NSBezierPath()
    page.start(514,443)
    page.bend(532,365,568,282,624,235)
    page.bend(636,225,646,230,646,246)
    page.to(646,500)
    page.bend(646,521,640,535,623,551)
    page.bend(565,603,532,655,514,738)
    page.close()
    page.shade([0x86F9FF,0x53EAFA,0x04C4FA,0x018AFF,0x0038CA],102)

    // Halftone value and size both follow the fold. The last columns
    // dissolve into the plate and leave an asymmetric negative space.
    if !compact {
        NSGraphicsContext.saveGraphicsState()
        right.addClip()
        let wash = NSBezierPath(rect:.init(x:646,y:246,width:139,height:218))
        NSGradient(colors:[color(dark ? 0x132D50:0xE1F6FF,0.98),color(dark ? 0x132D50:0xE1F6FF,0)])!
            .draw(in:wash,angle:92)
        NSGraphicsContext.restoreGraphicsState()
        for i in 0...9 {
            for j in 0...13 {
                let x = 655.0 + Double(i)*15.5
                let y = 283.0 + Double(j)*15.5 - Double(i)*6.1
                let f = Double(j)/13
                let strength = min(1, max(0, 0.58 + f*0.65 - Double(i)*0.055))
                if (i > 5 && j > 8) || (i == 9 && j > 5) || ((i*31 + j*11)%17 > Int(strength*23)) { continue }
                let r = min(14.5, max(3, 17*strength))
                color(dark ? 0x61FFF3:0x009CAE, min(1, strength*1.65)*(1-pow(f,3))).setFill()
                NSBezierPath(roundedRect:.init(x:x,y:y,width:r,height:r),xRadius:2,yRadius:2).fill()
            }
        }
        NSGraphicsContext.saveGraphicsState()
        left.addClip()
        for i in 0..<13 {
            for j in 0...6 {
                let s = 2.0+Double(j)*1.6
                let x = 286 + Double(i)*17
                let y = 458 + Double(j)*17 + 0.0028*pow(x-291,2)
                color(0x7DDCFF,0.12+Double(j)*0.042).setFill()
                NSRect(x:x, y:y, width:s,height:s).fill()
            }
        }
        NSGraphicsContext.restoreGraphicsState()
    }
    NSGraphicsContext.restoreGraphicsState()
}

for dark in [false,true] {
    for size in [16, 32, 48, 64, 128, 256, 512, 1024] {
        let rep = NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:size,pixelsHigh:size,
            bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,
            colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
        let ctx = NSGraphicsContext(bitmapImageRep:rep)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = ctx
        ctx.cgContext.translateBy(x:0,y:CGFloat(size))
        ctx.cgContext.scaleBy(x:CGFloat(size)/1024,y:CGFloat(size)/(-1024))
        draw(dark:dark,compact:size<64)
        NSGraphicsContext.restoreGraphicsState()
        let name = dark ? "icon-dark" : "icon"
        let path = size == 1024 ? name + ".png" : "build/" + name + "-\(size).png"
        try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:path))
    }
}

// ICO entries are the actual small-size renderings, not scaled copies of the 1024px tile.
func word<T: FixedWidthInteger>(_ value: T) -> Data {
    withUnsafeBytes(of: value.littleEndian) { Data($0) }
}
let sizes = [16,32,48,64,128,256]
var header = Data([0,0,1,0,UInt8(sizes.count),0])
var payload = Data()
for size in sizes {
    let png = try Data(contentsOf: URL(fileURLWithPath:"build/icon-\(size).png"))
    let dim = UInt8(truncatingIfNeeded:size)
    header.append(contentsOf:[dim,dim,0,0,1,0,32,0])
    header.append(word(UInt32(png.count)))
    header.append(word(UInt32(6+sizes.count*16+payload.count)))
    payload.append(png)
}
try (header + payload).write(to:URL(fileURLWithPath:"icon.ico"))
