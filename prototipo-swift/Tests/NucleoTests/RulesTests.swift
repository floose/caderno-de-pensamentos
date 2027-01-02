import Cofre
import Foundation
import ImageIO
@testable import Nucleo
import Testing

@Suite struct TextTests {
    @Test(arguments: [("", 0), ("guarda-chuva d'água 42", 3), ("e\u{301} só_um -- a-", 4), ("**negrito** e `código`", 3)])
    func countsWords(_ text: String, _ count: Int) { #expect(NoteText.wordCount(text) == count) }

    @Test func formatsImageSizes() {
        #expect([1, 499, 1_500, 2_554_000].map(NoteText.imageSize) == ["1 kB", "1 kB", "2 kB", "2.554 kB"])
    }

    @Test(arguments: [
        (0, "Menos de 1 MB"), (999_999, "Menos de 1 MB"), (1_000_000, "1 de 100 MB"), (12_990_000, "12 de 100 MB"),
        (99_999_999, "99 de 100 MB"), (100_000_000, "100 de 100 MB"),
    ]) func describesUsage(bytes: Int, label: String) { #expect(VaultUsage(bytes: bytes).label == label) }

    @Test func explainsUsageAndWarnsNearTheLimit() {
        #expect(VaultUsage(bytes: 12_990_000).detail == "Textos e imagens salvos: 12,9 MB. O limite de cada base é 100 MB.")
        #expect(VaultUsage(bytes: 340_000).detail.contains("340 kB"))
        #expect(!VaultUsage(bytes: 89_999_999).isNearLimit && VaultUsage(bytes: 90_000_000).isNearLimit)
    }

    @Test func parsesTags() { #expect(NoteText.parseTags(" #a, b ,, ##c d, a") == ["a", "b", "c d"]) }

    @Test func togglesEmphasis() {
        func apply(_ marker: String, _ text: String, _ location: Int, _ length: Int) -> String? {
            Emphasis.toggle(marker, in: text as NSString, selection: NSRange(location: location, length: length)).map {
                (text as NSString).replacingCharacters(in: $0.range, with: $0.replacement) + "|\($0.selection.location),\($0.selection.length)"
            }
        }
        #expect(apply("**", "um dois", 2, 5) == "um **dois**|5,4")
        #expect(apply("**", "um **dois**", 5, 4) == "um dois|3,4")
        #expect(apply("*", "**dois**", 2, 4) == "***dois***|3,4")
        #expect(apply("*", "***dois***", 3, 4) == "**dois**|2,4")
        #expect(apply("**", "", 0, 0) == "****|2,0")
        #expect(apply("**", "****", 2, 0) == "|0,0")
        #expect(apply("*", "   ", 0, 3) == nil)
    }

    @Test func sanitizesExportNames() {
        #expect(NoteExport.safeStem("Ação: a/b  ..") == "Ação- a-b")
        #expect(NoteExport.safeStem("///") == "-")
        #expect(NoteExport.safeStem(" . ") == "nota-sem-titulo")
    }

    @Test func releaseNotesHideTechnicalDetails() {
        let text = "# Novidades\n\n## 1.4.7 — hoje\n\n- Novo.\n\n### Detalhes técnicos\n\nhash\n\n## 1.4.6\n\n- Antes.\n"
        #expect(ReleaseNotes.publicNotes(text, version: "1.4.7") == "## 1.4.7 — hoje\n\n- Novo.\n\n## 1.4.6\n\n- Antes.\n")
        #expect(ReleaseNotes.publicNotes(text, version: "1.4.8") == nil)
    }

    @Test func changelogStartsWithThisVersion() throws {
        let file = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "../../CHANGELOG.md").standardizedFileURL
        #expect(ReleaseNotes.publicNotes(try String(contentsOf: file, encoding: .utf8), version: AppIdentity.version) != nil)
    }
}

@Suite struct PreviewTests {
    private func text(_ source: String) -> String { MarkdownPreview.render(source).map(\.text).joined() }
    private func styles(_ source: String, _ piece: String) -> Set<PreviewSegment.Style>? {
        MarkdownPreview.render(source).first { $0.text.contains(piece) }?.styles
    }

    @Test func stylesMarkdown() {
        #expect(styles("# Um", "Um") == [.heading(1)])
        #expect(styles("a **b *c***", "c") == [.bold, .italic])
        #expect(styles("> citação", "citação") == [.quote])
        #expect(styles("[texto](https://example.com)", "texto") == [.link])
        #expect(text("um\ndois\n\ntrês") == "um\ndois\ntrês")
        #expect(text("- a\n- b\n\n1. c") == "• a\n• b\n1. c")
        #expect(text("|a|b|\n|-|-|\n|1|2|") == "a\tb\n1\t2")
    }

    @Test func keepsFormulasLiteral() {
        #expect(text("antes $a_b*c*$ depois") == "antes $a_b*c*$ depois")
        #expect(text("$$\nx_1 * y_1\n$$\n\nfim") == "$$\nx_1 * y_1\n$$\nfim")
        #expect(text("`$a$` e custa \\$5") == "$a$ e custa $5")
        #expect(text("```\n$x$\n```") == "$x$\n")
    }

    @Test func neverRunsNorShowsActiveHTML() {
        #expect(text("a <script>alert(1)</script> b") == "a  b")
        #expect(!text("<script>\nalert(1)\n</script>\n\nfim").contains("alert"))
        #expect(styles("<b>forte</b>", "forte") == [.bold])
        #expect(text("![foto](file:///etc/passwd)") == "[imagem: foto]")
    }

    @Test func limitsLargeText() {
        #expect(MarkdownPreview.render(String(repeating: "a", count: 1_048_577))[0].styles == [.notice])
    }
}

@Suite struct ImageTests {
    private let pixel = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "../../../tests/fixtures/pixel.png")

    @Test func keepsOriginalBytesAndRejectsOthers() throws {
        let image = try Images.load(pixel)
        #expect(try image.data == Data(contentsOf: pixel) && image.mediaType == "image/png" && image.name == "pixel.png")
        #expect(throws: (any Error).self) { try Images.load(URL(filePath: #filePath)) }
        #expect(throws: (any Error).self) { try Images.fromClipboard(image.data.prefix(image.data.count / 2)) }
        #expect(try Images.fromClipboard(image.data).name == "imagem-colada.png")
    }

    /// Aplicativos de captura costumam copiar TIFF sem compressão, maior que o limite do cofre.
    @Test func acceptsLargeUncompressedScreenshots() throws {
        let context = try #require(CGContext(data: nil, width: 2400, height: 1500, bitsPerComponent: 8, bytesPerRow: 0,
                                             space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue))
        context.fill(CGRect(x: 0, y: 0, width: 1200, height: 750))
        let tiff = NSMutableData()
        let writer = try #require(CGImageDestinationCreateWithData(tiff, "public.tiff" as CFString, 1, nil))
        CGImageDestinationAddImage(writer, try #require(context.makeImage()), nil)
        #expect(CGImageDestinationFinalize(writer) && tiff.length > Images.maximumBytes)
        let pasted = try Images.fromClipboard(tiff as Data)
        let image = try Images.preview(pasted.data, maximumSide: 8_000)
        #expect(pasted.mediaType == "image/png" && image.width == 2400 && image.height == 1500)
    }

