import Nucleo
import SwiftUI

/// Nota aberta. O campo de texto ocupa sempre a mesma posição na árvore de telas.
struct EditorPane: View {
    let workspace: Workspace
    private var notebook: Notebook { workspace.notebook }
    private var editor: NoteEditor { notebook.editor }

    var body: some View {
        let mode = notebook.writingMode
        VStack(spacing: 0) {
            if mode == .normal { EditorToolbar(workspace: workspace); Palette.line.frame(height: 1) } else { WritingBar(workspace: workspace) }
            VStack(alignment: .leading, spacing: 0) {
                if mode == .normal { NoteHeader(workspace: workspace) }
                if mode == .letter {
                    Text(editor.title.isEmpty ? "Sem título" : editor.title)
                        .font(.system(size: 31, weight: .semibold, design: .serif)).lineLimit(2).padding(.bottom, 22)
                }
                bodyField
            }
            .padding(.horizontal, mode == .letter ? Metrics.pagePadding : 54).padding(.top, mode == .letter ? 56 : 26)
            .frame(maxWidth: mode == .letter ? Metrics.pageWidth : .infinity, maxHeight: .infinity)
            .background { if mode == .letter { Palette.page.clipShape(.rect(topLeadingRadius: 4, topTrailingRadius: 4)).shadow(color: .black.opacity(0.12), radius: 7, y: 2) } }
            .frame(maxWidth: .infinity)
            AttachmentStrip(workspace: workspace)
            Palette.line.frame(height: 1)
            EditorFooter(workspace: workspace)
        }
        .background(mode == .letter ? Palette.desk : Palette.window)
        .onChange(of: notebook.focusRequest?.number) { if notebook.focusRequest?.target == .body { workspace.bodyEditor.focus() } }
    }

    private var bodyField: some View {
        let isJustified = notebook.writingMode == .letter && workspace.letterStyle.isJustified
        return ZStack {
            BodyEditorView(bodyEditor: workspace.bodyEditor, revision: editor.revision, isJustified: isJustified)
                .opacity(editor.isPreviewing ? 0 : 1).allowsHitTesting(!editor.isPreviewing).accessibilityHidden(editor.isPreviewing)
            if editor.isPreviewing { PreviewTextView(source: editor.body, isJustified: isJustified) { workspace.run { await $0.escape() } } }
        }
        .overlay(alignment: .topLeading) {
            if editor.body.isEmpty && !editor.isPreviewing {
                Text("Escreva aqui…").font(.system(size: 16.5, design: .serif)).foregroundStyle(Palette.muted.opacity(0.7))
                    .padding(.top, 7).allowsHitTesting(false).accessibilityHidden(true)
            }
        }
    }
}

private struct EditorToolbar: View {
    let workspace: Workspace
    private var notebook: Notebook { workspace.notebook }

    var body: some View {
        let editor = notebook.editor
        HStack(spacing: 6) {
            ToolButton(title: "Negrito", symbol: "bold", help: "Negrito (⌘B)", isFilled: true) { workspace.bodyEditor.toggleEmphasis("**") }
            ToolButton(title: "Itálico", symbol: "italic", help: "Itálico (⌘I)", isFilled: true) { workspace.bodyEditor.toggleEmphasis("*") }
            Menu {
                Button("Adicionar imagem…") { workspace.run { await $0.addImage() } }
                Button("Colar imagem") { workspace.pasteImageFromClipboard() }
            } label: { Image(systemName: "photo").font(.system(size: 14)) }
                .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().frame(width: 32, height: 30)
                .background(Palette.control, in: .rect(cornerRadius: 8)).help("Imagens").accessibilityLabel("Imagens")
            Button(editor.isPreviewing ? "Editar" : "Visualizar") { notebook.togglePreview() }.buttonStyle(CadernoButtonStyle()).fixedSize()
            Spacer(minLength: 4)
            ToolButton(title: editor.favorite ? "Retirar dos favoritos" : "Favoritar", symbol: editor.favorite ? "star.fill" : "star") { editor.favorite.toggle() }
            ToolButton(title: "Expandir escrita", symbol: "arrow.up.left.and.arrow.down.right", help: "Expandir escrita (⌃⌘E)") { notebook.toggleExpanded() }
            ToolButton(title: "Modo Carta", symbol: "doc.plaintext", help: "Modo Carta (⌃⌘L)") { notebook.toggleLetter() }
            Menu {
                Button("Salvar em PDF…") { workspace.run { await $0.exportPDF() } }
                Button("Exportar em Markdown…") { workspace.run { await $0.exportNote() } }
            } label: { Image(systemName: "square.and.arrow.up").font(.system(size: 14)) }
                .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().frame(width: 32, height: 30).tint(Palette.ink)
                .help("Salvar em PDF ou Markdown").accessibilityLabel("Exportar nota")
            ToolButton(title: "Excluir nota", symbol: "trash") { workspace.run { await $0.deleteNote() } }.disabled(editor.entryID == nil)
                .opacity(editor.entryID == nil ? 0.35 : 1)
            VersionLink(workspace: workspace, label: AppIdentity.shortVersionLabel).lineLimit(1).fixedSize().padding(.leading, 2)
        }.padding(.horizontal, 14).frame(height: Metrics.barHeight)
    }
}

