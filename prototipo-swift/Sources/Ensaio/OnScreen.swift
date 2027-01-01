import AppKit
import Cofre
@testable import Interface
@testable import Nucleo

/// Mostra a janela real por alguns segundos, com uma base inventada.
/// Captura somente as janelas deste programa, pelo identificador de cada uma.
@MainActor final class OnScreen {
    private let application: Application
    private let output: URL
    private var failures = 0
    private var window: NSWindow { application.window }
    private var book: Notebook { application.workspace.notebook }

    static func run(to output: URL) async throws -> Bool {
        let folder = try Synthetic.folder()
        defer { try? FileManager.default.removeItem(at: folder) }
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        let preferences = folder.appending(path: "config")
        let url = folder.appending(path: "Pensamentos.cpv")
        try VaultSession.create(at: url, password: Synthetic.password, snapshot: Synthetic.snapshot()).close()
        try Preferences(folder: preferences).save(lastVault: url)
        let application = Application(environment: AppEnvironment(initialFolder: folder, testProfile: folder, preferencesFolder: preferences))
        NSApp.mainMenu = MainMenu(workspace: application.workspace).build()
        application.openWindow()
        application.window.makeKeyAndOrderFront(nil)
        NSApp.activate()
        let rehearsal = OnScreen(application, output)
        await rehearsal.unlock()
        if rehearsal.book.isOpen { await rehearsal.exercise() }
        application.window.orderOut(nil)
        print(rehearsal.failures == 0 ? "JANELA APROVADA" : "\(rehearsal.failures) FALHA(S)")
        return rehearsal.failures == 0
    }

    private init(_ application: Application, _ output: URL) { (self.application, self.output) = (application, output) }

    private func check(_ label: String, _ passed: Bool) {
        failures += passed ? 0 : 1
        print(passed ? "OK   " : "FALHA", label)
    }

    private func pause(_ milliseconds: Int = 500) async { try? await Task.sleep(for: .milliseconds(milliseconds)) }

    private func capture(_ name: String, _ target: NSWindow? = nil) async {
        await pause()
        let process = Process()
        process.executableURL = URL(filePath: "/usr/sbin/screencapture")
        process.arguments = ["-x", "-o", "-l\((target ?? window).windowNumber)", output.appending(path: "\(name).png").path(percentEncoded: false)]
        do { try process.run(); process.waitUntilExit() } catch { check("captura \(name)", false) }
    }

    /// Põe um clique na fila deste aplicativo, só para esta janela; coordenadas a partir do canto superior esquerdo.
    private func click(_ x: CGFloat, _ y: CGFloat) async {
        let point = NSPoint(x: x, y: window.frame.height - y)
        for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
            NSApp.postEvent(NSEvent.mouseEvent(with: type, location: point, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                               windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: 1)!, atStart: false)
        }
        await pause(300)
    }

    /// Põe a tecla na fila deste aplicativo, como o sistema faz; os botões padrão dependem do evento atual.
    private func press(_ key: String, _ code: UInt16, in target: NSWindow) {
        NSApp.postEvent(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                         windowNumber: target.windowNumber, context: nil, characters: key, charactersIgnoringModifiers: key,
                                         isARepeat: false, keyCode: code)!, atStart: false)
    }

    private func unlock() async {
        application.workspace.run { await $0.restoreLastVault() }
        await pause(900)
        guard let sheet = window.attachedSheet else { return check("a última base pede a senha ao abrir", false) }
        check("a última base pede a senha ao abrir", true)
        await capture("1_senha", sheet)
        (sheet.firstResponder as? NSTextView)?.insertText(Synthetic.password, replacementRange: NSRange(location: NSNotFound, length: 0))
        await pause(200)
        check("a senha entra no campo focado", (sheet.firstResponder as? NSTextView)?.string.isEmpty == false)
        press("\r", 36, in: sheet)
        for _ in 0..<30 where !book.isOpen { await pause(100) }
        check("senha digitada e Enter abrem a base", book.isOpen)
        if !book.isOpen { print("folha aberta:", window.attachedSheet?.title ?? "nenhuma", "· janela ativa:", sheet.isKeyWindow) }
    }

    private func exercise() async {
        await capture("2_principal")
        await click(Metrics.sidebarWidth + 140, 210)
        check("clicar na lista abre a nota", book.editor.entryID == "nota-1")
        await click(Metrics.sidebarWidth + Metrics.listWidth + 120, 88)
        check("clicar no título permite editá-lo", (window.firstResponder as? NSTextView)?.string == book.editor.title)
        await click(100, 102)
        check("clicar em Favoritas filtra", book.query.favoritesOnly)
        book.query.clear()
        window.setContentSize(Metrics.minimumWindowSize)
        await capture("3_minima")
        window.setContentSize(Metrics.windowSize)
        window.appearance = NSAppearance(named: .darkAqua)
        await capture("4_escuro")
        window.appearance = nil
        book.toggleLetter()
        await capture("5_carta")
        book.editor.body += " Rascunho."
        var mayQuit: Bool?
        Task { mayQuit = await application.workspace.prepareToQuit() }
        await pause(900)
        check("encerrar com rascunho pergunta antes", window.attachedSheet != nil && mayQuit == nil)
        if let sheet = window.attachedSheet {
            await capture("6_rascunho", sheet)
            press("\u{1b}", 53, in: sheet)
            await pause(700)
        }
        check("Esc cancela o encerramento e mantém o rascunho", mayQuit == false && book.editor.isDirty)
    }
}
