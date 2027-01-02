import Nucleo
import SwiftUI

/// Biblioteca, coleções e etiquetas. Cada item liga ou desliga um filtro.
struct SidebarView: View {
    let workspace: Workspace
    private var notebook: Notebook { workspace.notebook }

    var body: some View {
        @Bindable var workspace = workspace
        let entries = notebook.document?.entries ?? []
        let counts = notebook.collectionCounts
        VStack(alignment: .leading, spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 1) {
                    header("BIBLIOTECA")
                    SidebarRow(title: "Todas as notas", symbol: "tray.full", count: entries.count,
                               isSelected: !notebook.query.isFiltering) { notebook.query.clear() }
                    SidebarRow(title: "Favoritas", symbol: "star", count: entries.count { $0.favorite },
                               isSelected: notebook.query.favoritesOnly) { notebook.query.favoritesOnly.toggle() }
                    SidebarRow(title: notebook.query.day.map { "Dia \(NoteDates.day($0))" } ?? "Calendário", symbol: "calendar",
                               isSelected: notebook.query.day != nil) { workspace.isCalendarShown = true }
                        .popover(isPresented: $workspace.isCalendarShown, arrowEdge: .trailing) { CalendarView(workspace: workspace) }
                    collectionsHeader
                    ForEach(notebook.document?.collections ?? []) { collection in
                        SidebarRow(title: collection.name, symbol: "folder", count: counts[collection.id] ?? 0,
                                   isSelected: notebook.query.collectionID == collection.id) { notebook.toggleCollection(collection.id) }
                            .contextMenu {
                                Button("Renomear…") { workspace.run { await $0.renameCollection(collection.id) } }
                                Button("Nova nota nesta coleção") { workspace.run { await $0.newNote(in: collection.id) } }
                            }
                    }
                    tags
                }.padding(.bottom, 12)
            }
            Palette.line.frame(height: 1)
            BaseStatus(workspace: workspace)
        }.padding(.top, 34).background(Palette.sidebar)
    }

    private func header(_ title: String) -> some View {
        Text(title).font(.system(size: 11, weight: .semibold)).foregroundStyle(Palette.muted)
            .padding(.leading, 18).padding(.top, 16).padding(.bottom, 5).accessibilityAddTraits(.isHeader)
    }

    private var collectionsHeader: some View {
        HStack(spacing: 6) {
            header("COLEÇÕES")
            Text("⌘K").font(.system(size: 10)).foregroundStyle(Palette.muted).padding(.top, 10)
            Spacer()
            Button { workspace.run { await $0.addCollection() } } label: {
                Image(systemName: "plus").font(.system(size: 11, weight: .semibold)).frame(width: 22, height: 20).contentShape(.rect)
            }.buttonStyle(.plain).padding(.top, 10).padding(.trailing, 16).help("Nova coleção").accessibilityLabel("Nova coleção")
        }
    }

    @ViewBuilder private var tags: some View {
        let counts = notebook.tagCounts
        if !counts.isEmpty {
            header("ETIQUETAS")
            ForEach(counts, id: \.tag) { item in
                SidebarRow(title: item.tag, symbol: "number", count: item.count,
                           isSelected: notebook.query.tag?.caseInsensitiveCompare(item.tag) == .orderedSame) { notebook.toggleTag(item.tag) }
            }
        }
    }
}

private struct SidebarRow: View {
    let title: String
    let symbol: String
    var count: Int?
    let isSelected: Bool
    let action: () -> Void
    @State private var isHovered = false

    var body: some View {
        Button(action: action) {
            HStack(spacing: 9) {
                Image(systemName: symbol).font(.system(size: 13)).foregroundStyle(Palette.accent).frame(width: 18)
                Text(title).lineLimit(1).truncationMode(.tail)
                Spacer(minLength: 4)
                if let count { Text("\(count)").font(.system(size: 12)).foregroundStyle(Palette.muted).monospacedDigit() }
            }
            .fontWeight(isSelected ? .semibold : .regular).padding(.horizontal, 9).frame(height: 29)
            .background(isSelected ? Palette.control : isHovered ? Palette.control.opacity(0.5) : .clear, in: .rect(cornerRadius: 7))
            .contentShape(.rect)
        }
        .buttonStyle(.plain).padding(.horizontal, 10).onHover { isHovered = $0 }
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }
}

