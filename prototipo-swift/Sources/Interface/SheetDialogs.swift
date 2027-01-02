import AppKit
import Nucleo
import SwiftUI
import UniformTypeIdentifiers

/// Mostra os diálogos como folhas presas à janela principal, uma por vez.
@MainActor public final class SheetDialogs: Dialogs {
    public weak var window: NSWindow?
    /// Fecha a folha apenas informativa que estiver aberta.
    private var closeInformation: (() -> Void)?

    public init() {}

    /// Apresenta `content` e espera a resposta; a folha fecha na primeira.
    func present<Answer, Content: View>(_ title: String, isInformation: Bool = false, dismissed: Answer,
                                        @ViewBuilder _ content: (_ answer: @escaping (Answer) -> Void) -> Content) async -> Answer {
        guard let window = topWindow else { return dismissed }
        let panel = SheetPanel(title: title)
        var result = dismissed
        let answer: (Answer) -> Void = { [weak window, weak panel] value in
            guard let window, let panel, panel.sheetParent != nil else { return }
            result = value
            window.endSheet(panel)
        }
        panel.show(content(answer))
        if isInformation { closeInformation = { answer(dismissed) } }
        await window.beginSheet(panel)
        closeInformation = nil
        panel.orderOut(nil)
        return result
    }

    /// Um alerta durante outra folha se prende a ela; na janela, ficaria na fila sem aparecer.
    private var topWindow: NSWindow? {
        var top = window
        while let sheet = top?.attachedSheet { top = sheet }
        return top
    }

    func dismissInformation() async {
        guard let closeInformation else { return }
        closeInformation()
        // A ação que abriu a folha termina no próximo ciclo.
        while self.closeInformation != nil { await Task.yield() }
        await Task.yield()
    }

    public func alert(_ title: String, _ message: String) async {
        await present(title, dismissed: ()) { answer in
            DialogFrame(title: title, message: message) {
                Button("Entendi") { answer(()) }.buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
            }.closesOnEscape { answer(()) }
        }
    }

    public func confirm(_ title: String, _ message: String, action: String, cancelByDefault: Bool) async -> Bool {
        await present(title, dismissed: false) { answer in
            DialogFrame(title: title, message: message) {
                Button("Cancelar") { answer(false) }.buttonStyle(CadernoButtonStyle(prominent: cancelByDefault))
                    .keyboardShortcut(cancelByDefault ? .defaultAction : .cancelAction)
                Button(action) { answer(true) }.buttonStyle(CadernoButtonStyle(prominent: !cancelByDefault))
                    .keyboardShortcut(cancelByDefault ? nil : .defaultAction)
            }.closesOnEscape { answer(false) }
        }
    }

    public func password(_ title: String, _ message: String, action: String) async -> String? {
        await present(title, dismissed: nil) { PasswordDialog(title: title, message: message, action: action, answer: $0) }
    }

    public func text(_ title: String, _ message: String, action: String, initial: String) async -> String? {
        await present(title, dismissed: nil) { TextDialog(title: title, message: message, action: action, text: initial, answer: $0) }
    }

    public func unsavedChanges() async -> UnsavedChoice {
        await present("Alterações não salvas", dismissed: .cancel) { answer in
            DialogFrame(title: "Este rascunho tem alterações.",
                        message: "Salve antes de continuar ou descarte o que ainda não foi salvo.") {
                Button("Cancelar  Esc") { answer(.cancel) }.buttonStyle(CadernoButtonStyle()).keyboardShortcut(.cancelAction)
                Button("Descartar  ⌘⌫") { answer(.discard) }.buttonStyle(CadernoButtonStyle()).keyboardShortcut(.delete)
                Button("Salvar  ⌘S") { answer(.save) }.buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
            }.background { Button("") { answer(.save) }.keyboardShortcut("s").hidden() }
        }
    }

    public func changePassword(_ attempt: @escaping @MainActor (String, String) async -> String?) async -> Bool {
        await present("Alterar senha", dismissed: false) { PasswordChangeDialog(attempt: attempt, answer: $0) }
    }

    func chooseCollection(_ options: [CollectionOption], current: String?) async -> CollectionOption? {
        await present("Filtrar por coleção", dismissed: nil) { CollectionSwitcher(options: options, current: current, answer: $0) }
    }

    func showVersion() async {
        if await present("Versão", isInformation: true, dismissed: false, { VersionDialog(answer: $0) }) { await showAbout() }
    }

    func showAbout() async {
        await present("Sobre o Caderno", isInformation: true, dismissed: ()) { answer in AboutDialog { answer(()) } }
    }

    func showImages(_ gallery: ImageGallery) async {
        let limit = window?.contentLayoutRect.insetBy(dx: 60, dy: 60).size ?? NSSize(width: 800, height: 600)
        await present("Imagens da nota", isInformation: true, dismissed: ()) { answer in
            ImageDialog(gallery: gallery, limit: limit) { answer(()) }
        }
    }

    /// Uma única janela do macOS escolhe ou cria o arquivo e concede o acesso a ele.
    public func file(_ request: FileRequest) async -> URL? {
        guard let window else { return nil }
        let panel = request.mode == .open ? NSOpenPanel() : NSSavePanel()
        panel.message = request.title
        panel.directoryURL = request.folder
        panel.allowedContentTypes = switch request.kind {
        case .vault: [UTType(filenameExtension: "cpv") ?? .data]
        case .markdown: [UTType(filenameExtension: "md") ?? .plainText]
        case .pdf: [.pdf]
        case .image: [.png, .jpeg, .gif, .webP]
        }
        panel.allowsOtherFileTypes = false
        panel.isExtensionHidden = false
        if request.mode == .save { panel.nameFieldStringValue = request.name }
        guard await panel.beginSheetModal(for: window) == .OK else { return nil }
        return panel.url
    }
}

/// Painel sem barra de título que ainda recebe o teclado.
final class SheetPanel: NSPanel {
    convenience init(title: String) {
        self.init(contentRect: .zero, styleMask: [.titled, .fullSizeContentView], backing: .buffered, defer: true)
        self.title = title
        titleVisibility = .hidden
        titlebarAppearsTransparent = true
    }

    func show(_ content: some View) {
        contentViewController = NSHostingController(rootView: content.ignoresSafeArea().foregroundStyle(Palette.ink)
            .background(Palette.window).tint(Palette.accent))
    }

    override var canBecomeKey: Bool { true }
}
