import Cofre
import Foundation

public enum SortMode: String, CaseIterable, Sendable {
    case updatedDescending, updatedAscending, createdDescending, createdAscending, titleAscending, titleDescending

    public var label: String {
        switch self {
        case .updatedDescending: "Última edição — mais recentes primeiro"
        case .updatedAscending: "Última edição — mais antigas primeiro"
        case .createdDescending: "Criação — mais recentes primeiro"
        case .createdAscending: "Criação — mais antigas primeiro"
        case .titleAscending: "Título — A–Z"
        case .titleDescending: "Título — Z–A"
        }
    }
}

/// Busca, filtros e ordem da lista. Vivem só na memória.
public struct NoteQuery: Equatable, Sendable {
    public var text = ""
    public var collectionID: String?
    public var tag: String?
    public var favoritesOnly = false
    public var day: Date?
    public var sort = SortMode.updatedDescending

    public var isFiltering: Bool { !text.isBlank || collectionID != nil || tag != nil || favoritesOnly || day != nil }

    /// Retira busca e filtros e mantém a ordem.
    public mutating func clear() { self = NoteQuery(sort: sort) }

    init(sort: SortMode = .updatedDescending) { self.sort = sort }

    /// Notas que atendem a todos os critérios, na ordem escolhida.
    func apply(to entries: [Entry], searchText: (Entry) -> String) -> [Entry] {
        let terms = text.casefolded.split(whereSeparator: \.isWhitespace).map(String.init)
        let tag = tag?.casefolded
        return sorted(entries.filter { entry in
            (collectionID == nil || entry.collectionID == collectionID)
                && (!favoritesOnly || entry.favorite)
                && (tag == nil || entry.tags.contains { $0.casefolded == tag })
                && (day == nil || NoteDates.createdDay(entry) == day)
                && (terms.isEmpty || contains(terms, in: searchText(entry)))
        })
    }

    private func contains(_ terms: [String], in text: String) -> Bool {
        terms.allSatisfy { text.range(of: $0, options: .literal) != nil }
    }

    private func sorted(_ entries: [Entry]) -> [Entry] {
        switch sort {
        case .updatedDescending: entries.sorted { $0.updatedAt > $1.updatedAt }
        case .updatedAscending: entries.sorted { $0.updatedAt < $1.updatedAt }
        case .createdDescending: entries.sorted { $0.createdAt > $1.createdAt }
        case .createdAscending: entries.sorted { $0.createdAt < $1.createdAt }
        case .titleAscending: entries.sorted { $0.title.localizedStandardCompare($1.title) == .orderedAscending }
        case .titleDescending: entries.sorted { $0.title.localizedStandardCompare($1.title) == .orderedDescending }
        }
    }
}
