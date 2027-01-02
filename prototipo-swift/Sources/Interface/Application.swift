import AppKit
import Nucleo
import SwiftUI

/// Uma janela e o caderno que ela mostra.
@MainActor private struct Desk {
    let window: NSWindow
    let workspace: Workspace
}

/// Janelas, menus e encerramento do aplicativo. Cada janela tem a própria base.
@MainActor public final class Application: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private let environment: AppEnvironment
    private let openVaults = OpenVaults()
    private let letterStyle: LetterStyle
    private var desks: [Desk] = []
    private var active: Desk!
    private var isQuitting = false

    /// Janela em uso e o caderno dela, aos quais os menus se aplicam.
    public var window: NSWindow { active.window }
    public var workspace: Workspace { active.workspace }
    var windowCount: Int { desks.count }

    public init(environment: AppEnvironment = .current()) {
        self.environment = environment
        letterStyle = LetterStyle(environment: environment)
        super.init()
    }

    /// Inicia o aplicativo e só retorna ao encerrar.
    public static func run() {
        let app = NSApplication.shared
        let delegate = Application()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        withExtendedLifetime(delegate) { app.run() }
    }

    public func applicationDidFinishLaunching(_ notification: Notification) {
        openWindow()
        NSApp.mainMenu = MainMenu { self.workspace }.build()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
        workspace.run { await $0.restoreLastVault() }
    }

    // MARK: Janelas

    /// Monta uma janela sem mostrá-la; os ensaios a usam fora da tela.
    public func openWindow() {
        let workspace = Workspace(environment: environment, openVaults: openVaults, letterStyle: letterStyle)
        let window = NSWindow(contentRect: NSRect(origin: .zero, size: Metrics.windowSize),
                              styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        window.title = Workspace.untitledWindow
        window.titleVisibility = .hidden
        window.titlebarAppearsTransparent = true
        window.isReleasedWhenClosed = false
        window.tabbingMode = .disallowed
        window.contentView = NSHostingView(rootView: RootView(workspace: workspace))
        window.contentMinSize = Metrics.minimumWindowSize
        window.setContentSize(Metrics.windowSize)
        if let frame = active?.window.frame {
            window.setFrameTopLeftPoint(NSPoint(x: frame.minX + 28, y: frame.maxY - 28))
        } else { window.center() }
        window.delegate = self
        workspace.dialogs.window = window
        active = Desk(window: window, workspace: workspace)
        desks.append(active)
    }

    /// Menu do ícone no Dock, único lugar que oferece outra janela.
    public func applicationDockMenu(_ sender: NSApplication) -> NSMenu? {
        let menu = NSMenu()
        menu.addItem(withTitle: "Abrir nova janela", action: #selector(showNewWindow), keyEquivalent: "").target = self
        return menu
    }

    /// Mostra uma janela na tela de entrada, sem oferecer a última base.
    @objc private func showNewWindow() {
        guard !isQuitting else { return }
        openWindow()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }

    public func windowDidBecomeMain(_ notification: Notification) {
        if let desk = desks.first(where: { $0.window === notification.object as? NSWindow }) { active = desk }
    }

    /// Fechar a última janela encerra o aplicativo; as outras fecham só a própria base.
    public func windowShouldClose(_ sender: NSWindow) -> Bool {
        if desks.count == 1 { NSApp.terminate(nil) } else { Task { if await !close(sender) { NSSound.beep() } } }
        return false
    }

    /// Fecha uma janela depois de resolver o rascunho; falso se o usuário cancelar.
    func close(_ window: NSWindow) async -> Bool {
        guard let desk = desks.first(where: { $0.window === window }), await desk.workspace.prepareToClose() else { return false }
        desks.removeAll { $0.window === window }
        if active.window === window, let next = desks.last { active = next }
        window.close()
        // Duas janelas podem ter sido fechadas ao mesmo tempo.
        if desks.isEmpty { NSApp.terminate(nil) }
        return true
    }

    // MARK: Encerramento

    public func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard !isQuitting else { return .terminateCancel }
        Task {
            let isReady = await prepareToQuit()
            if !isReady { NSSound.beep() }
            sender.reply(toApplicationShouldTerminate: isReady)
        }
        return .terminateLater
    }

    /// Resolve os rascunhos de todas as janelas antes de fechar qualquer base; falso se o usuário cancelar.
    func prepareToQuit() async -> Bool {
        isQuitting = true
        defer { isQuitting = false }
        // Uma janela já resolvida pode ser editada enquanto outra pergunta; por isso a busca recomeça.
        while let desk = desks.first(where: { !$0.workspace.notebook.canCloseNow }) {
            if desk.window.isVisible || desk.window.isMiniaturized { desk.window.makeKeyAndOrderFront(nil) }
            guard await desk.workspace.resolveDraft() else { return false }
        }
        for desk in desks { desk.workspace.notebook.closeNow() }
        return true
    }

    public func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool { true }
}
