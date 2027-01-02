import Cofre
import Foundation

/// Fluxos das notas, coleções e imagens.
extension Notebook {
    // MARK: Rascunho

    /// Resolve alterações pendentes; falso se o usuário cancelar ou o salvamento falhar.
    public func resolveDraft() async -> Bool {
        guard isOpen, editor.isDirty else { return true }
        switch await dialogs?.unsavedChanges() ?? .cancel {
        case .save:
            guard await saveNote() else { return false }
            // O usuário pode ter digitado durante a gravação.
            return await resolveDraft()
        case .discard: discardChanges(); return true
        case .cancel: return false
        }
    }

    /// Volta ao último conteúdo salvo ou esvazia o rascunho novo.
    public func discardChanges() {
        guard isOpen else { return }
        loadEditor(editor.entryID, newCollectionID: editor.savedCollectionID)
    }

    /// Esc sai do modo expandido; fora dele, oferece salvar o rascunho.
    public func escape() async {
        guard isOpen else { return }
        if writingMode != .normal { writingMode = .normal } else { _ = await resolveDraft() }
    }

    public func selectNote(_ id: String) async {
        guard id != editor.entryID, await resolveDraft() else { return }
        loadEditor(id)
    }

    public func newNote(in collectionID: String? = nil) async {
        guard isOpen, await resolveDraft() else { return }
        loadEditor(nil, newCollectionID: collectionID ?? editor.collectionID)
        requestFocus(writingMode == .normal ? .title : .body)
    }

    // MARK: Salvar e excluir

    /// Salva sem mudar a tela. Em erro, o rascunho continua no editor.
    @discardableResult public func saveNote() async -> Bool {
        guard let document else { return false }
        if editor.entryID != nil && !editor.isDirty { return true }
        let title = editor.title.trimmed
        guard !title.isEmpty else {
            await alert("Título necessário", "Dê um título à nota antes de salvar.")
            requestFocus(.title)
            return false
        }
        guard !editor.tags.contains(where: { $0.unicodeScalars.count > VaultLimits.tagLength }) else {
            await alert("Hashtag inválida", "Cada hashtag pode ter até \(VaultLimits.tagLength) caracteres.")
            requestFocus(.tags)
            return false
        }
        let (snapshot, entry) = draftSnapshot(document, title: title)
        let draft = editor.draft
        do {
            try await persist(snapshot)
        } catch VaultError.durabilityUncertain {
            finishSaving(snapshot, entry, draft)
            await alert("Gravação incerta", "A alteração está visível no arquivo, mas a confirmação de durabilidade falhou. "
                + "Não repita a edição; confira a base antes de fechar o aplicativo.")
            return false
        } catch {
            await explain(error, "Não foi possível salvar", "O rascunho continua no editor. A base pode ter mudado ou estar indisponível.")
            return false
        }
        finishSaving(snapshot, entry, draft)
        return true
    }

    private func finishSaving(_ snapshot: Snapshot, _ entry: Entry, _ draft: NoteEditor.Draft) {
        publish(snapshot)
        editor.markSaved(entry, from: draft)
    }

    /// Monta a revisão com a nota do editor, sem tocar nas demais notas e imagens.
    private func draftSnapshot(_ current: Document, title: String) -> (Snapshot, Entry) {
        var document = current
        if document.collections.isEmpty {
            document.collections.append(NoteCollection(id: UUID().uuidString.lowercased(), name: "Geral"))
        }
        let collection = document.collections.first { $0.id == editor.collectionID } ?? document.collections[0]
        let now = UTCDate.format(Date())
        let index = document.entries.firstIndex { $0.id == editor.entryID }
        let previous = Set(index.map { document.entries[$0].attachments } ?? [])
        var entry = index.map { document.entries[$0] } ?? Entry(
            id: UUID().uuidString.lowercased(), title: title, body: "", collectionID: collection.id, tags: [],
            createdAt: now, updatedAt: now, publishedAt: nil, favorite: false, attachments: []
        )
        entry.title = title
        entry.body = editor.body
        entry.collectionID = collection.id
        entry.tags = editor.tags
        entry.favorite = editor.favorite
        entry.updatedAt = now
        entry.attachments = editor.attachments.map(\.id)
        if let index { document.entries[index] = entry } else { document.entries.append(entry) }
        document.attachments.removeAll { previous.contains($0.id) }
        document.attachments += editor.attachments.map {
            AttachmentDescriptor(id: $0.id, entryID: entry.id, filename: $0.name, mediaType: $0.mediaType)
        }
        return (Snapshot(document: document, attachments: attachments.filter { !previous.contains($0.id) } + editor.attachments), entry)
    }

