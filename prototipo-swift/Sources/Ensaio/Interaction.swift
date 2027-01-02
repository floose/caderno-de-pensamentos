import AppKit
import Cofre
@testable import Interface
@testable import Nucleo
import PDFKit
import SwiftUI

/// Responde aos diálogos no ensaio, que não mostra folhas.
@MainActor private final class Answers: Dialogs {
    var choice = UnsavedChoice.cancel
    var alerts: [String] = []
    var target: URL?
    func alert(_ title: String, _ message: String) async { alerts.append(title) }
    func confirm(_ title: String, _ message: String, action: String, cancelByDefault: Bool) async -> Bool { true }
    func password(_ title: String, _ message: String, action: String) async -> String? { nil }
    func text(_ title: String, _ message: String, action: String, initial: String) async -> String? { nil }
    func unsavedChanges() async -> UnsavedChoice { choice }
    func file(_ request: FileRequest) async -> URL? { target }
    func changePassword(_ attempt: @escaping @MainActor (String, String) async -> String?) async -> Bool { false }
}

/// Exercita a janela e os menus reais sem colocá-los na tela.
@MainActor final class Interaction {
    private let application: Application
    private let menu: NSMenu
    private let answers = Answers()
    private var failures = 0
    private var book: Notebook { application.workspace.notebook }
    private var text: NoteTextView { application.workspace.bodyEditor.textView }

    static func run() async throws -> Bool {
        let folder = try Synthetic.folder()
        defer { try? FileManager.default.removeItem(at: folder) }
        let application = Application(environment: AppEnvironment(
            initialFolder: folder, testProfile: folder, preferencesFolder: folder.appending(path: "config")
        ))
        application.openWindow()
        let rehearsal = Interaction(application)
        try await rehearsal.exercise(folder)
        print(rehearsal.failures == 0 ? "INTERAÇÃO APROVADA" : "\(rehearsal.failures) FALHA(S)")
        return rehearsal.failures == 0
    }

    private init(_ application: Application) {
        self.application = application
        menu = MainMenu { application.workspace }.build()
        NSApp.mainMenu = menu
        application.workspace.notebook.dialogs = answers
    }

    private func check(_ label: String, _ passed: Bool) {
        failures += passed ? 0 : 1
        print(passed ? "OK   " : "FALHA", label)
    }

    private func settle() async {
        for _ in 0..<2 { application.window.contentView?.layoutSubtreeIfNeeded(); try? await Task.sleep(for: .milliseconds(60)) }
    }