    @Test func renamesKeepingFormat() throws {
        let image = Attachment(id: "i", name: "Foto.JPEG", mediaType: "image/jpeg", data: Data())
        #expect(try Images.rename(image, to: " nova ").name == "nova.JPEG")
        #expect(try Images.rename(image, to: "nova.jpg").name == "nova.JPEG")
        for name in ["", "a/b", "a.png", ".jpg", "a\u{7}", String(repeating: "x", count: 252)] {
            #expect(throws: (any Error).self) { try Images.rename(image, to: name) }
        }
    }

    /// A folha é dimensionada por `size`; se divergir da imagem exibida, uma foto girada seria cortada.
    @Test(arguments: [1, 3, 6, 8]) func tamanhoSegueAOrientacao(orientation: Int) throws {
        let context = try #require(CGContext(data: nil, width: 60, height: 20, bitsPerComponent: 8, bytesPerRow: 0,
                                             space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue))
        let photo = NSMutableData()
        let writer = try #require(CGImageDestinationCreateWithData(photo, "public.jpeg" as CFString, 1, nil))
        CGImageDestinationAddImage(writer, try #require(context.makeImage()), [kCGImagePropertyOrientation: orientation] as CFDictionary)
        #expect(CGImageDestinationFinalize(writer))
        let shown = try Images.preview(photo as Data, maximumSide: 100)
        #expect(try Images.size(photo as Data) == CGSize(width: shown.width, height: shown.height))
    }
}