    public func deleteNote() async {
        guard activeEntry != nil, await resolveDraft(), let entry = activeEntry, var document else { return }
        guard await dialogs?.confirm("Excluir nota", "Excluir “\(entry.title)” e seus anexos desta base? O Caderno não poderá desfazer a ação.",
                                     action: "Excluir nota", cancelByDefault: false) == true else { return }
        let removed = Set(entry.attachments)
        document.entries.removeAll { $0.id == entry.id }
        document.attachments.removeAll { removed.contains($0.id) }
        let snapshot = Snapshot(document: document, attachments: attachments.filter { !removed.contains($0.id) })
        do {
            try await persist(snapshot)
            finishDeletion(snapshot)
        } catch VaultError.durabilityUncertain {
            finishDeletion(snapshot)
            await alert("Gravação incerta", "A exclusão está visível no arquivo, mas a confirmação de durabilidade falhou. "
                + "Confira a base antes de fechar o aplicativo.")
        } catch {
            await explain(error, "Não foi possível confirmar a exclusão",
                          "A base pode ter mudado ou estar indisponível. Reabra e confira antes de tentar novamente.")
        }
    }

    private func finishDeletion(_ snapshot: Snapshot) {
        publish(snapshot)
        loadEditor(visibleEntries.first?.id)
    }

    public func exportNote() async {
        guard isOpen else { return }
        let title = editor.title.trimmed
        guard !title.isEmpty else {
            await alert("Título necessário", "Dê um título à nota antes de exportar.")
            return requestFocus(.title)
        }
        guard await dialogs?.confirm("Exportar nota", "Tem certeza de que deseja exportar a nota para fora do cofre?",
                                     action: "Exportar", cancelByDefault: true) == true,
              let target = await chooseFile(.save, "Exportar nota", kind: .markdown, name: NoteExport.safeStem(title)) else { return }
        do {
            try NoteExport.writeMarkdown(to: target, title: title, body: editor.body)
            await alert("Nota exportada", "Arquivo criado: \(target.lastPathComponent)")
        } catch {
            await alert("Não foi possível exportar a nota", "Verifique a pasta escolhida e tente novamente.")
        }
    }

    /// Salva a nota como está na tela em PDF, com o título como nome do arquivo.
    public func exportPDF() async {
        guard isOpen, let renderPDF else { return }
        let title = editor.title.trimmed
        guard !title.isEmpty else {
            await alert("Título necessário", "Dê um título à nota antes de salvar em PDF.")
            return requestFocus(.title)
        }
        let segments = MarkdownPreview.render(editor.body)
        // O aviso substitui o texto que não cabe na visualização; o PDF sairia incompleto.
        guard !segments.contains(where: { $0.styles.contains(.notice) }) else {
            return await alert("Nota grande demais para PDF", "Exporte a nota em Markdown ou divida o texto.")
        }
        guard let target = await chooseFile(.save, "Salvar em PDF. O arquivo fica fora do cofre, sem a proteção da senha.",
                                            kind: .pdf, name: NoteExport.safeStem(title)) else { return }
        let images = editor.attachments.map { PrintableNote.Picture(name: $0.name, data: $0.data) }
        do {
            try NoteExport.write(renderPDF(PrintableNote(title: title, segments: segments, images: images)), to: target)
            await alert("PDF salvo", "\(target.lastPathComponent) foi salvo na pasta \(target.deletingLastPathComponent().lastPathComponent).")
        } catch {
            await alert("Não foi possível salvar o PDF", "Verifique a pasta escolhida e tente novamente. A nota não foi alterada.")
        }
    }

    // MARK: Coleções

    public func addCollection() async {
        guard isOpen, await resolveDraft(),
              let name = await askCollectionName("Nova coleção", "Nome da coleção:", action: "Criar"), var document else { return }
        document.collections.append(NoteCollection(id: UUID().uuidString.lowercased(), name: name))
        await saveCollections(document, "Não foi possível criar",
                              "A coleção não foi salva. A base pode ter mudado ou estar indisponível.")
    }

    /// Renomeia preservando o identificador, e portanto as notas da coleção.
    public func renameCollection(_ id: String) async {
        guard await resolveDraft(), var document, let index = document.collections.firstIndex(where: { $0.id == id }),
              let name = await askCollectionName("Renomear coleção", "Novo nome da coleção:", action: "Renomear",
                                                 current: document.collections[index]) else { return }
        document.collections[index].name = name
        await saveCollections(document, "Não foi possível renomear", "A coleção não foi renomeada.")
    }

    private func askCollectionName(_ title: String, _ message: String, action: String, current: NoteCollection? = nil) async -> String? {
        guard let name = await dialogs?.text(title, message, action: action, initial: current?.name ?? "")?.trimmed else { return nil }
        guard !name.isEmpty, name.unicodeScalars.count <= VaultLimits.nameLength else {
            await alert("Nome inválido", "Informe um nome de até \(VaultLimits.nameLength) caracteres.")
            return nil
        }
        guard !(document?.collections ?? []).contains(where: { $0.id != current?.id && $0.name.casefolded == name.casefolded }) else {
            await alert("Coleção existente", "Já existe uma coleção chamada “\(name)”.")
            return nil
        }
        return name
    }