    /// Envia a tecla ao menu real, como o sistema faria.
    private func press(_ key: String, _ modifiers: NSEvent.ModifierFlags = .command) async {
        let event = NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: modifiers, timestamp: 0, windowNumber: application.window.windowNumber,
                                     context: nil, characters: key, charactersIgnoringModifiers: key, isARepeat: false, keyCode: 0)!
        _ = menu.performKeyEquivalent(with: event)
        await settle()
    }

    /// Campo sob o ponteiro na posição do título; o sistema ignora cliques simulados em janelas invisíveis.
    private func titleUnderPointer() -> NSTextField? {
        let point = NSPoint(x: Metrics.sidebarWidth + Metrics.listWidth + 120, y: application.window.frame.height - 88)
        return application.window.contentView?.hitTest(point) as? NSTextField
    }

    private func type(_ string: String) { text.insertText(string, replacementRange: text.selectedRange()) }

    private func exercise(_ folder: URL) async throws {
        await settle()
        await press("n")
        check("sem base, ⌘N não faz nada", !book.isOpen)
        let url = folder.appending(path: "ensaio.cpv")
        try book.activate(VaultSession.create(at: url, password: Synthetic.password, snapshot: Synthetic.snapshot()))
        await settle()
        check("a nota mais recente abre no editor", text.string == book.document?.entries[0].body)
        await exerciseWriting()
        await exerciseLetterAlignment(folder)
        await exercisePasting()
        await exerciseNavigation()
        await exerciseDrafts()
        await exerciseImages()
        await exerciseInformation()
        await exercisePDF(folder)
        try await exerciseWindows(folder)
        let saved = try VaultSession.open(url, password: Synthetic.password).snapshot
        check("o arquivo contém o que foi salvo", saved == Snapshot(document: book.document!, attachments: book.attachments))
    }

    private func exerciseWriting() async {
        await press("j")
        check("⌘J leva ao texto", application.workspace.bodyEditor.isFocused)
        let original = text.string
        text.setSelectedRange(NSRange(location: 0, length: 7))
        await press("b")
        check("⌘B aplica negrito e mantém a seleção", text.string.hasPrefix("**Prestar**") && text.selectedRange() == NSRange(location: 2, length: 7))
        await press("i")
        check("⌘I soma itálico", text.string.hasPrefix("***Prestar***"))
        text.undoManager?.undo(); text.undoManager?.undo()
        check("cada ênfase é desfeita de uma vez", text.string == original)
        text.setSelectedRange(NSRange(location: text.string.utf16.count, length: 0))
        type(" fim \"reto\" --")
        check("aspas e hífens ficam como digitados", text.string.hasSuffix(" fim \"reto\" --") && book.editor.isDirty)
        await press("l", [.command, .control])
        check("⌃⌘L abre a Carta", book.writingMode == .letter)
        let view = text.enclosingScrollView, cursor = text.selectedRange()
        await press("s")
        check("⌘S salva sem sair da Carta nem mover o cursor", !book.editor.isDirty && book.writingMode == .letter && text.selectedRange() == cursor)
        check("o campo de texto é o mesmo e está na janela", text.enclosingScrollView === view && text.window === application.window)
        await press("e", [.command, .control])
        check("⌃⌘E volta ao caderno", book.writingMode == .normal && text.window === application.window)
        text.undoManager?.undo()
        check("desfazer funciona depois de salvar", text.string == original && book.editor.isDirty)
        text.undoManager?.redo()
        check("refazer também chega ao rascunho", book.editor.body == text.string && !book.editor.isDirty)
        text.undoManager?.undo()
        await press("s")
        check("o texto desfeito é o que foi salvo", book.document?.entries[0].body == original)
        text.cancelOperation(nil)
        await settle()
        check("Esc sem alterações não muda nada", book.writingMode == .normal && !book.editor.isDirty)
    }

    /// Usa uma área de transferência privada: a do usuário não é lida nem alterada.
    private func exercisePasting() async {
        let board = NSPasteboard.withUniqueName(), body = application.workspace.bodyEditor, original = text.string
        defer { board.releaseGlobally() }
        let markdown = "# Título\n\n- item **forte** \"reto\" --\n", source = Data(markdown.utf8), image = Synthetic.drawing()
        let html = Data("<h1>Título</h1>".utf8), address = Data("https://example.com/a.png".utf8)
        let rtf = NSAttributedString(string: markdown).rtf(from: NSRange(location: 0, length: markdown.utf16.count))!
        func paste(_ contents: [NSPasteboard.PasteboardType: Data]) async {
            board.clearContents()
            for (type, data) in contents { board.setData(data, forType: type) }
            text.setSelectedRange(NSRange(location: 0, length: 0))
            body.paste(from: board)
            await settle()
        }
        let origins: [(String, [NSPasteboard.PasteboardType: Data])] = [
            ("simples", [.string: source]), ("do navegador", [.html: html, .string: source]), ("com formatação", [.rtf: rtf, .string: source]),
            ("só em RTF", [.rtf: rtf]), ("em Markdown", [.init("net.daringfireball.markdown"): source]), ("com retrato em imagem", [.string: source, .png: image]),
        ]
        for (name, contents) in origins {
            await paste(contents)
            check("cola texto \(name)", text.string == markdown + original && book.editor.body == text.string && book.editor.attachments.count == 2)
            text.undoManager?.undo()
            check("⌘Z desfaz a colagem de texto \(name)", text.string == original && !book.editor.isDirty)
        }
        text.setSelectedRange(NSRange(location: 0, length: 7))
        board.clearContents()
        board.setString("Dar", forType: .string)
        body.paste(from: board)
        check("colar substitui a seleção", text.string == "Dar" + original.dropFirst(7))
        text.undoManager?.undo()
        for (name, contents) in [("sozinha", [.png: image]), ("com o endereço dela", [.png: image, .string: address])] as [(String, [NSPasteboard.PasteboardType: Data])] {
            await paste(contents)
            check("cola imagem \(name)", text.string == original && book.editor.attachments.count == 3)
            book.discardChanges()
            await settle()
        }
    }

    private func isJustified(at index: Int = 0) -> Bool {
        (text.textStorage?.attribute(.paragraphStyle, at: index, effectiveRange: nil) as? NSParagraphStyle)?.alignment == .justified
    }

    private func exerciseLetterAlignment(_ folder: URL) async {
        let style = application.workspace.letterStyle, original = text.string
        await press("l", [.command, .control])
        let cursor = NSRange(location: 20, length: 5)
        text.setSelectedRange(cursor)
        style.toggleJustified()
        await settle()
        check("justificar não muda texto, cursor nem rascunho", isJustified() && text.string == original && text.selectedRange() == cursor && !book.editor.isDirty)
        text.setSelectedRange(NSRange(location: 0, length: 0))
        type("Novo.\n\n")
        check("o que é digitado fica justificado", isJustified() && isJustified(at: 7))
        await press("e", [.command, .control])
        check("fora da Carta o texto volta à esquerda", !isJustified() && !isJustified(at: 7))
        text.undoManager?.undo()
        await settle()
        await press("l", [.command, .control])
        check("desfazer não traz de volta o alinhamento antigo", text.string == original && isJustified() && !book.editor.isDirty)
        check("a escolha é lembrada ao abrir o aplicativo", LetterStyle(environment: book.environment).isJustified)
        style.toggleJustified()
        await settle()
        check("alinhar à esquerda também é lembrado", !isJustified() && !LetterStyle(environment: book.environment).isJustified)
        await press("e", [.command, .control])
    }

    private func exerciseNavigation() async {
        await press("e", [.command, .control])
        await press("f")
        check("⌘F sai do modo expandido e foca a busca", book.writingMode == .normal && application.window.firstResponder is NSTextView
            && !application.workspace.bodyEditor.isFocused)
        book.query.text = "domingo"
        await settle()
        check("a busca filtra a lista", book.visibleEntries.map(\.title) == ["Passeio de domingo"])
        book.query.clear()
        application.workspace.run { await $0.selectNote("nota-1") }
        await settle()
        check("outra nota substitui o texto e zera o desfazer", text.string == book.document?.entries[1].body && text.undoManager?.canUndo == false)
        let title = titleUnderPointer()
        check("o título recebe o ponteiro e mostra a nota", title?.stringValue == book.editor.title)
        application.window.makeFirstResponder(title)
        let field = title?.currentEditor() as? NSTextView
        field?.insertText("Título editado", replacementRange: NSRange(location: 0, length: field?.string.utf16.count ?? 0))
        check("o título digitado chega ao rascunho", book.editor.title == "Título editado" && book.editor.isDirty)
        book.discardChanges()
        await settle()
        book.togglePreview()
        await settle()
        check("a visualização mantém o campo de texto vivo", text.window === application.window)
        await press("j")
        check("⌘J volta da visualização ao texto", !book.editor.isPreviewing && application.workspace.bodyEditor.isFocused)
    }

    /// Segue o caminho do usuário nas folhas informativas, medindo-as sem exibi-las.
    private func exerciseInformation() async {
        check("os textos de recursos e novidades foram encontrados", Features.load().hasPrefix("## ") && ReleaseNotes.load().hasPrefix("## \(AppIdentity.version)"))
        let titles = menu.items.first?.submenu?.items.map(\.title) ?? []
        check("o menu oferece o Sobre e os recursos", titles.contains("Sobre o Caderno") && titles.contains("Recursos e novidades…"))
        check("o Sobre aponta para o projeto", AppIdentity.repository.absoluteString == "https://github.com/floose/caderno-de-pensamentos")
        for (name, panel) in [("a janela da versão", informationPanel(VersionDialog { _ in })), ("o Sobre", informationPanel(AboutDialog {}))] {
            await settle()
            check("\(name) tem tamanho próprio", panel.frame.width >= 340 && panel.frame.height >= 250)
        }
    }

    private func informationPanel(_ content: some View) -> SheetPanel {
        let panel = SheetPanel(title: "")
        panel.show(content)
        return panel
    }

    private func exercisePDF(_ folder: URL) async {
        await book.selectNote("nota-0")
        let target = folder.appending(path: "nota.pdf")
        answers.target = target
        await book.exportPDF()
        let short = PDFDocument(url: target)
        check("a nota vira PDF com título, texto e imagens", answers.alerts.last == "PDF salvo" && short?.pageCount == 1
            && short?.string?.contains("A atenção como escolha") == true && short?.string?.contains("esquema.png") == true
            && short?.string?.contains("**") == false)
        let original = book.editor.body
        book.editor.body = (1...400).map { "Parágrafo número \($0), com texto suficiente para ocupar a linha." }.joined(separator: "\n\n")
        await book.exportPDF()
        let long = PDFDocument(url: target), content = long?.string ?? ""
        check("um texto longo passa por várias páginas sem perder parágrafos", (long?.pageCount ?? 0) > 5
            && (1...400).allSatisfy { content.contains("número \($0),") })
        book.editor.body = original
        answers.target = nil
    }

    private func show(_ window: NSWindow) async {
        application.windowDidBecomeMain(Notification(name: NSWindow.didBecomeMainNotification, object: window))
        await settle()
    }

    /// Duas janelas com bases diferentes, sem colocá-las na tela.
    private func exerciseWindows(_ folder: URL) async throws {
        let first = application.window, firstBook = book
        check("o Dock oferece outra janela", application.applicationDockMenu(NSApp)?.items.map(\.title) == ["Abrir nova janela"])
        application.openWindow()
        await settle()
        let second = application.window, secondBook = book
        secondBook.dialogs = answers
        check("a nova janela começa sem base e sem pedir senha", second !== first && !secondBook.isOpen && firstBook.isOpen && secondBook.acceptsActions)
        try secondBook.activate(VaultSession.create(at: folder.appending(path: "outra.cpv"), password: Synthetic.password, snapshot: Synthetic.snapshot()))
        await settle()
        check("cada janela tem o nome da própria base", first.title == "ensaio.cpv" && second.title == "outra.cpv")
        text.setSelectedRange(NSRange(location: 0, length: 0))
        type("só aqui ")
        await show(first)
        let firstText = firstBook.document?.entries.map(\.body)
        await press("s")
        check("⌘S numa janela não salva a outra", secondBook.editor.isDirty && firstBook.document?.entries.map(\.body) == firstText)
        answers.choice = .cancel
        let quit = await application.prepareToQuit()
        check("cancelar ⌘Q mantém todas as bases abertas", !quit && firstBook.isOpen && secondBook.isOpen && secondBook.editor.isDirty)
        let kept = await application.close(second)
        check("cancelar mantém a janela com rascunho", !kept && application.windowCount == 2)
        answers.choice = .save
        let closed = await application.close(second)
        check("fechar uma janela salva e fecha só a base dela", closed && application.windowCount == 1 && !secondBook.isOpen && firstBook.isOpen)
        let saved = try VaultSession.open(folder.appending(path: "outra.cpv"), password: Synthetic.password).snapshot
        check("o rascunho foi para a base certa", saved.document.entries.filter { $0.body.hasPrefix("só aqui ") }.count == 1)
        check("os menus voltam à janela restante", application.window === first)
    }

    /// Mede a folha real da imagem ampliada, sem exibi-la, em proporções comuns de recortes.
    private func exerciseImages() async {
        let images = [(1822, 1000), (900, 420), (500, 1900), (2400, 120), (80, 50)].map { width, height in
            Synthetic.attachment("\(width)×\(height)", width: width, height: height)
        }
        for (name, images) in images.map({ ($0.name, [$0]) }) + [("todas as imagens", images)] {
            let dialog = ImageDialog(gallery: ImageGallery(images), limit: CGSize(width: 1200, height: 700)) {}
            let sheet = informationPanel(dialog)
            await settle()
            check("a ampliação de \(name) cabe inteira na folha",
                  sheet.frame.width >= dialog.sheetSize.width && sheet.frame.height >= dialog.sheetSize.height && dialog.sheetSize.height <= 700)
        }
        await exerciseImageKeys(Array(images.prefix(3)))
        await exerciseEscape()
    }

    private func exerciseImageKeys(_ images: [Attachment]) async {
        let gallery = ImageGallery(images, startingAt: 1)
        let panel = informationPanel(ImageDialog(gallery: gallery, limit: CGSize(width: 1200, height: 700)) {})
        await settle()
        let size = panel.frame.size
        for (label, key, index) in [("→ avança", Key.right, 2), ("→ para na última", .right, 2), ("← volta", .left, 1), ("← chega à primeira", .left, 0), ("← para na primeira", .left, 0)] {
            await press(key, in: panel)
            check("\(label) sem mudar a folha", gallery.index == index && panel.frame.size == size)
        }
        let single = ImageGallery([images[0]])
        let singlePanel = informationPanel(ImageDialog(gallery: single, limit: CGSize(width: 1200, height: 700)) {})
        await settle()
        await press(.right, in: singlePanel)
        check("com uma só imagem, a seta não faz nada", single.index == 0)
    }

    private func exerciseEscape() async {
        var closed: [String] = []
        let gallery = ImageGallery([Synthetic.attachment("a.png", width: 400, height: 300)])
        let panels = [
            ("a imagem", informationPanel(ImageDialog(gallery: gallery, limit: CGSize(width: 1200, height: 700)) { closed.append("a imagem") })),
            ("o Sobre", informationPanel(AboutDialog { closed.append("o Sobre") })),
            ("a janela da versão", informationPanel(VersionDialog { _ in closed.append("a janela da versão") })),
        ]
        await settle()
        for (name, panel) in panels {
            await press(.escape, in: panel)
            check("Esc fecha \(name)", closed.last == name)
        }
        check("Esc fecha cada folha uma só vez", closed.count == panels.count)
    }

    private enum Key: UInt16 { case escape = 53, left = 123, right = 124 }

    /// Entrega a tecla à folha como o teclado faria, sem exibi-la.
    private func press(_ key: Key, in panel: NSPanel) async {
        let (character, flags): (String, NSEvent.ModifierFlags) = switch key {
        case .escape: ("\u{1B}", [])
        case .left: ("\u{F702}", [.function, .numericPad])
        case .right: ("\u{F703}", [.function, .numericPad])
        }
        panel.sendEvent(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: flags, timestamp: 0, windowNumber: panel.windowNumber, context: nil,
                                         characters: character, charactersIgnoringModifiers: character, isARepeat: false, keyCode: key.rawValue)!)
        await settle()
    }

    private func exerciseDrafts() async {
        type("x")
        answers.choice = .cancel
        await press("n")
        check("cancelar mantém o rascunho", book.editor.entryID == "nota-1" && book.editor.isDirty)
        answers.choice = .discard
        await press("n")
        check("⌘N abre uma nota vazia", book.editor.entryID == nil && text.string.isEmpty)
        await press("s")
        check("nota sem título não é salva", answers.alerts == ["Título necessário"])
        book.editor.title = "Nova"
        type("texto")
        await press("s")
        check("nota nova é salva", book.document?.entries.count == 7 && book.editor.entryID != nil)
    }
}
