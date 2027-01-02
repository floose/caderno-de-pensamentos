import AppKit
import Cofre
import Foundation
@testable import Nucleo

/// Base inventada para os ensaios; nunca usa arquivos do usuário.
enum Synthetic {
    static let password = "senha sintética"

    static func folder() throws -> URL {
        let path = realpath(NSTemporaryDirectory(), nil)!
        defer { free(path) }
        let folder = URL(filePath: String(cString: path)).appending(path: "caderno-ensaio-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
        return folder
    }

    private static let texts: [(title: String, body: String, collection: Int, tags: [String], images: Int)] = [
        ("A atenção como escolha", """
        Prestar atenção é decidir o que fica de fora. Talvez a **memória** comece aí: não no que guardamos, mas no que recusamos ver duas vezes.

        > Uma hipótese fica mais clara quando registramos também as dúvidas.

        Se for assim, um caderno não serve para lembrar de tudo. Serve para *escolher*, com calma, o que merece voltar.

        - reler o começo
        - cortar metade

        A energia aparece como $E = mc^2$, sem formatação.
        """, 0, ["atenção", "memória"], 2),
        ("Caderno de leituras de janeiro", "Três livros abertos ao mesmo tempo, e um fio comum entre eles que ainda não sei nomear.", 1, ["memória"], 0),
        ("Sobre escrever à mão", "A lentidão da mão obriga a frase a existir antes de ser corrigida.", 0, [], 1),
        ("Método: uma ideia por nota", "Notas pequenas se ligam melhor. A ligação importa mais que o arquivo.", 2, ["método"], 0),
        ("Perguntas em aberto", "O que muda quando ninguém vai ler? Para quem se escreve um diário?", 3, [], 0),
        ("Passeio de domingo", "Luz baixa, folhas no chão, nenhuma pressa de chegar.", 3, [], 4),
    ]

    static func snapshot() -> Snapshot {
        var document = Document(collections: ["Filosofia", "Leituras", "Projetos", "Cotidiano"].map { NoteCollection(id: $0, name: $0) })
        var attachments: [Attachment] = []
        for (index, text) in texts.enumerated() {
            let date = UTCDate.format(Date().addingTimeInterval(-Double(index) * 90_000))
            let images = (0..<text.images).map { number in
                Attachment(id: "imagem-\(index)-\(number)", name: number == 1 ? "captura-de-tela-com-nome-muito-longo.png" : "esquema.png",
                           mediaType: "image/png", data: drawing())
            }
            attachments += images
            document.attachments += images.map { AttachmentDescriptor(id: $0.id, entryID: "nota-\(index)", filename: $0.name, mediaType: $0.mediaType) }
            document.entries.append(Entry(
                id: "nota-\(index)", title: text.title, body: text.body, collectionID: document.collections[text.collection].id, tags: text.tags,
                createdAt: date, updatedAt: date, publishedAt: nil, favorite: index % 3 == 0, attachments: images.map(\.id)
            ))
        }
        return Snapshot(document: document, attachments: attachments)
    }

    /// Nota com estilos variados, duas páginas de texto e imagens de proporções diferentes.
    static func printable() -> PrintableNote {
        let body = "## Começo\n\n" + texts[0].body + "\n\n```\nlet x = 1\n```\n\n"
            + Array(repeating: texts[0].body.components(separatedBy: "\n")[0] + " Uma responsabilidade extraordinariamente silenciosa.", count: 9).joined(separator: "\n\n")
        let sizes = [(1822, 1000), (500, 1900), (120, 80)]
        let images = sizes.map { width, height in
            PrintableNote.Picture(name: "recorte \(width)x\(height).png",
                                  data: NSBitmapImageRep(cgImage: picture(width: width, height: height)).representation(using: .png, properties: [:])!)
        }
        return PrintableNote(title: "A atenção como escolha", segments: MarkdownPreview.render(body), images: images)
    }

    /// Recorte com borda e diagonal, que denunciam qualquer corte.
    static func attachment(_ name: String, width: Int, height: Int) -> Attachment {
        let data = NSBitmapImageRep(cgImage: picture(width: width, height: height)).representation(using: .png, properties: [:])!
        return Attachment(id: name, name: name, mediaType: "image/png", data: data)
    }

    static func picture(width: Int, height: Int) -> CGImage {
        let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0,
                                space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        let area = CGRect(x: 0, y: 0, width: width, height: height)
        context.setFillColor(.white)
        context.fill(area)
        context.setStrokeColor(NSColor.systemRed.cgColor)
        context.setLineWidth(8)
        context.stroke(area.insetBy(dx: 4, dy: 4))
        context.strokeLineSegments(between: [.zero, CGPoint(x: width, y: height)])
        return context.makeImage()!
    }

    static func drawing() -> Data {
        let image = NSImage(size: NSSize(width: 640, height: 360), flipped: true) { rect in
            NSColor(srgbRed: 0.95, green: 0.94, blue: 0.91, alpha: 1).setFill(); rect.fill()
            NSColor(srgbRed: 0.49, green: 0.60, blue: 0.53, alpha: 1).setFill(); NSRect(x: 40, y: 40, width: 260, height: 44).fill()
            NSColor.lightGray.setFill()
            for row in 0..<5 { NSRect(x: 40, y: 120 + row * 42, width: 540 - row * 50, height: 16).fill() }
            return true
        }
        return NSBitmapImageRep(data: image.tiffRepresentation!)!.representation(using: .png, properties: [:])!
    }
}
