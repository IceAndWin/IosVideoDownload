import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let size: CGFloat = 1024
let width = Int(size)
let height = Int(size)
let colorSpace = CGColorSpace(name: CGColorSpace.sRGB)!

guard let ctx = CGContext(
    data: nil,
    width: width,
    height: height,
    bitsPerComponent: 8,
    bytesPerRow: 0,
    space: colorSpace,
    bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue
) else {
    fatalError("Failed to create CGContext")
}

ctx.setAllowsAntialiasing(true)
ctx.setShouldAntialias(true)
ctx.interpolationQuality = .high

func color(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1.0) -> CGColor {
    CGColor(colorSpace: colorSpace, components: [r/255.0, g/255.0, b/255.0, a])!
}

// 1. Rich deep midnight-indigo to electric violet-blue background gradient
let bgColors = [
    color(11, 14, 38),      // Deep midnight navy (top-left)
    color(25, 24, 78),      // Rich indigo (middle)
    color(48, 28, 122),     // Electric violet-blue (bottom-right)
] as CFArray
let bgGradient = CGGradient(colorsSpace: colorSpace, colors: bgColors, locations: [0.0, 0.52, 1.0])!
ctx.drawLinearGradient(
    bgGradient,
    start: CGPoint(x: 0, y: size),
    end: CGPoint(x: size, y: 0),
    options: []
)

// 2. Luminous ambient radial glow (top-right cyan & bottom-left magenta-violet)
let cyanGlowColors = [
    color(0, 224, 255, 0.42),
    color(56, 130, 255, 0.16),
    color(0, 224, 255, 0.0)
] as CFArray
let cyanGlow = CGGradient(colorsSpace: colorSpace, colors: cyanGlowColors, locations: [0.0, 0.45, 1.0])!
ctx.drawRadialGradient(
    cyanGlow,
    startCenter: CGPoint(x: size * 0.78, y: size * 0.80),
    startRadius: 0,
    endCenter: CGPoint(x: size * 0.78, y: size * 0.80),
    endRadius: size * 0.65,
    options: [.drawsBeforeStartLocation]
)

let violetGlowColors = [
    color(142, 72, 255, 0.35),
    color(142, 72, 255, 0.0)
] as CFArray
let violetGlow = CGGradient(colorsSpace: colorSpace, colors: violetGlowColors, locations: [0.0, 1.0])!
ctx.drawRadialGradient(
    violetGlow,
    startCenter: CGPoint(x: size * 0.22, y: size * 0.20),
    startRadius: 0,
    endCenter: CGPoint(x: size * 0.22, y: size * 0.20),
    endRadius: size * 0.58,
    options: [.drawsBeforeStartLocation]
)

// 3. Frosted glass rounded vault frame (centered squircle)
let frameRect = CGRect(x: 172, y: 172, width: 680, height: 680)
let framePath = CGPath(roundedRect: frameRect, cornerWidth: 168, cornerHeight: 168, transform: nil)

// Subtle drop shadow under glass vault
ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -22), blur: 55, color: color(4, 6, 20, 0.65))
ctx.addPath(framePath)
ctx.setFillColor(color(255, 255, 255, 0.08))
ctx.fillPath()
ctx.restoreGState()

// Frosted glass inner gradient fill
ctx.saveGState()
ctx.addPath(framePath)
ctx.clip()
let glassFill = CGGradient(
    colorsSpace: colorSpace,
    colors: [
        color(255, 255, 255, 0.22),
        color(140, 190, 255, 0.09),
        color(255, 255, 255, 0.04)
    ] as CFArray,
    locations: [0.0, 0.5, 1.0]
)!
ctx.drawLinearGradient(
    glassFill,
    start: CGPoint(x: frameRect.minX, y: frameRect.maxY),
    end: CGPoint(x: frameRect.maxX, y: frameRect.minY),
    options: []
)
ctx.restoreGState()

// Crisp luminous glass rim border
ctx.saveGState()
ctx.addPath(framePath)
ctx.setLineWidth(7.0)
ctx.replacePathWithStrokedPath()
ctx.clip()
let rimGrad = CGGradient(
    colorsSpace: colorSpace,
    colors: [
        color(180, 245, 255, 0.78),
        color(120, 175, 255, 0.30),
        color(190, 130, 255, 0.50)
    ] as CFArray,
    locations: [0.0, 0.5, 1.0]
)!
ctx.drawLinearGradient(
    rimGrad,
    start: CGPoint(x: frameRect.minX, y: frameRect.maxY),
    end: CGPoint(x: frameRect.maxX, y: frameRect.minY),
    options: []
)
ctx.restoreGState()

