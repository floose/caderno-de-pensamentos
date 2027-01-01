import Foundation

/// Regras estritas do schema v1, iguais às do app em Python.
enum Schema {
    static let maximumItems = 100_000
    private static let maximumCollections = 10_000
    private static let maximumBody = 8 * 1024 * 1024

    private static func invalid(_ message: String) -> VaultError { .invalidVault("Schema v1 inválido: \(message)") }

    // MARK: Leitura do JSON

    /// Converte o JSON em documento, exigindo exatamente os campos conhecidos.
    static func document(from value: JSONValue) throws -> Document {
        let root = try fields(value, ["schema_version", "collections", "attachments", "entries"], "nível superior")
        guard case .integer(1)? = root["schema_version"] else { throw invalid("schema_version desconhecida") }
        return Document(
            collections: try list(root["collections"]).map(collection),
            attachments: try list(root["attachments"]).map(descriptor),
            entries: try list(root["entries"]).map(entry)
        )
    }

    /// Confere o conjunto exato de chaves de um objeto e o devolve como dicionário.
    static func fields(_ value: JSONValue, _ keys: Set<String>, _ label: String) throws -> [String: JSONValue] {
        guard case .object(let members) = value, members.count == keys.count else { throw invalid("campos de \(label)") }
        let result = Dictionary(members.map { ($0.key, $0.value) }, uniquingKeysWith: { first, _ in first })
        guard Set(result.keys) == keys else { throw invalid("campos de \(label)") }
        return result
    }

    static func list(_ value: JSONValue?) throws -> [JSONValue] {
        guard case .array(let items)? = value else { throw invalid("lista esperada") }
        return items
    }

    static func text(_ value: JSONValue?) throws -> String {
        guard case .string(let text)? = value else { throw invalid("texto esperado") }
        return text
    }

    private static func collection(_ value: JSONValue) throws -> NoteCollection {
        let item = try fields(value, ["id", "name"], "coleção")
        return NoteCollection(id: try text(item["id"]), name: try text(item["name"]))
    }

    private static func descriptor(_ value: JSONValue) throws -> AttachmentDescriptor {
        let item = try fields(value, ["id", "entry_id", "filename", "media_type"], "anexo")
        return AttachmentDescriptor(id: try text(item["id"]), entryID: try text(item["entry_id"]),
                                    filename: try text(item["filename"]), mediaType: try text(item["media_type"]))
    }

    private static func entry(_ value: JSONValue) throws -> Entry {
        let item = try fields(value, [
            "id", "title", "body_markdown", "collection_id", "tags", "created_at",
            "updated_at", "published_at", "favorite", "attachments",
        ], "entrada")
        guard case .bool(let favorite)? = item["favorite"] else { throw invalid("favorite precisa ser booleano") }
        var published: String?
        if case .null? = item["published_at"] {} else { published = try text(item["published_at"]) }
        return Entry(
            id: try text(item["id"]), title: try text(item["title"]), body: try text(item["body_markdown"]),
            collectionID: try text(item["collection_id"]), tags: try list(item["tags"]).map { try text($0) },
            createdAt: try text(item["created_at"]), updatedAt: try text(item["updated_at"]),
            publishedAt: published, favorite: favorite, attachments: try list(item["attachments"]).map { try text($0) }
        )
    }

    // MARK: Validação dos valores

    /// Valida textos, datas, IDs únicos e referências, na leitura e antes de gravar.
    static func validate(_ document: Document, _ attachments: [Attachment]) throws {
        try checkItemCount(document)
        guard document.collections.count <= maximumCollections else { throw invalid("coleções em excesso") }
        var identifiers = Set<ExactText>()
        var collections = Set<ExactText>()
        for item in document.collections {
            try claim(item.id, "collection.id", in: &identifiers)
            try check(item.name, "collection.name")
            collections.insert(ExactText(item.id))
        }
        for item in document.entries {
            try claim(item.id, "entry.id", in: &identifiers)
            guard collections.contains(ExactText(item.collectionID)) else { throw invalid("collection_id sem referência") }
            try validate(item)
        }
        try validateAttachments(document, attachments, &identifiers)
    }

