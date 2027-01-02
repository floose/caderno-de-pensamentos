import AppKit
import Nucleo
import SwiftUI

/// Campo de texto da nota. É o mesmo objeto em todos os modos de tela, para manter
/// cursor, rolagem e desfazer ao salvar, expandir ou entrar no Modo Carta.
@MainActor final class BodyEditor: NSObject, NSTextViewDelegate {
    let scrollView = NSScrollView()
    let textView = NoteTextView(frame: .zero)
    var onPasteImage: ((Data) -> Void)?
    var onEscape: (() -> Void)?
    private let editor: NoteEditor
    private var revision = -1
    private var isJustified = false

    init(editor: NoteEditor) {
        self.editor = editor
        super.init()
        configureText()
        scrollView.documentView = textView
        scrollView.hasVerticalScroller = true
        scrollView.autohidesScrollers = true
        scrollView.drawsBackground = false
        scrollView.automaticallyAdjustsContentInsets = false
        textView.delegate = self
        // Desfazer e refazer nem sempre avisam o delegado; sem isto, o rascunho ficaria desatualizado.
        for name in [Notification.Name.NSUndoManagerDidUndoChange, .NSUndoManagerDidRedoChange] {
            NotificationCenter.default.addObserver(self, selector: #selector(undoDidChange), name: name, object: undo)
        }
        textView.owner = self
    }

    private func configureText() {
        textView.isRichText = false
        textView.allowsUndo = true
        textView.drawsBackground = false
        textView.font = Typeface.serif(16.5)
        textView.textColor = Palette.inkText
        textView.insertionPointColor = Palette.accentText
        applyParagraphStyle()
        textView.textContainerInset = NSSize(width: 0, height: 4)
        textView.textContainer?.lineFragmentPadding = 0
        textView.isVerticallyResizable = true
        textView.autoresizingMask = [.width]
        textView.maxSize = NSSize(width: CGFloat.greatestFiniteMagnitude, height: .greatestFiniteMagnitude)
        textView.textContainer?.widthTracksTextView = true
        // O Markdown precisa dos caracteres exatos que foram digitados.
        textView.isAutomaticQuoteSubstitutionEnabled = false
        textView.isAutomaticDashSubstitutionEnabled = false
        textView.isAutomaticTextReplacementEnabled = false
        textView.isAutomaticSpellingCorrectionEnabled = false
        textView.isAutomaticLinkDetectionEnabled = false
        textView.setAccessibilityLabel("Texto da nota")
    }

    /// Alinha o texto sem mudar conteúdo, cursor, rascunho nem desfazer.
    func justify(_ isJustified: Bool) {
        guard self.isJustified != isJustified else { return }
        self.isJustified = isJustified
        applyParagraphStyle()
        if isFocused { textView.scrollRangeToVisible(textView.selectedRange()) }
    }

    private func applyParagraphStyle() {
        let paragraph = NSMutableParagraphStyle()
        paragraph.lineHeightMultiple = 1.3
        paragraph.justify(isJustified)
        textView.defaultParagraphStyle = paragraph
        textView.typingAttributes[.paragraphStyle] = paragraph
        guard let storage = textView.textStorage else { return }
        storage.addAttribute(.paragraphStyle, value: paragraph, range: NSRange(location: 0, length: storage.length))
    }

    /// Recarrega só quando outro conteúdo entrou no editor.
    func synchronize() {
        guard revision != editor.revision else { return }
        revision = editor.revision
        textView.string = editor.body
        applyParagraphStyle()
        textView.breakUndoCoalescing()
        undo.removeAllActions()
        textView.setSelectedRange(NSRange(location: 0, length: 0))
        textView.scroll(.zero)
    }

    /// Desfazer próprio: o da janela misturaria título, busca e notas anteriores.
    private let undo = UndoManager()
    func undoManager(for view: NSTextView) -> UndoManager? { undo }

    func textDidChange(_ notification: Notification) { editor.body = textView.string }

    /// O trecho restaurado volta com o alinhamento que tinha quando foi apagado.
    @objc private func undoDidChange() {
        editor.body = textView.string
        applyParagraphStyle()
    }

    func focus() { textView.window?.makeFirstResponder(textView) }

    var isFocused: Bool { textView.window?.firstResponder === textView }

    /// Aplica ou retira o marcador em uma única ação de desfazer.
    func toggleEmphasis(_ marker: String) {
        guard !editor.isPreviewing,
              let edit = Emphasis.toggle(marker, in: textView.string as NSString, selection: textView.selectedRange()),
              textView.shouldChangeText(in: edit.range, replacementString: edit.replacement) else { return }
        textView.breakUndoCoalescing()
        textView.replaceCharacters(in: edit.range, with: edit.replacement)
        textView.didChangeText()
        textView.breakUndoCoalescing()
        textView.setSelectedRange(edit.selection)
        textView.scrollRangeToVisible(edit.selection)
        focus()
    }

    /// PNG ou TIFF copiado; nil se não houver imagem.
    static func clipboardImage(_ board: NSPasteboard = .general) -> Data? {
        board.data(forType: .png) ?? board.data(forType: .tiff)
    }

    /// Texto copiado, sem formatação; nil se não houver.
    private static func clipboardText(_ board: NSPasteboard) -> String? {
        let text = board.string(forType: .string) ?? board.data(forType: .markdown).flatMap { String(data: $0, encoding: .utf8) }
            ?? board.data(forType: .rtf).flatMap { NSAttributedString(rtf: $0, documentAttributes: nil)?.string }
        return text.flatMap { $0.isEmpty ? nil : $0 }
    }

    /// Cola o texto ou anexa a imagem. Com os dois na cópia, vale o texto, pois a imagem costuma ser só
    /// um retrato dele; a exceção é o endereço que o navegador junta ao copiar uma imagem.
    func paste(from board: NSPasteboard) {
        let image = Self.clipboardImage(board), text = Self.clipboardText(board)
        if let image, text.map(Self.isWebAddress) ?? true { onPasteImage?(image); return }
        guard let text else { return NSSound.beep() }
        textView.breakUndoCoalescing()
        textView.insertText(text, replacementRange: textView.selectedRange())
        textView.breakUndoCoalescing()
        textView.scrollRangeToVisible(textView.selectedRange())
    }

    private static func isWebAddress(_ text: String) -> Bool {
        !text.contains(where: \.isWhitespace) && ["http", "https"].contains(URL(string: text)?.scheme?.lowercased())
    }
}

private extension NSPasteboard.PasteboardType {
    static let markdown = NSPasteboard.PasteboardType("net.daringfireball.markdown")
}

final class NoteTextView: NSTextView {
    weak var owner: BodyEditor?

