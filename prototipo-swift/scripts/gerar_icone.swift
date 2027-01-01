// Desenha macos/icone.png: a silhueta do Caderno em branco sobre o azul do macOS.
// Uso, na raiz do projeto:
//   swift prototipo-swift/scripts/gerar_icone.swift src/caderno/assets/icon.png prototipo-swift/macos/icone.png

import AppKit
import SwiftUI

/// Medidas em uma tela de 1024, iguais às que o macOS dá ao ícone da versão em Python.
enum Layout {
    static let canvas = 1024
    static let plate = CGRect(x: 100, y: 100, width: 824, height: 824)
    static let cornerRadius: CGFloat = 185
    /// Área visível da silhueta no ícone; o desenho original é ajustado para coincidir com ela.
    static let figure = CGRect(x: 288, y: 213, width: 428, height: 577)
}

func color(_ hex: Int, _ alpha: CGFloat = 1) -> CGColor {
    CGColor(srgbRed: CGFloat(hex >> 16 & 0xFF) / 255, green: CGFloat(hex >> 8 & 0xFF) / 255, blue: CGFloat(hex & 0xFF) / 255, alpha: alpha)
}

func makeContext() -> CGContext {
    let context = CGContext(data: nil, width: Layout.canvas, height: Layout.canvas, bitsPerComponent: 8, bytesPerRow: 0,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    context.interpolationQuality = .high
    // Coordenadas a partir do alto, como nas medidas.
    context.translateBy(x: 0, y: CGFloat(Layout.canvas))
    context.scaleBy(x: 1, y: -1)
    return context
}

func fill(_ context: CGContext, from top: CGFloat, to bottom: CGFloat, _ stops: [(CGColor, CGFloat)]) {
    let gradient = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: stops.map(\.0) as CFArray, locations: stops.map(\.1))!
    context.drawLinearGradient(gradient, start: CGPoint(x: 0, y: top), end: CGPoint(x: 0, y: bottom), options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
}

func drawUpright(_ image: CGImage, in rect: CGRect, _ context: CGContext) {
    context.saveGState()
    context.translateBy(x: rect.minX, y: rect.maxY)
    context.scaleBy(x: 1, y: -1)
    context.draw(image, in: CGRect(origin: .zero, size: rect.size))
    context.restoreGState()
}

/// Limites dos pontos opacos; restos quase invisíveis do original não contam.
func visibleBounds(_ image: CGImage) -> CGRect {
    let bitmap = NSBitmapImageRep(cgImage: image)
    var bounds = CGRect.null
    for y in 0..<image.height {
        for x in 0..<image.width where (bitmap.colorAt(x: x, y: y)?.alphaComponent ?? 0) > 0.78 {
            bounds = bounds.union(CGRect(x: x, y: y, width: 1, height: 1))
        }
    }
    return bounds
}

/// A silhueta original recolorida, na posição final.
func figure(_ source: CGImage) -> CGImage {
    let bounds = visibleBounds(source)
    let scale = Layout.figure.height / bounds.height
    let rect = CGRect(x: Layout.figure.midX - bounds.midX * scale, y: Layout.figure.minY - bounds.minY * scale,
                      width: CGFloat(source.width) * scale, height: CGFloat(source.height) * scale)
    let context = makeContext()
    context.clip(to: Layout.figure.insetBy(dx: -4, dy: -4))
    drawUpright(source, in: rect, context)
    context.setBlendMode(.sourceIn)
    fill(context, from: Layout.figure.minY, to: Layout.figure.maxY, [(color(0xFFFFFF), 0), (color(0xFFFFFF), 0.55), (color(0xD9EAFF), 1)])
    return context.makeImage()!
}

let arguments = CommandLine.arguments
guard arguments.count == 3, let source = NSImage(contentsOfFile: arguments[1])?.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    print("Uso: gerar_icone.swift <silhueta.png> <saída.png>")
    exit(2)
}
let context = makeContext()
let plate = RoundedRectangle(cornerRadius: Layout.cornerRadius, style: .continuous).path(in: Layout.plate).cgPath
context.addPath(plate)
context.clip()
fill(context, from: Layout.plate.minY, to: Layout.plate.maxY, [(color(0x1FA2FF), 0), (color(0x007AFF), 0.6), (color(0x0062E8), 1)])
// Luz suave atrás da cabeça, para dar profundidade sem mudar a cor de base.
let glow = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: [color(0x7CCBFF, 0.38), color(0x7CCBFF, 0)] as CFArray, locations: [0, 1])!
context.drawRadialGradient(glow, startCenter: CGPoint(x: 500, y: 380), startRadius: 0, endCenter: CGPoint(x: 500, y: 380), endRadius: 430, options: [])
context.setShadow(offset: CGSize(width: 0, height: -10), blur: 22, color: color(0x003A9E, 0.35))
drawUpright(figure(source), in: CGRect(x: 0, y: 0, width: Layout.canvas, height: Layout.canvas), context)
let png = NSBitmapImageRep(cgImage: context.makeImage()!).representation(using: .png, properties: [:])!
try png.write(to: URL(filePath: arguments[2]))
