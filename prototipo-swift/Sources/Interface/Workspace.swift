import AppKit
import Nucleo
import Observation
import SwiftUI

/// Liga o caderno à janela: diálogos, editor de texto e ações dos menus.
@MainActor @Observable public final class Workspace {
    public let notebook: Notebook
    @ObservationIgnored public let dialogs = SheetDialogs()
    @ObservationIgnored let bodyEditor: BodyEditor
    var isCalendarShown = false

    public init(environment: AppEnvironment) {
        notebook = Notebook(environment: environment)
        bodyEditor = BodyEditor(editor: notebook.editor)
        notebook.dialogs = dialogs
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

    func showReleaseNotes() { run { [dialogs] _ in await dialogs.showReleaseNotes() } }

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

    /// Fecha a base antes de sair; falso se o usuário cancelar.
    public func prepareToQuit() async -> Bool {
        await dialogs.dismissInformation()
        return await notebook.perform { await $0.closeVault() } ?? false
    }
}
