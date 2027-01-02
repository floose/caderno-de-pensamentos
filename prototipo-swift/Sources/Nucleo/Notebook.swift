import Cofre
import Foundation
import Observation

public enum WritingMode: Sendable { case normal, expanded, letter }
public enum FocusTarget: Sendable { case title, tags, body, search }

/// Estado do aplicativo: base aberta, lista, rascunho e modos de tela.
///
/// Cada ação do usuário passa por `perform`, que espera uma gravação terminar e descarta
/// pedidos feitos durante outra ação.
@MainActor @Observable public final class Notebook {
    public internal(set) var document: Document?
    public internal(set) var fileName = ""
    /// Calculado a cada revisão salva; o rascunho não conta.
    public internal(set) var usage = VaultUsage(bytes: 0)
    public var query = NoteQuery()
    public internal(set) var writingMode = WritingMode.normal
    /// Cada pedido de foco tem um número, para repetir o mesmo destino.
    public internal(set) var focusRequest: (target: FocusTarget, number: Int)?
    public private(set) var isBusy = false
    /// Gravação em segundo plano; a edição continua liberada.
    private(set) var isSaving = false
    public internal(set) var activity: String?
    public let editor = NoteEditor()

    @ObservationIgnored let environment: AppEnvironment
    @ObservationIgnored let openVaults: OpenVaults
    @ObservationIgnored let preferences: Preferences
    @ObservationIgnored public weak var dialogs: (any Dialogs)?
    /// Desenha as páginas; fica na interface, que conhece as fontes.
    @ObservationIgnored public var renderPDF: ((PrintableNote) throws -> Data)?
    @ObservationIgnored var session: VaultSession?
    @ObservationIgnored var attachments: [Attachment] = []
    @ObservationIgnored private var searchTexts: [String: String] = [:]

    /// `openVaults` é comum a todas as janelas.
    public init(environment: AppEnvironment, openVaults: OpenVaults) {
        self.environment = environment
        self.openVaults = openVaults
        preferences = Preferences(folder: environment.preferencesFolder)
    }

    public var isOpen: Bool { document != nil }

    /// Falso só enquanto uma ação pede a atenção do usuário ou prepara a base.
    public var acceptsActions: Bool { !isBusy || isSaving }

    /// Executa uma ação por vez; devolve nil se outra estiver em andamento.
    @discardableResult
    public func perform<Result>(_ action: (Notebook) async -> Result) async -> Result? {
        // Sem a espera, um clique ou ⌘Q logo depois de ⌘S seria ignorado.
        while isSaving { try? await Task.sleep(for: .milliseconds(10)) }
        guard !isBusy else { return nil }
        isBusy = true
        defer { isBusy = false }
        return await action(self)
    }

    /// Grava fora da tela principal. A base aberta não pode mudar até terminar, pois `perform` segura as ações.
    func persist(_ snapshot: Snapshot) async throws {
        guard let session else { throw VaultError.sessionClosed }
        isSaving = true
        defer { isSaving = false }
        try await Task.detached(priority: .userInitiated) { try session.save(snapshot) }.value
    }

    // MARK: Lista

    public var visibleEntries: [Entry] {
        guard let document else { return [] }
        return query.apply(to: document.entries, searchText: searchText)
    }

    /// Guarda o texto de busca em memória: normalizar tudo a cada tecla seria lento.
    private func searchText(_ entry: Entry) -> String {
        if let text = searchTexts[entry.id] { return text }
        let collection = document?.collections.first { $0.id == entry.collectionID }?.name ?? ""
        let text = ([entry.title, entry.body, collection] + entry.tags).joined(separator: " ").casefolded
        searchTexts[entry.id] = text
        return text
    }

    /// Etiquetas em uso com a quantidade de notas, sem distinguir maiúsculas.
    public var tagCounts: [(tag: String, count: Int)] {
        var counts: [String: (tag: String, count: Int)] = [:]
        for entry in document?.entries ?? [] {
            for key in Set(entry.tags.map(\.casefolded)) {
                let tag = entry.tags.last { $0.casefolded == key } ?? key
                counts[key] = (tag, (counts[key]?.count ?? 0) + 1)
            }
        }
        return counts.values.sorted { $0.tag.localizedStandardCompare($1.tag) == .orderedAscending }
    }

    public var collectionCounts: [String: Int] {
        (document?.entries ?? []).reduce(into: [:]) { $0[$1.collectionID, default: 0] += 1 }
    }

