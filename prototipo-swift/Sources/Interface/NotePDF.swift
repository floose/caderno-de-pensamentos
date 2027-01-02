import AppKit
import Nucleo

/// Desenha uma nota em páginas A4, com texto selecionável e as imagens no final.
@MainActor enum NotePDF {
    private static let page = CGSize(width: 595, height: 842)
    private static let margin: CGFloat = 72
    /// O texto é disposto com os tamanhos da tela e reduzido para caber bem no papel.
    private static let scale: CGFloat = 0.72
    private static let content = CGSize(width: (page.width - 2 * margin) / scale, height: (page.height - 2 * margin) / scale)
    private static let origin = CGPoint(x: margin / scale, y: margin / scale)
    private static let gap: CGFloat = 24
    private static let captionHeight: CGFloat = 24
    /// Cerca de 280 pontos por polegada na largura do texto.
    private static let maximumImageSide = 1_800

    /// Conteúdo de uma página, em coordenadas com a origem no alto.
    private struct Page {
        var glyphs: NSRange?
        var images: [(image: CGImage, name: String, frame: CGRect)] = []
    }

    static func render(_ note: PrintableNote, isJustified: Bool) throws -> Data {
        let storage = NSTextStorage(attributedString: text(note, isJustified: isJustified))
        let layout = NSLayoutManager()
        storage.addLayoutManager(layout)
        var (pages, bottom) = paginate(layout)
        try place(note.images, in: &pages, below: bottom)
        return try draw(pages, title: note.title, layout: layout)
    }

    private static func text(_ note: PrintableNote, isJustified: Bool) -> NSAttributedString {
        let result = NSMutableAttributedString(string: note.title + "\n", attributes: [
            .font: Typeface.titleFont, .foregroundColor: Palette.inkText, .paragraphStyle: titleStyle,
        ])
        result.append(PreviewStyle.attributed(note.segments, isJustified: isJustified))
        // Quebras no fim criariam uma página vazia.
        while result.length > 1, result.string.last?.isNewline == true {
            result.deleteCharacters(in: (result.string as NSString).rangeOfComposedCharacterSequence(at: result.length - 1))
        }
        return result
    }

    private static var titleStyle: NSParagraphStyle {
        let style = NSMutableParagraphStyle()
        style.paragraphSpacing = 20
        return style
    }

    /// Divide o texto em páginas e devolve onde ele termina na última.
    private static func paginate(_ layout: NSLayoutManager) -> ([Page], CGFloat) {
        var pages: [Page] = [], bottom: CGFloat = 0, done = 0
        repeat {
            let container = NSTextContainer(size: content)
            container.lineFragmentPadding = 0
            layout.addTextContainer(container)
            let glyphs = layout.glyphRange(for: container)
            guard glyphs.length > 0 else { break }
            pages.append(Page(glyphs: glyphs))
            bottom = layout.usedRect(for: container).maxY
            done = NSMaxRange(glyphs)
        } while done < layout.numberOfGlyphs
        return (pages.isEmpty ? [Page()] : pages, bottom)
    }

    /// Põe cada imagem com o nome abaixo, sem separá-los nem cortar a imagem entre páginas.
    private static func place(_ images: [PrintableNote.Picture], in pages: inout [Page], below bottom: CGFloat) throws {
        var y = bottom
        for picture in images {
            let image = try Images.preview(picture.data, maximumSide: maximumImageSide)
            let size = CGSize(width: image.width, height: image.height)
            // Capturas têm dois pixels por ponto; imagens pequenas não são ampliadas.
            let factor = min(0.5 / scale, content.width / size.width, (content.height - captionHeight) / size.height)
            let fitted = CGSize(width: size.width * factor, height: size.height * factor)
            var top = y > 0 ? y + gap : 0
            if top + fitted.height + captionHeight > content.height {
                pages.append(Page())
                top = 0
            }
            pages[pages.count - 1].images.append((image, picture.name, CGRect(origin: CGPoint(x: 0, y: top), size: fitted)))
            y = top + fitted.height + captionHeight
        }
    }

    private static func draw(_ pages: [Page], title: String, layout: NSLayoutManager) throws -> Data {
        let data = NSMutableData()
        var box = CGRect(origin: .zero, size: page)
        guard let consumer = CGDataConsumer(data: data),
              let context = CGContext(consumer: consumer, mediaBox: &box, [kCGPDFContextTitle: title] as CFDictionary) else { throw CocoaError(.fileWriteUnknown) }
        let previous = NSGraphicsContext.current
        defer { NSGraphicsContext.current = previous }
        // O papel é claro mesmo com o sistema no modo escuro.
        NSAppearance(named: .aqua)?.performAsCurrentDrawingAppearance {
            for (index, page) in pages.enumerated() {
                context.beginPDFPage(nil)
                context.translateBy(x: 0, y: Self.page.height)
                context.scaleBy(x: scale, y: -scale)
                NSGraphicsContext.current = NSGraphicsContext(cgContext: context, flipped: true)
                draw(page, layout: layout)
                if pages.count > 1 { drawNumber(index + 1) }
                context.endPDFPage()
            }
        }
        context.closePDF()
        return data as Data
    }

    private static func draw(_ page: Page, layout: NSLayoutManager) {
        if let glyphs = page.glyphs {
            layout.drawBackground(forGlyphRange: glyphs, at: origin)
            layout.drawGlyphs(forGlyphRange: glyphs, at: origin)
        }
        for item in page.images {
            let frame = item.frame.offsetBy(dx: origin.x, dy: origin.y)
            NSImage(cgImage: item.image, size: frame.size).draw(in: frame, from: .zero, operation: .sourceOver, fraction: 1, respectFlipped: true, hints: nil)
            let style = NSMutableParagraphStyle()
            style.lineBreakMode = .byTruncatingMiddle
            NSAttributedString(string: item.name, attributes: [.font: NSFont.systemFont(ofSize: 12), .foregroundColor: Palette.mutedText, .paragraphStyle: style])
                .draw(in: CGRect(x: frame.minX, y: frame.maxY + 5, width: content.width, height: 17))
        }
    }

    private static func drawNumber(_ number: Int) {
        let text = NSAttributedString(string: "\(number)", attributes: [.font: NSFont.systemFont(ofSize: 12), .foregroundColor: Palette.mutedText])
        text.draw(at: CGPoint(x: (page.width / scale - text.size().width) / 2, y: origin.y + content.height + 40))
    }
}
