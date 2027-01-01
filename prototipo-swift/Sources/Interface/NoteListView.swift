import Cofre
import Nucleo
import SwiftUI

/// Busca, ordem e lista com prévia das notas.
struct NoteListView: View {
    let workspace: Workspace
    @FocusState private var focus: Field?
    private enum Field { case search, list }
    private var notebook: Notebook { workspace.notebook }

    var body: some View {
        let entries = notebook.visibleEntries
        VStack(spacing: 0) {
            header(entries.count)
            Palette.line.frame(height: 1)
            search
            if notebook.query.isFiltering { filters }
            if entries.isEmpty { empty } else { list(entries) }
        }
        .background(Palette.list)
        .onChange(of: notebook.focusRequest?.number) { if notebook.focusRequest?.target == .search { focus = .search } }
        .onAppear { if notebook.focusRequest?.target == .search { focus = .search } }
    }

    private func header(_ count: Int) -> some View {
        HStack(spacing: 2) {
            VStack(alignment: .leading, spacing: 1) {
                Text(title).font(.system(size: 15, weight: .bold)).lineLimit(1)
                Text(count == 1 ? "1 nota" : "\(count) notas").font(.system(size: 11)).foregroundStyle(Palette.muted)
            }
            Spacer(minLength: 4)
            sortMenu
            ToolButton(title: "Novo texto", symbol: "square.and.pencil", help: "Novo texto (⌘N)") { workspace.run { await $0.newNote() } }
        }.padding(.horizontal, 14).frame(height: Metrics.barHeight)
    }

    private var title: String {
        let query = notebook.query
        if let id = query.collectionID { return notebook.document?.collections.first { $0.id == id }?.name ?? "" }
        return query.favoritesOnly ? "Favoritas" : query.tag.map { "#\($0)" } ?? "Todas as notas"
    }

    private var sortMenu: some View {
        @Bindable var notebook = notebook
        return Menu {
            Picker("Ordenar", selection: $notebook.query.sort) { ForEach(SortMode.allCases, id: \.self) { Text($0.label).tag($0) } }
                .pickerStyle(.inline)
        } label: { Image(systemName: "arrow.up.arrow.down").font(.system(size: 13)) }
            .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().frame(width: 32, height: 30)
            .help("Ordenar: \(notebook.query.sort.label)").accessibilityLabel("Ordenar notas")
    }

    private var search: some View {
        @Bindable var notebook = notebook
        return HStack(spacing: 7) {
            Image(systemName: "magnifyingglass").foregroundStyle(Palette.muted)
            TextField("Buscar  ⌘F", text: $notebook.query.text).textFieldStyle(.plain).focused($focus, equals: .search)
                .onKeyPress(.escape) { notebook.query.text = ""; return .handled }
                .accessibilityLabel("Buscar notas")
            if !notebook.query.text.isEmpty {
                Button { notebook.query.text = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(Palette.muted) }
                    .buttonStyle(.plain).accessibilityLabel("Limpar busca")
            }
        }.padding(.horizontal, 9).frame(height: 29).background(Palette.control, in: .rect(cornerRadius: 8)).padding(.horizontal, 12).padding(.vertical, 11)
    }

    /// Filtros combinados ficam sempre visíveis e podem ser retirados um a um.
    private var filters: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                if let id = notebook.query.collectionID { chip(notebook.document?.collections.first { $0.id == id }?.name ?? "") { notebook.query.collectionID = nil } }
                if notebook.query.favoritesOnly { chip("Favoritas") { notebook.query.favoritesOnly = false } }
                if let tag = notebook.query.tag { chip("#\(tag)") { notebook.query.tag = nil } }
                if let day = notebook.query.day { chip(NoteDates.day(day)) { notebook.query.day = nil } }
                Button("Limpar") { notebook.query.clear() }.buttonStyle(.plain).foregroundStyle(Palette.accent)
            }.font(.system(size: 11.5)).padding(.horizontal, 12)
        }.padding(.bottom, 9)
    }

    private func chip(_ text: String, remove: @escaping () -> Void) -> some View {
        Button(action: remove) {
            HStack(spacing: 4) { Text(text).lineLimit(1).frame(maxWidth: 130); Image(systemName: "xmark").font(.system(size: 8, weight: .bold)) }
                .padding(.horizontal, 9).frame(height: 22).background(Palette.control, in: .capsule)
        }.buttonStyle(.plain).accessibilityLabel("Retirar filtro \(text)")
    }

    private var empty: some View {
        Text(notebook.query.isFiltering ? "Nenhuma nota encontrada" : "Suas notas aparecerão aqui")
            .foregroundStyle(Palette.muted).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top).padding(.top, 24)
    }

    private func list(_ entries: [Entry]) -> some View {
        let selected = notebook.editor.entryID
        return ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(entries) { entry in
                        NoteRow(entry: entry, isSelected: entry.id == selected)
                            .onTapGesture { focus = .list; select(entry.id) }
                    }
                }.padding(.horizontal, 8).padding(.bottom, 8)
            }
            .focusable().focusEffectDisabled().focused($focus, equals: .list)
            .onMoveCommand { direction in
                guard direction == .up || direction == .down else { return }
                let index = entries.firstIndex { $0.id == selected } ?? (direction == .down ? -1 : entries.count)
                let next = index + (direction == .down ? 1 : -1)
                if entries.indices.contains(next) { select(entries[next].id) }
            }
            .onChange(of: selected) { if let selected { proxy.scrollTo(selected) } }
        }
    }

    private func select(_ id: String) { workspace.run { await $0.selectNote(id) } }
}

private struct NoteRow: View {
    let entry: Entry
    let isSelected: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 5) {
                Text(entry.title).font(.system(size: 13.5, weight: .semibold)).lineLimit(1)
                Spacer(minLength: 0)
                if entry.favorite { Image(systemName: "star.fill").font(.system(size: 9)).foregroundStyle(secondary).accessibilityLabel("Favorita") }
            }
            Text(NoteText.excerpt(entry.body)).font(.system(size: 12)).lineLimit(2, reservesSpace: true).foregroundStyle(secondary)
            HStack(spacing: 5) {
                Text(NoteDates.short(entry.updatedAt))
                if !entry.attachments.isEmpty { Text("·"); Image(systemName: "photo"); Text("\(entry.attachments.count)") }
            }.font(.system(size: 11)).foregroundStyle(secondary)
        }
        .padding(.horizontal, 12).padding(.vertical, 10).frame(maxWidth: .infinity, alignment: .leading)
        .background(isSelected ? Palette.selection : .clear, in: .rect(cornerRadius: 9))
        .overlay(alignment: .bottom) { if !isSelected { Palette.line.frame(height: 1).padding(.horizontal, 12) } }
        .foregroundStyle(isSelected ? .white : Palette.ink).contentShape(.rect)
        .accessibilityElement(children: .combine).accessibilityAddTraits(isSelected ? [.isButton, .isSelected] : .isButton)
    }

    private var secondary: Color { isSelected ? .white.opacity(0.88) : Palette.muted }
}
