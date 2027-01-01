import AppKit
import Nucleo

/// Item de menu com ação e regra de ativação próprias.
@MainActor final class ActionItem: NSMenuItem, NSMenuItemValidation {
    private let perform: () -> Void
    private let isAvailable: () -> Bool

    init(_ title: String, _ key: String = "", _ modifiers: NSEvent.ModifierFlags = .command,
         isAvailable: @escaping () -> Bool = { true }, perform: @escaping () -> Void) {
        self.perform = perform
        self.isAvailable = isAvailable
        super.init(title: title, action: #selector(run), keyEquivalent: key)
        keyEquivalentModifierMask = modifiers
        target = self
    }

    @available(*, unavailable) required init(coder: NSCoder) { fatalError("Menus são criados em código") }

    @objc private func run() { perform() }
    func validateMenuItem(_ menuItem: NSMenuItem) -> Bool { isAvailable() }
}

/// Barra de menus; todos os atalhos do aplicativo ficam aqui.
@MainActor struct MainMenu {
    let workspace: Workspace
    private var notebook: Notebook { workspace.notebook }

    func build() -> NSMenu {
        let menu = NSMenu()
        for submenu in [application, base, note, edit, view, windows] {
            let item = NSMenuItem()
            item.submenu = submenu
            menu.addItem(item)
        }
        NSApp.windowsMenu = menu.items.last?.submenu
        return menu
    }

    /// Ação que exige base aberta e nenhuma outra em andamento.
    private func open(_ title: String, _ key: String = "", _ modifiers: NSEvent.ModifierFlags = .command,
                      when condition: @escaping @MainActor (Notebook) -> Bool = { _ in true }, _ action: @escaping () -> Void) -> NSMenuItem {
        ActionItem(title, key, modifiers, isAvailable: { [notebook] in notebook.isOpen && notebook.acceptsActions && condition(notebook) }, perform: action)
    }

    private func flow(_ title: String, _ key: String = "", _ modifiers: NSEvent.ModifierFlags = .command,
                      when condition: @escaping @MainActor (Notebook) -> Bool = { _ in true },
                      _ action: @escaping @MainActor (Notebook) async -> Void) -> NSMenuItem {
        open(title, key, modifiers, when: condition) { [workspace] in workspace.run(action) }
    }

    private func menu(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
        let menu = NSMenu(title: title)
        menu.items = items
        return menu
    }

    private func system(_ title: String, _ action: String, _ key: String = "", _ modifiers: NSEvent.ModifierFlags = .command) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: Selector(action), keyEquivalent: key)
        item.keyEquivalentModifierMask = modifiers
        return item
    }

    private var application: NSMenu {
        menu("Caderno", [
            system("Sobre o Caderno", "orderFrontStandardAboutPanel:"),
            ActionItem("Novidades da versão…", isAvailable: { [notebook] in notebook.acceptsActions }) { [workspace] in workspace.showReleaseNotes() },
            .separator(),
            system("Ocultar Caderno", "hide:", "h"), system("Ocultar outros", "hideOtherApplications:", "h", [.command, .option]),
            system("Mostrar tudo", "unhideAllApplications:"), .separator(), system("Encerrar Caderno", "terminate:", "q"),
        ])
    }

    private var base: NSMenu {
        func closed(_ title: String, _ key: String, _ action: @escaping @MainActor (Notebook) async -> Void) -> NSMenuItem {
            ActionItem(title, key, isAvailable: { [notebook] in !notebook.isOpen && notebook.acceptsActions }) { [workspace] in workspace.run(action) }
        }
        return menu("Base", [
            closed("Escolher base…", "o") { await $0.chooseVault() }, closed("Criar base…", "") { await $0.createVault() }, .separator(),
            flow("Exportar backup…") { await $0.exportBackup() }, flow("Restaurar backup…") { await $0.restoreBackup() },
            flow("Alterar senha…") { await $0.changePassword() }, .separator(), flow("Fechar base") { _ = await $0.closeVault() },
        ])
    }

    private var note: NSMenu {
        menu("Nota", [
            flow("Novo texto", "n") { await $0.newNote() }, flow("Salvar", "s") { _ = await $0.saveNote() },
            flow("Descartar alterações", when: { $0.editor.isDirty }) { $0.discardChanges() }, .separator(),
            flow("Adicionar imagem…") { await $0.addImage() }, open("Colar imagem") { [workspace] in workspace.pasteImageFromClipboard() },
            .separator(), flow("Nova coleção…") { await $0.addCollection() }, flow("Exportar nota…") { await $0.exportNote() },
            flow("Excluir nota…", when: { $0.editor.entryID != nil }) { await $0.deleteNote() },
        ])
    }

    private var edit: NSMenu {
        menu("Editar", [
            system("Desfazer", "undo:", "z"), system("Refazer", "redo:", "z", [.command, .shift]), .separator(),
            system("Recortar", "cut:", "x"), system("Copiar", "copy:", "c"), system("Colar", "paste:", "v"),
            system("Selecionar tudo", "selectAll:", "a"), .separator(),
            open("Negrito", "b", when: { [workspace] _ in workspace.bodyEditor.isFocused }) { [workspace] in workspace.bodyEditor.toggleEmphasis("**") },
            open("Itálico", "i", when: { [workspace] _ in workspace.bodyEditor.isFocused }) { [workspace] in workspace.bodyEditor.toggleEmphasis("*") },
            .separator(), open("Buscar notas", "f") { [notebook] in notebook.focusSearch() },
            open("Ir para o texto", "j") { [notebook] in notebook.focusBody() },
        ])
    }

    private var view: NSMenu {
        menu("Visualizar", [
            open("Filtrar por coleção…", "k") { [workspace] in workspace.switchCollection() },
            open("Calendário…", when: { $0.writingMode == .normal }) { [workspace] in workspace.isCalendarShown = true }, .separator(),
            open("Visualizar ou editar Markdown") { [notebook] in notebook.togglePreview() },
            open("Expandir escrita", "e", [.command, .control]) { [notebook] in notebook.toggleExpanded() },
            open("Modo Carta", "l", [.command, .control]) { [notebook] in notebook.toggleLetter() },
        ])
    }

    private var windows: NSMenu {
        menu("Janela", [system("Minimizar", "performMiniaturize:", "m"), system("Ampliar", "performZoom:"), system("Fechar", "performClose:", "w")])
    }
}
