import AppKit
import Nucleo
import Observation
import SwiftUI

/// Liga o caderno à janela: diálogos, editor de texto e ações dos menus.
@MainActor @Observable public final class Workspace {
    public let notebook: Notebook
    let letterStyle: LetterStyle
    @ObservationIgnored public let dialogs = SheetDialogs()
    @ObservationIgnored let bodyEditor: BodyEditor
    var isCalendarShown = false

    /// Nome da janela sem base aberta.
    static let untitledWindow = AppIdentity.name

    public init(environment: AppEnvironment, openVaults: OpenVaults, letterStyle: LetterStyle) {
        self.letterStyle = letterStyle
        notebook = Notebook(environment: environment, openVaults: openVaults)
        bodyEditor = BodyEditor(editor: notebook.editor)
        notebook.dialogs = dialogs
        notebook.renderPDF = { try NotePDF.render($0, isJustified: letterStyle.isJustified) }
        bodyEditor.onPasteImage = { [weak self] data in self?.run { await $0.pasteImage(data) } }
        bodyEditor.onEscape = { [weak self] in self?.run { await $0.escape() } }
    }

    /// Inicia uma ação do caderno; é ignorada se outra estiver em andamento.
    func run(_ action: @escaping @MainActor (Notebook) async -> Void) {
        Task { await notebook.perform(action) }
    }

    func pasteImageFromClipboard() {
        // Lê a área de transferência só depois do pedido explícito.
        let data = BodyEditor.clipboardImage()
        run { await $0.pasteImage(data) }
    }

    func showImage(_ id: String) {
        guard let image = notebook.editor.attachments.first(where: { $0.id == id }) else { return }
        run { [dialogs] _ in
            guard let preview = try? Images.preview(image.data, maximumSide: 2400) else {
                return await dialogs.alert("Imagem indisponível", "Não foi possível exibir a imagem anexada.")
            }
            await dialogs.showImage(preview, name: image.name)
        }
    }

    func showVersion() { run { [dialogs] _ in await dialogs.showVersion() } }
    func showAbout() { run { [dialogs] _ in await dialogs.showAbout() } }

    /// Seletor pesquisável de coleções (⌘K), que só altera o filtro.
    func switchCollection() {
        guard notebook.isOpen else { return }
        run { [dialogs] book in
            if book.writingMode != .normal { book.toggleExpanded() }
            let options = [CollectionOption(id: nil, label: "Todas as coleções")]
                + book.collectionOptions.map { CollectionOption(id: $0.id, label: $0.label) }
            if let chosen = await dialogs.chooseCollection(options, current: book.query.collectionID) {
                book.query.collectionID = chosen.id
            }
        }
    }

    /// Identifica a janela pela base no Dock, no menu Janela e no Mission Control.
    func nameWindow() { dialogs.window?.title = notebook.isOpen ? notebook.fileName : Self.untitledWindow }

    /// Resolve só o rascunho; falso se o usuário cancelar ou outra ação estiver em andamento.
    func resolveDraft() async -> Bool {
        await dialogs.dismissInformation()
        return await notebook.perform { await $0.resolveDraft() } ?? false
    }

    /// Fecha a base antes de fechar a janela; falso se o usuário cancelar.
    func prepareToClose() async -> Bool {
        await dialogs.dismissInformation()
        return await notebook.perform { await $0.closeVault() } ?? false
    }
}
