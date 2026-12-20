#!/usr/bin/env bash
# Generates a crisp macOS .icns icon using AppKit/CoreGraphics and iconutil.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ICONSET="$ROOT/.build/AppIcon.iconset"
OUT_ICNS="$ROOT/Resources/AppIcon.icns"

mkdir -p "$ROOT/Resources"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"

ICONSET_DIR="$ICONSET" swift - <<'SWIFT'
import AppKit
import Foundation

let outDir = URL(fileURLWithPath: ProcessInfo.processInfo.environment["ICONSET_DIR"]!)
let specs: [(String, Int)] = [
    ("icon_16x16.png", 16),
    ("icon_16x16@2x.png", 32),
    ("icon_32x32.png", 32),
    ("icon_32x32@2x.png", 64),
    ("icon_128x128.png", 128),
    ("icon_128x128@2x.png", 256),
    ("icon_256x256.png", 256),
    ("icon_256x256@2x.png", 512),
    ("icon_512x512.png", 512),
    ("icon_512x512@2x.png", 1024),
]

func renderIcon(px: Int) -> Data {
    let s = CGFloat(px)
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil,
        pixelsWide: px,
        pixelsHigh: px,
        bitsPerSample: 8,
        samplesPerPixel: 4,
        hasAlpha: true,
        isPlanar: false,
        colorSpaceName: .deviceRGB,
        bytesPerRow: 0,
        bitsPerPixel: 0
    )!
    rep.size = NSSize(width: s, height: s)

    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)

    // macOS icon safe inset & rounded squircle
    let inset = s * 0.08
    let rect = NSRect(x: inset, y: inset, width: s - inset * 2, height: s - inset * 2)
    let radius = rect.width * 0.225
    let path = NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius)

    // Deep slate gradient background
    let bg = NSGradient(colors: [
        NSColor(calibratedRed: 0.06, green: 0.11, blue: 0.20, alpha: 1.0),
        NSColor(calibratedRed: 0.03, green: 0.06, blue: 0.12, alpha: 1.0),
    ])!
    bg.draw(in: path, angle: -90)

    // Subtle cyan border ring
    NSColor(calibratedRed: 0.22, green: 0.74, blue: 0.97, alpha: 0.55).setStroke()
    path.lineWidth = max(1.0, s * 0.018)
    path.stroke()

    // Drive gauge arc (bottom-open ring)
    let center = NSPoint(x: s * 0.5, y: s * 0.52)
    let ringR = s * 0.255
    let ringWidth = max(1.5, s * 0.068)

    let track = NSBezierPath()
    track.appendArc(withCenter: center, radius: ringR, startAngle: 220, endAngle: -40, clockwise: true)
    track.lineWidth = ringWidth
    track.lineCapStyle = .round
    NSColor(calibratedWhite: 1.0, alpha: 0.14).setStroke()
    track.stroke()

    let fill = NSBezierPath()
    fill.appendArc(withCenter: center, radius: ringR, startAngle: 220, endAngle: 25, clockwise: true)
    fill.lineWidth = ringWidth
    fill.lineCapStyle = .round
    NSColor(calibratedRed: 0.22, green: 0.74, blue: 0.97, alpha: 1.0).setStroke()
    fill.stroke()

    // Center drive icon bar + green status dot
    let barRect = NSRect(x: s * 0.34, y: s * 0.44, width: s * 0.32, height: s * 0.13)
    let barPath = NSBezierPath(roundedRect: barRect, xRadius: s * 0.03, yRadius: s * 0.03)
    NSColor(calibratedWhite: 1.0, alpha: 0.92).setFill()
    barPath.fill()

    let dotR = s * 0.028
    let dotRect = NSRect(x: barRect.maxX - s * 0.09, y: barRect.midY - dotR, width: dotR * 2, height: dotR * 2)
    NSColor(calibratedRed: 0.13, green: 0.77, blue: 0.37, alpha: 1.0).setFill()
    NSBezierPath(ovalIn: dotRect).fill()

    // Small spark accent (top right of ring)
    let sx = s * 0.70
    let sy = s * 0.71
    let sr = s * 0.075
    let spark = NSBezierPath()
    spark.move(to: NSPoint(x: sx, y: sy + sr))
    spark.curve(to: NSPoint(x: sx + sr, y: sy), controlPoint1: NSPoint(x: sx + sr * 0.18, y: sy + sr * 0.18), controlPoint2: NSPoint(x: sx + sr * 0.18, y: sy + sr * 0.18))
    spark.curve(to: NSPoint(x: sx, y: sy - sr), controlPoint1: NSPoint(x: sx + sr * 0.18, y: sy - sr * 0.18), controlPoint2: NSPoint(x: sx + sr * 0.18, y: sy - sr * 0.18))
    spark.curve(to: NSPoint(x: sx - sr, y: sy), controlPoint1: NSPoint(x: sx - sr * 0.18, y: sy - sr * 0.18), controlPoint2: NSPoint(x: sx - sr * 0.18, y: sy - sr * 0.18))
    spark.curve(to: NSPoint(x: sx, y: sy + sr), controlPoint1: NSPoint(x: sx - sr * 0.18, y: sy + sr * 0.18), controlPoint2: NSPoint(x: sx - sr * 0.18, y: sy + sr * 0.18))
    spark.close()
    NSColor(calibratedRed: 0.49, green: 0.88, blue: 0.99, alpha: 1.0).setFill()
    spark.fill()

    NSGraphicsContext.restoreGraphicsState()
    return rep.representation(using: .png, properties: [:])!
}

for (name, px) in specs {
    let data = renderIcon(px: px)
    try data.write(to: outDir.appendingPathComponent(name))
}
SWIFT

iconutil -c icns "$ICONSET" -o "$OUT_ICNS"
echo "Created $OUT_ICNS"