    /// Conta os valores JSON do documento como o app em Python: notas, etiquetas e anexos em conjunto.
    private static func checkItemCount(_ document: Document) throws {
        let entries = document.entries.reduce(0) { $0 + 11 + $1.tags.count + $1.attachments.count }
        let count = 5 + document.collections.count * 3 + document.attachments.count * 5 + entries
        if count > maximumItems { throw VaultError.capacityExceeded(.items, actualBytes: nil, limitBytes: nil) }
    }

    private static func validate(_ entry: Entry) throws {
        try check(entry.title, "entry.title")
        try check(entry.body, "entry.body_markdown", allowsEmpty: true, maximum: maximumBody)
        for tag in entry.tags { try check(tag, "entry.tags", maximum: VaultLimits.tagLength) }
        guard Set(entry.tags.map(ExactText.init)).count == entry.tags.count else { throw invalid("tags duplicadas") }
        guard UTCDate.parse(entry.createdAt) != nil, UTCDate.parse(entry.updatedAt) != nil,
              entry.publishedAt.map({ UTCDate.parse($0) != nil }) ?? true else { throw invalid("data/hora inválida") }
    }

    /// Exige correspondência exata entre notas, descritores e dados binários.
    private static func validateAttachments(_ document: Document, _ attachments: [Attachment],
                                            _ identifiers: inout Set<ExactText>) throws {
        var owners: [ExactText: AttachmentDescriptor] = [:]
        for item in document.attachments {
            try claim(item.id, "attachment.id", in: &identifiers)
            try checkFile(item)
            owners[ExactText(item.id)] = item
        }
        var references = 0
        for entry in document.entries {
            for ident in entry.attachments {
                guard let owner = owners[ExactText(ident)], ExactText.same(owner.entryID, entry.id) else {
                    throw invalid("anexo sem descritor ou de outra entrada")
                }
            }
            guard Set(entry.attachments.map(ExactText.init)).count == entry.attachments.count else {
                throw invalid("referência de anexo duplicada")
            }
            references += entry.attachments.count
        }
        guard references == owners.count, attachments.count == owners.count,
              Set(attachments.map { ExactText($0.id) }).count == owners.count else {
            throw invalid("anexos não correspondem aos descritores")
        }
        for item in attachments {
            guard let owner = owners[ExactText(item.id)], ExactText.same(owner.filename, item.name),
                  ExactText.same(owner.mediaType, item.mediaType) else {
                throw invalid("metadados binários não correspondem")
            }
        }
    }

    private static func checkFile(_ item: AttachmentDescriptor) throws {
        try check(item.filename, "attachment.filename")
        try check(item.mediaType, "attachment.media_type")
        let separators: Set<UInt8> = [0x2F, 0x5C, 0]
        guard item.filename != ".", item.filename != "..",
              !item.filename.utf8.contains(where: separators.contains) else { throw invalid("filename simples") }
        let subtype = item.mediaType.utf8.dropFirst(6)
        guard item.mediaType.utf8.starts(with: "image/".utf8), !subtype.isEmpty,
              subtype.allSatisfy(isMediaTypeByte) else { throw invalid("media_type precisa ser image/*") }
    }

    private static func isMediaTypeByte(_ byte: UInt8) -> Bool {
        switch byte {
        case 0x30...0x39, 0x41...0x5A, 0x61...0x7A, 0x2E, 0x2B, 0x2D: true
        default: false
        }
    }

    /// Valida um identificador e o reserva: IDs são únicos em todo o documento.
    private static func claim(_ ident: String, _ label: String, in identifiers: inout Set<ExactText>) throws {
        try check(ident, label, maximum: 256)
        guard !ident.utf8.contains(where: { $0 < 32 }) else { throw invalid("identificador: \(label)") }
        guard identifiers.insert(ExactText(ident)).inserted else { throw invalid("ID duplicado") }
    }

    /// Mede em code points, como o Python; `String.count` mediria grafemas.
    private static func check(_ text: String, _ label: String, allowsEmpty: Bool = false, maximum: Int = VaultLimits.nameLength) throws {
        guard allowsEmpty || !text.isBlank,
              text.utf8.count <= maximum || text.unicodeScalars.count <= maximum else {
            throw invalid("campo de texto: \(label)")
        }
    }
}

