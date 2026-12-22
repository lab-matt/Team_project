import SwiftUI

/// Decorative web behind the central controls. While recording, the web
/// trembles with microphone level and more spiders appear as volume rises.
/// Honors Reduce Motion by drawing a still web with no spiders moving.
struct SpiderWebView: View {
    var level: Float
    @Environment(\.palette) private var palette
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private let spokes = 12
    private let rings = 7

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: reduceMotion || level == 0)) { context in
            Canvas { ctx, size in
                let t = reduceMotion ? 0 : context.date.timeIntervalSinceReferenceDate
                draw(in: &ctx, size: size, time: t)
            }
        }
    }

    private func draw(in ctx: inout GraphicsContext, size: CGSize, time: Double) {
        let center = CGPoint(x: size.width / 2, y: size.height / 2)
        let radius = min(size.width, size.height) * 0.62
        let wobble = reduceMotion ? 0 : Double(level) * 6
        func point(spoke: Int, ring: Double) -> CGPoint {
            let angle = Double(spoke) / Double(spokes) * 2 * .pi
            let r = radius * ring / Double(rings) + sin(time * 7 + Double(spoke) * 1.3 + ring) * wobble
            return CGPoint(x: center.x + cos(angle) * r, y: center.y + sin(angle) * r)
        }

        var web = Path()
        for spoke in 0..<spokes {
            web.move(to: center)
            web.addLine(to: point(spoke: spoke, ring: Double(rings)))
        }
        for ring in 1...rings {
            // Rings sag slightly between spokes, like real silk.
            web.move(to: point(spoke: 0, ring: Double(ring)))
            for spoke in 1...spokes {
                let a = point(spoke: spoke - 1, ring: Double(ring))
                let b = point(spoke: spoke % spokes, ring: Double(ring))
                let mid = CGPoint(x: (a.x + b.x) / 2, y: (a.y + b.y) / 2)
                let control = CGPoint(x: mid.x + (center.x - mid.x) * 0.08, y: mid.y + (center.y - mid.y) * 0.08)
                web.addQuadCurve(to: b, control: control)
            }
        }
        ctx.stroke(web, with: .color(palette.watermark), lineWidth: 1.2)

        // Spiders gather the voice: 0 when quiet, up to 8 when loud.
        let count = reduceMotion ? 0 : Int((level * 10).rounded())
        for index in 0..<min(count, 8) {
            let spoke = (index * 5) % spokes
            let travel = (sin(time * 1.5 + Double(index)) + 1) / 2
            let p = point(spoke: spoke, ring: 1.5 + travel * Double(rings - 2))
            drawSpider(in: &ctx, at: p)
        }
    }

    private func drawSpider(in ctx: inout GraphicsContext, at p: CGPoint) {
        var legs = Path()
        for side in [-1.0, 1.0] {
            for i in 0..<4 {
                let y = Double(i) * 2.2 - 3.3
                legs.move(to: CGPoint(x: p.x, y: p.y + y * 0.5))
                legs.addLine(to: CGPoint(x: p.x + side * 5, y: p.y + y - 1.5))
                legs.addLine(to: CGPoint(x: p.x + side * 8, y: p.y + y + 1.5))
            }
        }
        ctx.stroke(legs, with: .color(palette.muted), lineWidth: 1)
        ctx.fill(Path(ellipseIn: CGRect(x: p.x - 3, y: p.y - 4, width: 6, height: 8)), with: .color(palette.muted))
    }
}