// 4. Stylized Play-Triangle (upper-center, shifted slightly up-right for optical balance)
func roundedTrianglePath(p1: CGPoint, p2: CGPoint, p3: CGPoint, radius: CGFloat) -> CGPath {
    let path = CGMutablePath()
    let mid12 = CGPoint(x: (p1.x + p2.x) / 2, y: (p1.y + p2.y) / 2)
    path.move(to: mid12)
    path.addArc(tangent1End: p2, tangent2End: p3, radius: radius)
    path.addArc(tangent1End: p3, tangent2End: p1, radius: radius)
    path.addArc(tangent1End: p1, tangent2End: p2, radius: radius)
    path.closeSubpath()
    return path
}

// Note: CoreGraphics Y=0 is bottom, Y=1024 is top!
let playCenterY: CGFloat = 588
let playPath = roundedTrianglePath(
    p1: CGPoint(x: 416, y: playCenterY + 122),
    p2: CGPoint(x: 642, y: playCenterY),
    p3: CGPoint(x: 416, y: playCenterY - 122),
    radius: 26
)

ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -10), blur: 32, color: color(0, 224, 255, 0.45))
ctx.addPath(playPath)
ctx.clip()
let playGrad = CGGradient(
    colorsSpace: colorSpace,
    colors: [
        color(255, 255, 255, 0.98),
        color(175, 244, 255, 0.95),
        color(52, 206, 255, 0.96)
    ] as CFArray,
    locations: [0.0, 0.55, 1.0]
)!
ctx.drawLinearGradient(
    playGrad,
    start: CGPoint(x: 416, y: playCenterY + 130),
    end: CGPoint(x: 642, y: playCenterY - 130),
    options: []
)
ctx.restoreGState()

// 5. Sleek Downward Download Chevron + Vault Tray Bar below Play icon
ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -4), blur: 24, color: color(0, 232, 255, 0.65))
ctx.setLineCap(.round)
ctx.setLineJoin(.round)

// Glowing cyan downward chevron
let chevron = CGMutablePath()
chevron.move(to: CGPoint(x: 414, y: 392))
chevron.addLine(to: CGPoint(x: 512, y: 306))
chevron.addLine(to: CGPoint(x: 610, y: 392))

ctx.addPath(chevron)
ctx.setLineWidth(38)
ctx.replacePathWithStrokedPath()
ctx.clip()
let chevGrad = CGGradient(
    colorsSpace: colorSpace,
    colors: [
        color(100, 245, 255, 1.0),
        color(42, 182, 255, 1.0)
    ] as CFArray,
    locations: [0.0, 1.0]
)!
ctx.drawLinearGradient(
    chevGrad,
    start: CGPoint(x: 400, y: 400),
    end: CGPoint(x: 620, y: 295),
    options: []
)
ctx.restoreGState()

// Subtle base dock bar inside vault
let dockRect = CGRect(x: 368, y: 242, width: 288, height: 24)
let dockPath = CGPath(roundedRect: dockRect, cornerWidth: 12, cornerHeight: 12, transform: nil)
ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: 0), blur: 18, color: color(0, 232, 255, 0.5))
ctx.addPath(dockPath)
ctx.setFillColor(color(210, 248, 255, 0.90))
ctx.fillPath()
ctx.restoreGState()

guard let cgImage = ctx.makeImage() else {
    fatalError("Failed to create CGImage")
}

let outPaths = [
    "/Users/user/Documents/isko-projects/mobile-downloadApp/assets/AppIcon-1024.png",
    "/Users/user/Documents/isko-projects/mobile-downloadApp/ios/ClipVault/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png"
]

let fm = FileManager.default
for path in outPaths {
    let url = URL(fileURLWithPath: path)
    try? fm.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
    guard let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil) else {
        fatalError("Failed to create destination for \(path)")
    }
    CGImageDestinationAddImage(dest, cgImage, nil)
    if !CGImageDestinationFinalize(dest) {
        fatalError("Failed to finalize PNG at \(path)")
    }
    print("Saved icon -> \(path)")
}
