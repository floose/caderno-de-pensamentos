import Cofre
import Foundation
import Observation

/// Rascunho da nota aberta, com o último estado salvo para detectar alterações.
@MainActor @Observable public final class NoteEditor {
    public var title = ""
    public var body = "" { didSet { scheduleWordCount() } }
    public var tagsText = ""
    public var favorite = false
    public internal(set) var collectionID: String?
    public internal(set) var attachments: [Attachment] = []
    public internal(set) var dates = ""
    public internal(set) var isPreviewing = false
    public private(set) var wordCount = 0
    /// Nil numa nota ainda não salva.
    public private(set) var entryID: String?
    /// Muda só quando outro conteúdo é carregado; a tela então zera cursor e desfazer.
    public private(set) var revision = 0

    private struct Saved {
        var title = "", body = "", tags: [String] = [], collectionID: String?, favorite = false, attachments: [String] = []
    }
    private var saved = Saved()
    @ObservationIgnored private var counting: Task<Void, Never>?

    /// Coleção antes das alterações do rascunho.
    var savedCollectionID: String? { saved.collectionID }

    public var tags: [String] { NoteText.parseTags(tagsText) }

    /// Verdadeiro se algo no rascunho difere do que está salvo, grafia Unicode inclusive.
    public var isDirty: Bool {
        !ExactText.same(title, saved.title) || favorite != saved.favorite || collectionID != saved.collectionID
            || tags.map(ExactText.init) != saved.tags.map(ExactText.init)
            || attachments.map(identity) != saved.attachments || !ExactText.same(body, saved.body)
    }

    private func identity(_ attachment: Attachment) -> String { attachment.id + "\0" + attachment.name }

    /// Carrega uma nota, ou um rascunho vazio se `entry` for nil.
    func load(_ entry: Entry?, collectionID: String?, attachments: [Attachment]) {
        title = entry?.title ?? ""
        body = entry?.body ?? ""
        tagsText = NoteText.tagsText(entry?.tags ?? [])
        favorite = entry?.favorite ?? false
        self.collectionID = collectionID
        isPreviewing = false
        setSaved(entry, collectionID: collectionID, attachments: attachments)
        self.attachments = attachments
        revision += 1
        counting?.cancel()
        wordCount = NoteText.wordCount(body)
    }

    /// Campos que a gravação normaliza, como estavam quando ela começou.
    struct Draft { let title: String, tagsText: String, collectionID: String?, attachments: [Attachment] }
    var draft: Draft { Draft(title: title, tagsText: tagsText, collectionID: collectionID, attachments: attachments) }

    /// Reflete a nota salva sem tocar no corpo: cursor, rolagem e desfazer continuam.
    ///
    /// O que foi editado depois do início da gravação permanece e conta como alteração.
    func markSaved(_ entry: Entry, from draft: Draft) {
        if ExactText.same(title, draft.title) { title = entry.title }
        if ExactText.same(tagsText, draft.tagsText) { tagsText = NoteText.tagsText(entry.tags) }
        if collectionID == draft.collectionID { collectionID = entry.collectionID }
        setSaved(entry, collectionID: entry.collectionID, attachments: draft.attachments)
    }

    private func setSaved(_ entry: Entry?, collectionID: String?, attachments: [Attachment]) {
        entryID = entry?.id
        dates = entry.map(NoteDates.full) ?? "Nota ainda não salva"
        saved = Saved(title: entry?.title ?? "", body: entry?.body ?? "", tags: entry?.tags ?? [], collectionID: collectionID,
                      favorite: entry?.favorite ?? false, attachments: attachments.map(identity))
    }

    /// Agrupa edições rápidas para não contar o texto a cada tecla.
    private func scheduleWordCount() {
        counting?.cancel()
        counting = Task { [weak self] in
            try? await Task.sleep(for: .milliseconds(180))
            guard !Task.isCancelled, let self else { return }
            wordCount = NoteText.wordCount(body)
        }
    }
}