/// Estado da base e as ações sobre o arquivo.
private struct BaseStatus: View {
    let workspace: Workspace

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: "lock.open").foregroundStyle(Palette.accent)
            VStack(alignment: .leading, spacing: 2) {
                Text(workspace.notebook.fileName).fontWeight(.semibold).lineLimit(1).truncationMode(.middle)
                UsageIndicator(usage: workspace.notebook.usage)
            }.font(.system(size: 12))
            Spacer(minLength: 0)
            Menu {
                Button("Exportar backup…") { workspace.run { await $0.exportBackup() } }
                Button("Restaurar backup…") { workspace.run { await $0.restoreBackup() } }
                Button("Alterar senha…") { workspace.run { await $0.changePassword() } }
                Divider()
                Button("Fechar base") { workspace.run { _ = await $0.closeVault() } }
            } label: { Image(systemName: "ellipsis.circle").font(.system(size: 15)) }
                .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().help("Backup, senha e fechar base")
                .accessibilityLabel("Ações da base")
        }.padding(.horizontal, 16).frame(height: 66)
    }
}

/// Espaço ocupado da base, em texto e numa barra fina.
private struct UsageIndicator: View {
    let usage: VaultUsage

    var body: some View {
        let color = usage.isNearLimit ? Palette.count : Palette.accent
        VStack(alignment: .leading, spacing: 5) {
            Text(usage.label).foregroundStyle(usage.isNearLimit ? Palette.count : Palette.muted).monospacedDigit()
            GeometryReader { area in
                Capsule().fill(Palette.control)
                // Uma base quase vazia ainda mostra um ponto.
                Capsule().fill(color).frame(width: max(3, area.size.width * usage.fraction))
            }.frame(height: 3)
        }
        .contentShape(.rect).help(usage.detail)
        .accessibilityElement(children: .ignore).accessibilityLabel("Espaço usado").accessibilityValue(usage.detail)
    }
}

/// Mês com a quantidade de notas criadas em cada dia, em vermelho.
struct CalendarView: View {
    let workspace: Workspace
    @State private var month: Date?
    private var notebook: Notebook { workspace.notebook }

    private var calendar: Calendar {
        var calendar = Calendar.current
        calendar.firstWeekday = 2
        return calendar
    }

    var body: some View {
        let shown = month ?? notebook.calendarStart
        VStack(spacing: 10) {
            HStack {
                ToolButton(title: "Mês anterior", symbol: "chevron.left") { shift(shown, by: -1) }
                Text(NoteDates.month(shown)).font(.system(size: 15, weight: .semibold, design: .serif)).frame(maxWidth: .infinity)
                ToolButton(title: "Próximo mês", symbol: "chevron.right") { shift(shown, by: 1) }
            }
            grid(shown)
            Button("Limpar data") { choose(nil) }.buttonStyle(CadernoButtonStyle()).disabled(notebook.query.day == nil)
        }.padding(16).frame(width: 400)
    }

    private func grid(_ shown: Date) -> some View {
        let first = calendar.dateInterval(of: .month, for: shown)?.start ?? shown
        let blanks = (calendar.component(.weekday, from: first) + 5) % 7
        let days = calendar.range(of: .day, in: .month, for: first)?.count ?? 0
        let counts = notebook.dayCounts
        return LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 4), count: 7), spacing: 4) {
            ForEach(["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"], id: \.self) {
                Text($0).font(.system(size: 10)).foregroundStyle(Palette.muted)
            }
            ForEach(0..<blanks + days, id: \.self) { index in
                if index < blanks { Color.clear.frame(height: 30) } else if let day = calendar.date(byAdding: .day, value: index - blanks, to: first) {
                    dayButton(day, number: index - blanks + 1, count: counts[day] ?? 0)
                }
            }
        }
    }

    private func dayButton(_ day: Date, number: Int, count: Int) -> some View {
        let isSelected = notebook.query.day == day
        return Button { choose(day) } label: {
            HStack(spacing: 3) {
                Text(isSelected ? "✓ \(number)" : "\(number)")
                if count > 0 { Text("· \(count)").foregroundStyle(isSelected ? .white : Palette.count).fontWeight(.semibold) }
            }
            .font(.system(size: 12)).lineLimit(1).minimumScaleFactor(0.7).frame(maxWidth: .infinity).frame(height: 30)
            .background(isSelected ? Palette.selection : Palette.control, in: .rect(cornerRadius: 7))
            .foregroundStyle(isSelected ? .white : Palette.ink).contentShape(.rect)
        }.buttonStyle(.plain).accessibilityLabel("Dia \(number), \(count == 1 ? "1 nota" : "\(count) notas")")
    }

    private func shift(_ date: Date, by months: Int) { month = calendar.date(byAdding: .month, value: months, to: date) }

    private func choose(_ day: Date?) {
        notebook.query.day = day
        workspace.isCalendarShown = false
    }
}
