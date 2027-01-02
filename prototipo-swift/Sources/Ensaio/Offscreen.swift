import AppKit
import Cofre
@testable import Interface
@testable import Nucleo
import SwiftUI

/// Desenha as telas em arquivos PNG sem abrir janelas nem capturar a tela do Mac.
@MainActor struct Offscreen {
    let output: URL
    let application: Application
    private var book: Notebook { application.workspace.notebook }

    static func run(to output: URL) async throws {
        let folder = try Synthetic.folder()
        defer { try? FileManager.default.removeItem(at: folder) }
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        let application = Application(environment: AppEnvironment(
            initialFolder: folder, testProfile: folder, preferencesFolder: folder.appending(path: "config")
        ))
        application.openWindow()
        try await Offscreen(output: output, application: application).drawAll(folder)
    }

    private func drawAll(_ folder: URL) async throws {
        try await draw("01_entrada")
        try book.activate(VaultSession.create(at: folder.appending(path: "Pensamentos.cpv"), password: Synthetic.password, snapshot: Synthetic.snapshot()))
        try await draw("02_principal")
        try await draw("03_principal_escuro", dark: true)
        try await draw("04_janela_minima", size: Metrics.minimumWindowSize)
        for megabytes in [12, 94] {
            book.usage = VaultUsage(bytes: megabytes * 1_000_000)
            try await draw("04_uso_\(megabytes)")
            try await draw("04_uso_\(megabytes)_escuro", dark: true)
        }
        await book.selectNote("nota-1")
        try await draw("04b_titulo_longo", size: Metrics.minimumWindowSize)
        await book.selectNote("nota-0")
        book.togglePreview()
        try await draw("05_visualizacao")
        book.togglePreview()
        book.toggleTag("memória"); book.toggleCollection("Filosofia")
        book.editor.body += "\nRascunho."
        try await draw("06_filtros_e_rascunho")
        book.query.clear()
        book.toggleExpanded()
        try await draw("07_expandido")
        book.toggleLetter()
        try await draw("08_carta")
        try await draw("09_carta_escuro", dark: true)
        application.workspace.letterStyle.toggleJustified()
        try await draw("09b_carta_justificada", size: Metrics.minimumWindowSize)
        book.togglePreview()
        try await draw("09c_carta_justificada_visualizacao")
        book.togglePreview()
        try await drawDialogs()
        try NotePDF.render(Synthetic.printable(), isJustified: true).write(to: output.appending(path: "16_nota.pdf"))
    }

    private func drawDialogs() async throws {
        try await draw("10_senha", PasswordDialog(title: "Abrir base", message: "Digite a senha de Pensamentos.cpv para desbloqueá-la.", action: "Abrir base") { _ in })
        try await draw("11_alterar_senha", PasswordChangeDialog(attempt: { _, _ in nil }) { _ in })
        try await draw("12_calendario", CalendarView(workspace: application.workspace))
        try await draw("13_colecoes", CollectionSwitcher(options: [CollectionOption(id: nil, label: "Todas as coleções")]
            + book.collectionOptions.map { CollectionOption(id: $0.id, label: $0.label) }, current: nil) { _ in })
        try await draw("14_recursos", VersionDialog { _ in })
        try await draw("14b_novidades", VersionDialog(tab: .news) { _ in })
        try await draw("14c_sobre", AboutDialog {})
        let images = [(1822, 1000), (500, 1900), (2400, 120)].map { Synthetic.attachment("recorte \($0)x\($1).png", width: $0, height: $1) }
        for (index, image) in images.enumerated() {
            let panel = SheetPanel(title: image.name)
            panel.show(ImageDialog(gallery: ImageGallery(images, startingAt: index), limit: CGSize(width: 1200, height: 700)) {})
            try await save("15_ampliacao_\(index + 1)", panel, dark: false)
        }
    }

    /// Desenha a janela principal no tamanho e na aparência pedidos.
    private func draw(_ name: String, size: NSSize = Metrics.windowSize, dark: Bool = false) async throws {
        application.window.setContentSize(size)
        try await save(name, application.window, dark: dark)
    }

    private func draw(_ name: String, _ view: some View) async throws {
        let hosting = NSHostingView(rootView: view.background(Palette.window).foregroundStyle(Palette.ink).tint(Palette.accent))
        let window = NSWindow(contentRect: NSRect(origin: .zero, size: hosting.fittingSize), styleMask: .borderless, backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        window.contentView = hosting
        try await save(name, window, dark: false)
    }

    private func save(_ name: String, _ window: NSWindow, dark: Bool) async throws {
        window.appearance = NSAppearance(named: dark ? .darkAqua : .aqua)
        // Duas passagens: a primeira dispara as miniaturas, a segunda as desenha.
        for _ in 0..<2 { window.contentView?.layoutSubtreeIfNeeded(); try await Task.sleep(for: .milliseconds(200)) }
        guard let view = window.contentView, let bitmap = view.bitmapImageRepForCachingDisplay(in: view.bounds) else { return }
        view.cacheDisplay(in: view.bounds, to: bitmap)
        try bitmap.representation(using: .png, properties: [:])?.write(to: output.appending(path: "\(name).png"))
        print("desenhado \(name)")
    }
}