    // `pasteAsPlainText` do sistema não cola nada quando `readablePasteboardTypes` é redefinido.
    override func paste(_ sender: Any?) { owner?.paste(from: .general) }
    override func pasteAsPlainText(_ sender: Any?) { paste(sender) }

    // Sem isto, o menu Colar fica inativo quando só há imagem copiada.
    override var readablePasteboardTypes: [NSPasteboard.PasteboardType] { [.string, .markdown, .rtf, .png, .tiff] }

    /// Arrastar insere só texto; arquivos entram pela área de imagens.
    override var acceptableDragTypes: [NSPasteboard.PasteboardType] { [.string] }

    override func cancelOperation(_ sender: Any?) { owner?.onEscape?() }
}

struct BodyEditorView: NSViewRepresentable {
    let bodyEditor: BodyEditor
    /// Lida aqui para o SwiftUI atualizar o campo quando outra nota é carregada.
    let revision: Int
    let isJustified: Bool

    func makeNSView(context: Context) -> NSScrollView { bodyEditor.scrollView }
    func updateNSView(_ view: NSScrollView, context: Context) {
        bodyEditor.synchronize()
        bodyEditor.justify(isJustified)
    }
}

/// Texto formatado somente para leitura, sem ações ao clicar.
struct PreviewTextView: NSViewRepresentable {
    let source: String
    var isJustified = false
    var onEscape: () -> Void = {}

    final class ReadOnlyTextView: NSTextView {
        var onEscape: () -> Void = {}
        override func cancelOperation(_ sender: Any?) { onEscape() }
    }