extension Unicode.Scalar {
    /// Espaço segundo `str.strip()` do Python, que inclui os separadores U+001C a U+001F.
    var isPythonSpace: Bool { properties.isWhitespace || (0x1C...0x1F).contains(value) }
}

extension String {
    /// Verdadeiro se não houver nada além de espaços.
    public var isBlank: Bool { unicodeScalars.allSatisfy(\.isPythonSpace) }

    /// Remove espaços das pontas com as mesmas regras do app em Python.
    public var trimmed: String {
        guard let first = unicodeScalars.firstIndex(where: { !$0.isPythonSpace }),
              let last = unicodeScalars.lastIndex(where: { !$0.isPythonSpace }) else { return "" }
        return String(unicodeScalars[first...last])
    }
}

/// Datas ISO 8601 em UTC.
public enum UTCDate {
    /// Aceita data e hora com fuso UTC explícito, com segundos e fração opcionais.
    public static func parse(_ text: String) -> Date? { parseCommon(text) ?? parseGeneral(text) }

    /// Atalho para `AAAA-MM-DDTHH:MM:SS` com `Z` ou `+00:00`, a forma que o app grava.
    ///
    /// Devolve nil em qualquer dúvida; `parseGeneral` decide. Antes de 1583 o calendário segue outra regra.
    static func parseCommon(_ text: String) -> Date? {
        let bytes = Array(text.utf8)
        guard bytes.count >= 20, bytes[4] == 45, bytes[7] == 45, bytes[10] == 84, bytes[13] == 58, bytes[16] == 58,
              let year = number(bytes[0..<4]), let month = number(bytes[5..<7]), let day = number(bytes[8..<10]),
              let hour = number(bytes[11..<13]), let minute = number(bytes[14..<16]), let second = number(bytes[17..<19]),
              year >= 1583, (1...12).contains(month), hour < 24, minute < 60, second < 60 else { return nil }
        let isLeap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)
        let lengths = [31, isLeap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        let suffix = bytes[19...]
        guard (1...lengths[month - 1]).contains(day), suffix.elementsEqual("Z".utf8) || suffix.elementsEqual("+00:00".utf8) else { return nil }
        let previous = year - 1
        let days = previous * 365 + previous / 4 - previous / 100 + previous / 400 + lengths[..<(month - 1)].reduce(0, +) + day - 1
        return Date(timeIntervalSince1970: Double((days - 719_162) * 86_400 + hour * 3_600 + minute * 60 + second))
    }

    private static func number(_ digits: ArraySlice<UInt8>) -> Int? {
        digits.reduce(0) { value, digit in
            guard let value, (48...57).contains(digit) else { return nil }
            return value * 10 + Int(digit) - 48
        }
    }

    static func parseGeneral(_ text: String) -> Date? {
        let pattern = /(\d{4})-(\d{2})-(\d{2}).(\d{2})(?::(\d{2})(?::(\d{2})(?:[.,](\d+))?)?)?(?:Z|[+-]00(?::?00(?::?00)?)?)/
            .asciiOnlyDigits().matchingSemantics(.unicodeScalar)
        guard let match = text.wholeMatch(of: pattern) else { return nil }
        let output = match.output
        let year = Int(output.1)!, month = Int(output.2)!, day = Int(output.3)!, hour = Int(output.4)!
        let minute = output.5.flatMap { Int($0) } ?? 0, second = output.6.flatMap { Int($0) } ?? 0
        guard year > 0, (1...12).contains(month), (1...31).contains(day), hour < 24, minute < 60, second < 60 else { return nil }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let parts = DateComponents(year: year, month: month, day: day, hour: hour, minute: minute, second: second)
        guard let date = calendar.date(from: parts), calendar.component(.day, from: date) == day else { return nil }
        let fraction = output.7.flatMap { Double("0.\($0)") } ?? 0
        return date.addingTimeInterval(fraction)
    }

    /// Formato gravado pelo app: segundos inteiros e sufixo `Z`.
    public static func format(_ date: Date) -> String {
        date.formatted(.iso8601)
    }
}