    private func saveCollections(_ document: Document, _ title: String, _ message: String) async {
        let snapshot = Snapshot(document: document, attachments: attachments)
        do {
            try await persist(snapshot)
            publish(snapshot)
        } catch VaultError.durabilityUncertain {
            publish(snapshot)
            await alert("Gravação incerta", "A coleção está visível na base; confira o arquivo antes de fechar.")
        } catch {
            await explain(error, title, message)
        }
    }

    // MARK: Imagens do rascunho

    public func addImage() async {
        guard isOpen, let url = await chooseFile(.open, "Escolher imagem", kind: .image) else { return }
        await addImage(from: url)
    }

    /// Inclui um arquivo no rascunho; só é gravado ao salvar a nota.
    public func addImage(from url: URL) async {
        guard isOpen else { return }
        guard environment.allowsInTestProfile(url), let image = try? Images.load(url), fits(image) else {
            return await alert("Imagem não adicionada", "Escolha uma imagem PNG, JPEG, GIF ou WebP válida dentro dos limites do cofre.")
        }
        editor.attachments.append(image)
    }

    /// Anexa a imagem copiada, ou explica que não há imagem se `data` for nil.
    public func pasteImage(_ data: Data?) async {
        guard isOpen else { return }
        guard let data else {
            return await alert("Imagem não encontrada", "Copie uma imagem PNG ou TIFF e tente colá-la novamente.")
        }
        guard let image = try? Images.fromClipboard(data), fits(image) else {
            return await alert("Imagem não adicionada", "A imagem copiada é inválida ou excede os limites do cofre.")
        }
        editor.attachments.append(image)
    }

    private func fits(_ image: Attachment) -> Bool {
        let replaced = Set(activeEntry?.attachments ?? [])
        let others = attachments.filter { !replaced.contains($0.id) }
        return (others + editor.attachments).reduce(image.data.count) { $0 + $1.data.count } <= VaultLimits.content
    }

    public func renameImage(_ id: String) async {
        guard let index = editor.attachments.firstIndex(where: { $0.id == id }),
              let name = await dialogs?.text("Renomear imagem", "Informe o novo nome. A extensão será mantida.",
                                             action: "Renomear", initial: editor.attachments[index].name) else { return }
        guard let renamed = try? Images.rename(editor.attachments[index], to: name) else {
            return await alert("Nome de imagem inválido",
                               "Informe um nome simples de até 255 caracteres e mantenha a extensão do formato da imagem.")
        }
        editor.attachments[index] = renamed
    }

    public func removeImage(_ id: String) async {
        guard editor.attachments.contains(where: { $0.id == id }),
              await dialogs?.confirm("Remover imagem", "Tem certeza de que deseja remover a imagem desta nota?",
                                     action: "Remover", cancelByDefault: true) == true else { return }
        editor.attachments.removeAll { $0.id == id }
    }

    // MARK: Erros

    /// Explica limites excedidos; outros erros usam o texto da ação.
    private func explain(_ error: any Error, _ title: String, _ message: String) async {
        guard case VaultError.capacityExceeded(let reason, let actual, let limit) = error else { return await alert(title, message) }
        await alert("Limite do caderno excedido", CapacityMessage.text(reason, actual: actual, limit: limit))
    }
}

enum CapacityMessage {
    static func text(_ reason: CapacityReason, actual: Int?, limit: Int?) -> String {
        var message = switch reason {
        case .content:
            "O caderno ultrapassa o limite de \(VaultLimits.content / 1_000_000) MB de textos e imagens. Reduza os textos ou remova imagens e tente salvar novamente."
        case .structure:
            "A organização interna do caderno excede seu limite adicional. Esse limite é separado do orçamento de textos e imagens. "
                + "Reduza metadados ou simplifique os textos e tente novamente."
        case .attachment: "As imagens são grandes demais. Remova imagens ou use arquivos menores."
        case .items:
            "O caderno atingiu a quantidade máxima de itens internos. Notas, etiquetas e imagens contam juntas nesse limite, "
                + "separado dos \(VaultLimits.content / 1_000_000) MB. Remova etiquetas ou imagens, ou continue em outra base."
        default: "O tamanho total do caderno excede o limite permitido. Reduza seu conteúdo."
        }
        if let actual, let limit {
            message += "\n\nTamanho proposto neste limite: \(NoteText.grouped(String(actual), separator: " ")) bytes. "
                + "Limite: \(NoteText.grouped(String(limit), separator: " ")) bytes."
        }
        return message + "\n\nEsta tentativa não alterou o arquivo. O conteúdo do editor foi mantido."
    }
}