/// Barra do modo expandido. O título aparece aqui só fora da Carta, que já o mostra na página.
private struct WritingBar: View {
    let workspace: Workspace

    var body: some View {
        let notebook = workspace.notebook, isLetter = notebook.writingMode == .letter
        ZStack {
            if !isLetter {
                Text(notebook.editor.title.isEmpty ? "Sem título" : notebook.editor.title).fontWeight(.medium).foregroundStyle(Palette.muted)
                    .lineLimit(1).padding(.horizontal, 330)
            }
            HStack(spacing: 8) {
                Spacer()
                Button(notebook.editor.isPreviewing ? "Editar" : "Visualizar") { notebook.togglePreview() }.help("Alternar a visualização")
                if isLetter {
                    Button(workspace.letterStyle.isJustified ? "Alinhar à esquerda" : "Justificar") { workspace.letterStyle.toggleJustified() }
                        .help("Muda só a aparência na tela, não o texto da nota")
                }
                Button(isLetter ? "Largura ampla" : "Modo Carta") { notebook.toggleLetter() }.help("⌃⌘L")
                Button("Voltar ao caderno") { notebook.toggleExpanded() }.help("⌃⌘E ou Esc")
            }.buttonStyle(CadernoButtonStyle())
        }.padding(.leading, Metrics.windowControlsWidth).padding(.trailing, 14).frame(height: Metrics.barHeight)
    }
}

/// Título e a linha discreta de coleção, etiquetas e datas.
private struct NoteHeader: View {
    let workspace: Workspace
    @FocusState private var focus: FocusTarget?
    private var notebook: Notebook { workspace.notebook }

    var body: some View {
        @Bindable var editor = notebook.editor
        VStack(alignment: .leading, spacing: 10) {
            TitleField(text: $editor.title, focusRequest: notebook.focusRequest.flatMap { $0.target == .title ? $0.number : nil },
                       onSubmit: workspace.bodyEditor.focus) { workspace.run { await $0.escape() } }
            HStack(spacing: 8) {
                collectionMenu
                TextField("#etiquetas, separadas por vírgula", text: $editor.tagsText).textFieldStyle(.plain)
                    .padding(.horizontal, 10).frame(height: 24).background(Palette.control, in: .capsule)
                    .frame(minWidth: 120, maxWidth: 300).focused($focus, equals: .tags).accessibilityLabel("Etiquetas")
            }.font(.system(size: 12))
            Text(editor.dates).font(.system(size: 11)).foregroundStyle(Palette.muted).lineLimit(1)
        }
        .padding(.bottom, 16)
        .onChange(of: notebook.focusRequest?.number) { applyFocus() }.onAppear { applyFocus() }
    }

    private func applyFocus() {
        if notebook.focusRequest?.target == .tags { focus = .tags }
    }

    /// O menu do sistema não encurta o rótulo; um nome longo empurraria as etiquetas.
    private func short(_ label: String) -> String { label.count > 24 ? label.prefix(23) + "…" : label }

    private var collectionMenu: some View {
        let options = notebook.collectionOptions
        let current = options.first { $0.id == notebook.editor.collectionID } ?? options[0]
        return Menu {
            ForEach(options, id: \.label) { option in
                Toggle(option.label, isOn: Binding(get: { option.id == current.id }, set: { _ in notebook.chooseCollection(option.id) }))
            }
        } label: { Text(short(current.label)) }
            .menuStyle(.borderlessButton).fixedSize()
            .padding(.horizontal, 8).frame(height: 24).background(Palette.control, in: .capsule)
            .help("Coleção da nota").accessibilityLabel("Coleção: \(current.label)")
    }
}

private struct EditorFooter: View {
    let workspace: Workspace

    var body: some View {
        let editor = workspace.notebook.editor
        let canSave = editor.isDirty || editor.entryID == nil
        HStack(spacing: 16) {
            Text(NoteText.wordCountLabel(editor.wordCount))
            if !editor.attachments.isEmpty {
                let count = editor.attachments.count
                Text("\(count) \(count == 1 ? "imagem" : "imagens") · \(NoteText.imageSize(editor.attachments.reduce(0) { $0 + $1.data.count }))")
            }
            Spacer()
            if workspace.notebook.writingMode != .normal { Text("Esc para sair") }
            if editor.isDirty {
                Button("Descartar alterações") { workspace.run { $0.discardChanges() } }.buttonStyle(CadernoButtonStyle())
            }
            if canSave {
                Button("Salvar  ⌘S") { workspace.run { _ = await $0.saveNote() } }.buttonStyle(CadernoButtonStyle(prominent: true))
            } else {
                HStack(spacing: 6) { Text("Salvo"); Image(systemName: "checkmark.circle").foregroundStyle(Palette.accent) }
            }
        }.font(.system(size: 11.5)).foregroundStyle(Palette.muted).padding(.horizontal, 16).frame(height: Metrics.footerHeight)
    }
}
