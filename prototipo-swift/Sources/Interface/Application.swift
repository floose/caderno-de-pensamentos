import AppKit
import Nucleo
import SwiftUI

/// Janela, menus e encerramento do aplicativo.
@MainActor public final class Application: NSObject, NSApplicationDelegate, NSWindowDelegate {
    public let workspace: Workspace
    public private(set) var window: NSWindow!

    public init(environment: AppEnvironment = .current()) {
        workspace = Workspace(environment: environment)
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
        NSApp.mainMenu = MainMenu(workspace: workspace).build()
        openWindow()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
        workspace.run { await $0.restoreLastVault() }
    }

    /// Monta a janela sem mostrá-la; os ensaios a usam fora da tela.
    public func openWindow() {
        window = NSWindow(contentRect: NSRect(origin: .zero, size: Metrics.windowSize),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        window.title = "Caderno de Pensamentos"
        window.titleVisibility = .hidden
        window.titlebarAppearsTransparent = true
        window.isReleasedWhenClosed = false
        window.tabbingMode = .disallowed
        window.contentView = NSHostingView(rootView: RootView(workspace: workspace))
        window.contentMinSize = Metrics.minimumWindowSize
        window.setContentSize(Metrics.windowSize)
        window.center()
        window.delegate = self
        workspace.dialogs.window = window
    }

    /// Fechar a janela encerra o aplicativo, como no Caderno atual.
    public func windowShouldClose(_ sender: NSWindow) -> Bool {
        NSApp.terminate(nil)
        return false
    }

    public func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        Task {
            let isReady = await workspace.prepareToQuit()
            if !isReady { NSSound.beep() }
            sender.reply(toApplicationShouldTerminate: isReady)
        }
        return .terminateLater
    }

    public func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool { true }
}