    /// Notas criadas em cada dia local.
    public var dayCounts: [Date: Int] {
        (document?.entries ?? []).reduce(into: [:]) { counts, entry in
            if let day = NoteDates.createdDay(entry) { counts[day, default: 0] += 1 }
        }
    }

    /// Dia em que o calendário abre: filtro, nota ativa, criação mais recente ou hoje.
    public var calendarStart: Date {
        query.day ?? activeEntry.flatMap(NoteDates.createdDay)
            ?? (document?.entries ?? []).compactMap(NoteDates.createdDay).max() ?? Calendar.current.startOfDay(for: Date())
    }

    public func toggleCollection(_ id: String) { query.collectionID = query.collectionID == id ? nil : id }

    public func toggleTag(_ tag: String) { query.tag = query.tag?.casefolded == tag.casefolded ? nil : tag }

    var activeEntry: Entry? { document?.entries.first { $0.id == editor.entryID } }

    // MARK: Coleções com rótulo único

    /// Opções do seletor; nomes repetidos recebem um número.
    public var collectionOptions: [(id: String?, label: String)] {
        guard let collections = document?.collections, !collections.isEmpty else { return [(nil, "Geral")] }
        let totals = collections.reduce(into: [String: Int]()) { $0[$1.name, default: 0] += 1 }
        var seen: [String: Int] = [:]
        return collections.map { item in
            guard totals[item.name] ?? 0 > 1 else { return (item.id, item.name) }
            seen[item.name, default: 0] += 1
            return (item.id, "\(item.name) · \(seen[item.name]!)")
        }
    }

    public func chooseCollection(_ id: String?) { editor.collectionID = id }

    // MARK: Modos de escrita

    public func toggleExpanded() {
        guard isOpen else { return }
        writingMode = writingMode == .normal ? .expanded : .normal
        if writingMode != .normal { requestFocus(.body) }
    }

    /// Alterna a Carta no modo expandido; fora dele, expande já em Carta.
    public func toggleLetter() {
        guard isOpen else { return }
        writingMode = writingMode == .letter ? .expanded : .letter
        requestFocus(.body)
    }

    public func togglePreview() {
        guard isOpen else { return }
        editor.isPreviewing.toggle()
        if !editor.isPreviewing { requestFocus(.body) }
    }

    public func focusBody() {
        guard isOpen else { return }
        editor.isPreviewing = false
        requestFocus(.body)
    }

    public func focusSearch() {
        guard isOpen else { return }
        writingMode = .normal
        requestFocus(.search)
    }

    /// Foca um campo, saindo antes do modo expandido se ele estiver oculto.
    func requestFocus(_ target: FocusTarget) {
        if target == .title || target == .tags { writingMode = .normal }
        focusRequest = (target, (focusRequest?.number ?? 0) + 1)
    }

    // MARK: Estado da base

    /// Publica a revisão salva para a lista e descarta textos de busca antigos.
    func publish(_ snapshot: Snapshot) {
        document = snapshot.document
        attachments = snapshot.attachments
        usage = VaultUsage(bytes: snapshot.contentSize)
        searchTexts = [:]
    }

    /// Carrega no editor a nota indicada ou um rascunho vazio.
    func loadEditor(_ id: String?, newCollectionID: String? = nil) {
        let entry = document?.entries.first { $0.id == id }
        let identifiers = Set(entry?.attachments ?? [])
        editor.load(entry, collectionID: entry?.collectionID ?? newCollectionID ?? document?.collections.first?.id,
                    attachments: attachments.filter { identifiers.contains($0.id) })
    }

    /// Ativa uma base já aberta e solta os dados da anterior.
    func activate(_ session: VaultSession) throws {
        let snapshot = try session.snapshot
        release()
        self.session = session
        openVaults.register(session.url, for: self)
        fileName = session.url.lastPathComponent
        publish(snapshot)
        loadEditor(NoteQuery().apply(to: snapshot.document.entries, searchText: { _ in "" }).first?.id)
    }

    /// Sem rascunho nem ação em andamento.
    public var canCloseNow: Bool { !isBusy && !editor.isDirty }

    /// Fecha a base sem perguntar; não faz nada se houver rascunho ou ação em andamento.
    public func closeNow() {
        if canCloseNow { release() }
    }

    /// Fecha a sessão e solta conteúdo, filtros e modos. Só chamar depois de resolver o rascunho.
    func release() {
        session?.close()
        openVaults.remove(self)
        session = nil
        document = nil
        attachments = []
        usage = VaultUsage(bytes: 0)
        searchTexts = [:]
        fileName = ""
        query = NoteQuery()
        writingMode = .normal
        editor.load(nil, collectionID: nil, attachments: [])
    }
}
