import Cofre
import Foundation
@testable import Nucleo
import Observation
import Testing

/// Responde às perguntas dos fluxos na ordem preparada e registra os alertas.
@MainActor private final class Script: Dialogs {
    var alerts: [String] = []
    var passwords: [String?] = []
    var texts: [String?] = []
    var files: [URL?] = []
    var suggestedNames: [String] = []
    var choices: [UnsavedChoice] = []
    var confirms = true

    func alert(_ title: String, _ message: String) async { alerts.append(title) }
    func confirm(_ title: String, _ message: String, action: String, cancelByDefault: Bool) async -> Bool { confirms }
    func password(_ title: String, _ message: String, action: String) async -> String? { passwords.removeFirst() }
    func text(_ title: String, _ message: String, action: String, initial: String) async -> String? { texts.removeFirst() }
    func unsavedChanges() async -> UnsavedChoice { choices.removeFirst() }
    func file(_ request: FileRequest) async -> URL? {
        suggestedNames.append(request.name)
        return files.removeFirst()
    }
    func changePassword(_ attempt: @escaping @MainActor (String, String) async -> String?) async -> Bool {
        await attempt(passwords.removeFirst()!, passwords.removeFirst()!) == nil
    }
}

@MainActor @Suite final class FlowTests {
    private let folder: URL
    private let script = Script()
    private let notebook: Notebook
    private let openVaults = OpenVaults()
    private var file: URL { folder.appending(path: "base.cpv") }
    private let pixel = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "../../../tests/fixtures/pixel.png").standardizedFileURL

    init() throws {
        let temporary = AppEnvironment.resolved(URL(filePath: NSTemporaryDirectory()))!
        folder = temporary.appending(path: "nucleo-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
        notebook = Notebook(environment: AppEnvironment(
            initialFolder: folder, testProfile: folder, preferencesFolder: folder.appending(path: "config")
        ), openVaults: openVaults)
        notebook.dialogs = script
    }

    deinit { try? FileManager.default.removeItem(at: folder) }

    private func create() async {
        script.files = [file]
        script.passwords = ["senha", "senha"]
        await notebook.createVault()
    }

    private func write(_ title: String, _ body: String = "", tags: String = "") async {
        await notebook.newNote()
        notebook.editor.title = title
        notebook.editor.body = body
        notebook.editor.tagsText = tags
        #expect(await notebook.saveNote())
    }

    private func reopen() async {
        #expect(await notebook.closeVault())
        script.passwords = ["senha"]
        await notebook.restoreLastVault()
    }

    @Test func createsSavesClosesAndReopens() async throws {
        await create()
        await write("Primeira", "texto", tags: "#a, #b")
        #expect(!notebook.editor.isDirty && notebook.editor.tagsText == "#a, #b")
        await reopen()
        #expect(notebook.editor.title == "Primeira" && notebook.editor.body == "texto" && script.alerts.isEmpty)
    }

    @Test func refusesVaultOpenInAnotherWindow() async throws {
        await create()
        await write("Primeira")
        let other = Notebook(environment: notebook.environment, openVaults: openVaults), answers = Script()
        other.dialogs = answers
        let link = folder.appending(path: "atalho.cpv")
        try FileManager.default.linkItem(at: file, to: link)
        // Sem senhas preparadas: pedir uma derrubaria o teste.
        answers.files = [file, link]
        await other.chooseVault()
        await other.chooseVault()
        #expect(answers.alerts == ["Esta base já está aberta", "Esta base já está aberta"] && !other.isOpen && notebook.isOpen)
        #expect(await notebook.closeVault())
        answers.files = [file]
        answers.passwords = ["senha"]
        await other.chooseVault()
        #expect(other.isOpen && other.editor.title == "Primeira")
        #expect(await other.closeVault())
    }

    @Test func refusesBadPasswordsAndFilesOutsideProfile() async {
        script.files = [file]
        script.passwords = ["senha", "outra"]
        await notebook.createVault()
        script.files = [URL(filePath: "/Users/Shared/base.cpv")]
        await notebook.createVault()
        #expect(script.alerts == ["Não foi possível criar", "Arquivo fora da pasta de teste"] && !notebook.isOpen)
        await create()
        #expect(await notebook.closeVault())
        script.passwords = ["errada"]
        await notebook.restoreLastVault()
        #expect(script.alerts.last == "Não foi possível abrir a base" && !notebook.isOpen)
    }

    @Test func savingKeepsWritingModeAndEditorContent() async {
        await create()
        await write("Nota", "um")
        notebook.toggleLetter()
        let revision = notebook.editor.revision
        notebook.editor.body = "um dois"
        #expect(notebook.editor.isDirty)
        #expect(await notebook.saveNote())
        #expect(notebook.writingMode == .letter && notebook.editor.revision == revision && !notebook.editor.isDirty)
        await notebook.escape()
        #expect(notebook.writingMode == .normal)
    }

    @Test func untitledNoteIsNotSavedAndLeavesExpandedMode() async {
        await create()
        notebook.editor.body = "rascunho"
        notebook.toggleExpanded()
        #expect(await notebook.saveNote() == false)
        #expect(script.alerts == ["Título necessário"] && notebook.writingMode == .normal)
        #expect(notebook.focusRequest?.target == .title && notebook.editor.body == "rascunho")
    }

    @Test func draftIsNeverLostSilently() async {
        await create()
        await write("A")
        await write("B")
        let first = notebook.document!.entries[0].id, second = notebook.editor.entryID
        notebook.editor.body = "mudou"
        script.choices = [.cancel]
        await notebook.selectNote(first)
        #expect(notebook.editor.entryID == second && notebook.editor.body == "mudou")
        script.choices = [.save]
        await notebook.selectNote(first)
        #expect(notebook.editor.entryID == first && notebook.document!.entries[1].body == "mudou")
        notebook.editor.title = "A2"
        script.choices = [.discard]
        #expect(await notebook.closeVault())
        script.passwords = ["senha"]
        await notebook.restoreLastVault()
        #expect(notebook.document!.entries[0].title == "A")
    }

    @Test func externalChangeKeepsDraft() async throws {
        await create()
        await write("Nota")
        let other = try VaultSession.open(file, password: "senha")
        try other.save(try other.snapshot)
        notebook.editor.body = "meu texto"
        #expect(await notebook.saveNote() == false)
        #expect(script.alerts == ["Não foi possível salvar"] && notebook.editor.body == "meu texto" && notebook.editor.isDirty)
    }

    @Test func filtersCombineAndClear() async {
        await create()
        await write("Ação na praia", "areia", tags: "#Mar")
        await write("Bola", "praia", tags: "#jogo")
        notebook.editor.favorite = true
        await notebook.saveNote()
        func titles() -> [String] { notebook.visibleEntries.map(\.title) }
        notebook.query.sort = .titleAscending
        notebook.query.text = "PRAIA"
        #expect(titles() == ["Ação na praia", "Bola"])
        notebook.toggleTag("mar")
        #expect(titles() == ["Ação na praia"])
        notebook.query.favoritesOnly = true
        #expect(titles().isEmpty)
        notebook.query.clear()
        #expect(titles().count == 2 && notebook.query.sort == .titleAscending)
        notebook.query.day = notebook.dayCounts.keys.first
        #expect(titles().count == 2 && notebook.dayCounts.values.first == 2)
    }

    @Test func collectionsAreUniqueAndRenamed() async {
        await create()
        script.texts = ["geral", "Leituras", "Livros"]
        await notebook.addCollection()
        #expect(script.alerts == ["Coleção existente"])
        await notebook.addCollection()
        let id = notebook.document!.collections[1].id
        await notebook.newNote(in: id)
        notebook.editor.title = "Nota"
        await notebook.saveNote()
        await notebook.renameCollection(id)
        #expect(notebook.document!.collections.map(\.name) == ["Geral", "Livros"] && notebook.document!.entries[0].collectionID == id)
        notebook.query.text = "livros"
        #expect(notebook.visibleEntries.count == 1)
    }

    @Test func imagesFollowTheDraft() async throws {
        await create()
        await write("Nota")
        try FileManager.default.copyItem(at: pixel, to: folder.appending(path: "foto.png"))
        script.files = [folder.appending(path: "foto.png")]
        await notebook.addImage()
        await notebook.pasteImage(try Data(contentsOf: pixel))
        #expect(notebook.editor.isDirty && notebook.document!.attachments.isEmpty)
        script.texts = ["capa"]
        await notebook.renameImage(notebook.editor.attachments[0].id)
        await notebook.saveNote()
        await reopen()
        #expect(notebook.editor.attachments.map(\.name) == ["capa.png", "imagem-colada.png"])
        await notebook.removeImage(notebook.editor.attachments[0].id)
        await notebook.saveNote()
        #expect(notebook.document!.attachments.map(\.filename) == ["imagem-colada.png"])
        await notebook.deleteNote()
        #expect(notebook.document!.entries.isEmpty && notebook.document!.attachments.isEmpty && script.alerts.isEmpty)
    }

    @Test func savesPDFNamedAfterTheNote() async throws {
        await create()
        await write("Ideias: 2027", "corpo **forte**")
        notebook.editor.body += "\nrascunho"
        var printed: PrintableNote?
        notebook.renderPDF = { printed = $0; return Data("pdf".utf8) }
        let target = folder.appending(path: "Ideias.pdf")
        script.files = [target, nil]
        script.suggestedNames = []
        await notebook.exportPDF()
        #expect(script.suggestedNames == ["Ideias- 2027"] && script.alerts == ["PDF salvo"])
        #expect(try Data(contentsOf: target) == Data("pdf".utf8) && notebook.editor.isDirty)
        #expect(printed?.title == "Ideias: 2027" && printed?.segments.map(\.text).joined().contains("rascunho") == true)
        // Cancelar o seletor não avisa nem grava.
        await notebook.exportPDF()
        #expect(script.alerts.count == 1)
        notebook.editor.body = String(repeating: "a", count: 1_048_577)
        await notebook.exportPDF()
        notebook.renderPDF = { _ in throw CocoaError(.fileWriteUnknown) }
        notebook.editor.body = "corpo"
        script.files = [target]
        await notebook.exportPDF()
        #expect(script.alerts == ["PDF salvo", "Nota grande demais para PDF", "Não foi possível salvar o PDF"])
        #expect(try Data(contentsOf: target) == Data("pdf".utf8))
    }

    @Test func exportsBackupsRestoresAndChangesPassword() async throws {
        await create()
        await write("Nota", "corpo")
        script.files = [folder.appending(path: "Nota.md")]
        await notebook.exportNote()
        #expect(try String(contentsOf: folder.appending(path: "Nota.md"), encoding: .utf8) == "# Nota\n\ncorpo\n")
        let backup = folder.appending(path: "copia.cpv"), restored = folder.appending(path: "nova.cpv")
        script.files = [backup]
        await notebook.exportBackup()
        script.passwords = ["senha", "nova senha"]
        await notebook.changePassword()
        script.files = [backup, restored]
        script.passwords = ["senha"]
        await notebook.restoreBackup()
        script.files = [backup]
        await notebook.exportBackup()
        #expect(script.alerts == ["Nota exportada", "Backup exportado", "Senha alterada", "Não foi possível exportar o backup"])
        #expect(notebook.fileName == "nova.cpv" && notebook.editor.body == "corpo")
        #expect(try VaultSession.open(file, password: "nova senha").snapshot.document.entries.count == 1)
    }

    /// Executa `change` no exato início da próxima gravação, quando a revisão a salvar já foi montada.
    private func whenSaving(_ change: @escaping @MainActor () -> Void) {
        withObservationTracking { _ = notebook.isSaving } onChange: { MainActor.assumeIsolated(change) }
    }

    @Test func typingWhileSavingIsKeptAsDraft() async {
        await create()
        await write("Nota", "um")
        let editor = notebook.editor
        editor.body = "dois"
        whenSaving {
            editor.title = " Outro título "
            editor.body += " três"
            editor.tagsText = "#nova"
            editor.favorite = true
        }
        #expect(await notebook.saveNote())
        #expect(notebook.document?.entries.first?.body == "dois" && notebook.document?.entries.first?.favorite == false)
        #expect(editor.title == " Outro título " && editor.body == "dois três" && editor.tagsText == "#nova" && editor.favorite && editor.isDirty)
        #expect(await notebook.saveNote())
        #expect(!editor.isDirty && notebook.document?.entries.first?.body == "dois três")
    }

    @Test func closingWhileSavingAsksAboutNewText() async {
        await create()
        await write("Nota", "um")
        let editor = notebook.editor
        editor.body = "dois"
        script.choices = [.save, .cancel]
        whenSaving { editor.body = "três" }
        #expect(await notebook.closeVault() == false)
        #expect(notebook.isOpen && editor.body == "três" && script.choices.isEmpty)
    }

    @Test func actionsWaitForTheSave() async {
        await create()
        await write("Primeira", "a")
        await write("Segunda", "b")
        let notebook = notebook, first = notebook.document!.entries[0].id
        notebook.editor.body = "b2"
        var selection: Task<Bool, Never>?
        whenSaving {
            selection = Task {
                #expect(notebook.acceptsActions)
                return await notebook.perform { await $0.selectNote(first) } != nil
            }
        }
        #expect(await notebook.perform { await $0.saveNote() } == true)
        #expect(await selection?.value == true)
        #expect(notebook.editor.entryID == first && notebook.document?.entries[1].body == "b2")
    }

    @Test func usageFollowsSavedContent() async throws {
        await create()
        #expect(notebook.usage.bytes == 0)
        await write("Não", "é")
        #expect(notebook.usage.bytes == 6)
        await notebook.pasteImage(try Data(contentsOf: pixel))
        #expect(notebook.usage.bytes == 6)
        #expect(await notebook.saveNote())
        #expect(notebook.usage.bytes == 6 + notebook.editor.attachments[0].data.count)
        #expect(await notebook.closeVault())
        #expect(notebook.usage.bytes == 0)
    }

    @Test func actionsDoNotOverlap() async {
        await notebook.perform { book in
            #expect(await book.perform { _ in true } == nil)
        }
        #expect(!notebook.isBusy)
    }
}