    func makeNSView(context: Context) -> NSScrollView {
        let text = ReadOnlyTextView(frame: .zero)
        text.isEditable = false
        text.drawsBackground = false
        text.autoresizingMask = [.width]
        text.isVerticallyResizable = true
        text.textContainer?.widthTracksTextView = true
        text.textContainer?.lineFragmentPadding = 0
        text.textContainerInset = NSSize(width: 0, height: 4)
        text.setAccessibilityLabel("Visualização da nota")
        let scroll = NSScrollView()
        scroll.documentView = text
        scroll.hasVerticalScroller = true
        scroll.autohidesScrollers = true
        scroll.drawsBackground = false
        return scroll
    }

    func updateNSView(_ scroll: NSScrollView, context: Context) {
        guard let text = scroll.documentView as? ReadOnlyTextView else { return }
        text.onEscape = onEscape
        guard context.coordinator.source != source || context.coordinator.isJustified != isJustified else { return }
        context.coordinator.source = source
        context.coordinator.isJustified = isJustified
        text.textStorage?.setAttributedString(PreviewStyle.attributed(MarkdownPreview.render(source), isJustified: isJustified))
    }

    final class Coordinator { var source: String?; var isJustified = false }
    func makeCoordinator() -> Coordinator { Coordinator() }
}

private extension NSMutableParagraphStyle {
    /// Justifica com hífens só na tela; sem eles, sobram espaços largos entre as palavras.
    func justify(_ isJustified: Bool) {
        alignment = isJustified ? .justified : .natural
        usesDefaultHyphenation = isJustified
    }
}

/// Aparência dos estilos do Markdown.
enum PreviewStyle {
    static func attributed(_ segments: [PreviewSegment], isJustified: Bool = false) -> NSAttributedString {
        let result = NSMutableAttributedString()
        for segment in segments {
            result.append(NSAttributedString(string: segment.text, attributes: attributes(segment.styles, isJustified: isJustified && canJustify(segment))))
        }
        return result
    }

    /// Títulos e blocos de código ficam à esquerda; código no meio da frase acompanha o parágrafo.
    private static func canJustify(_ segment: PreviewSegment) -> Bool {
        !segment.styles.contains { if case .heading = $0 { true } else { $0 == .code && segment.text.contains("\n") } }
    }

    private static func attributes(_ styles: Set<PreviewSegment.Style>, isJustified: Bool) -> [NSAttributedString.Key: Any] {
        let paragraph = NSMutableParagraphStyle()
        paragraph.lineHeightMultiple = 1.25
        paragraph.paragraphSpacing = 7
        paragraph.justify(isJustified)
        var size = 16.5, color = Palette.inkText
        var isBold = styles.contains(.bold)
        var result: [NSAttributedString.Key: Any] = [:]
        for style in styles {
            switch style {
            case .heading(let level): size = [26, 22, 19.5, 18, 17, 16.5][min(max(level, 1), 6) - 1]; isBold = true
            case .quote: color = Palette.mutedText; paragraph.firstLineHeadIndent = 18; paragraph.headIndent = 18
            case .link: color = Palette.accentText
            case .bullet: color = Palette.accentText; paragraph.headIndent = 14
            case .rule, .notice: color = Palette.mutedText
            case .strike: result[.strikethroughStyle] = NSUnderlineStyle.single.rawValue
            case .bold, .italic, .code: break
            }
        }
        if styles.contains(.link) { result[.underlineStyle] = NSUnderlineStyle.single.rawValue }
        var font = Typeface.serif(size, isBold ? .bold : .regular)
        if styles.contains(.code) {
            font = .monospacedSystemFont(ofSize: size - 2.5, weight: isBold ? .bold : .regular)
            result[.backgroundColor] = Palette.codeText
        }
        if styles.contains(.italic) || styles.contains(.quote) {
            font = NSFontManager.shared.convert(font, toHaveTrait: .italicFontMask)
        }
        result[.font] = font
        result[.foregroundColor] = color
        result[.paragraphStyle] = paragraph
        return result
    }
}
