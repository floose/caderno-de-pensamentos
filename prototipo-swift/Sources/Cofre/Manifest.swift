import Foundation

/// Registros do plaintext CPV1: manifesto JSON seguido das imagens na ordem declarada.
enum Manifest {
    /// Serializa o manifesto compacto.
    static func encode(_ snapshot: Snapshot) -> [UInt8] {
        var json = JSONWriter()
        json.raw("{\"document\":{\"schema_version\":1,\"collections\":")
        json.list(snapshot.document.collections) { json, item in
            json.member("id", item.id, opening: true)
            json.member("name", item.name)
            json.raw("}")
        }
        json.raw(",\"attachments\":")
        json.list(snapshot.document.attachments) { json, item in
            json.member("id", item.id, opening: true)
            json.member("entry_id", item.entryID)
            json.member("filename", item.filename)
            json.member("media_type", item.mediaType)
            json.raw("}")
        }
        json.raw(",\"entries\":")
        json.list(snapshot.document.entries, write)
        json.raw("},\"attachments\":")
        json.list(snapshot.attachments) { json, item in
            json.member("id", item.id, opening: true)
            json.member("name", item.name)
            json.member("media_type", item.mediaType)
            json.raw(",\"size\":\(item.data.count)}")
        }
        json.raw("}")
        return json.bytes
    }

    private static func write(_ json: inout JSONWriter, _ entry: Entry) {
        json.member("id", entry.id, opening: true)
        json.member("title", entry.title)
        json.member("body_markdown", entry.body)
        json.member("collection_id", entry.collectionID)
        json.raw(",\"tags\":")
        json.list(entry.tags) { $0.string($1) }
        json.member("created_at", entry.createdAt)
        json.member("updated_at", entry.updatedAt)
        if let published = entry.publishedAt { json.member("published_at", published) } else { json.raw(",\"published_at\":null") }
        json.raw(",\"favorite\":\(entry.favorite),\"attachments\":")
        json.list(entry.attachments) { $0.string($1) }
        json.raw("}")
    }

    /// Lê todos os registros e exige que não sobre nenhum byte.
    static func decode(_ raw: UnsafeRawBufferPointer) throws -> Snapshot {
        var reader = RecordReader(raw: raw)
        guard try reader.integer(1) == 1 else { throw RecordReader.failure }
        let manifest = try reader.bytes(try reader.integer(4))
        // O documento tem teto próprio; a folga cobre a lista externa de imagens.
        let json = try JSONReader.parse(manifest.bindMemory(to: UInt8.self), maximumValues: 3 * Schema.maximumItems)
        let root = try Schema.fields(json, ["document", "attachments"], "manifesto")
        let document = try Schema.document(from: root["document"]!)
        let attachments = try Schema.list(root["attachments"]).map { try attachment($0, &reader) }
        guard reader.isAtEnd else { throw RecordReader.failure }
        return Snapshot(document: document, attachments: attachments)
    }

    /// Lê a próxima imagem e confere ID e tamanho com o descritor autenticado.
    private static func attachment(_ value: JSONValue, _ reader: inout RecordReader) throws -> Attachment {
        let item = try Schema.fields(value, ["id", "name", "media_type", "size"], "descritor binário")
        guard case .integer(let size)? = item["size"], (0...VaultLimits.attachment).contains(size) else {
            throw RecordReader.failure
        }
        let ident = try Schema.text(item["id"])
        guard try reader.integer(1) == 2, try reader.bytes(try reader.integer(2)).elementsEqual(ident.utf8),
              try reader.integer(8) == size else { throw RecordReader.failure }
        return Attachment(id: ident, name: try Schema.text(item["name"]),
                          mediaType: try Schema.text(item["media_type"]), data: Data(try reader.bytes(size)))
    }
}

/// Cursor que nunca lê além do plaintext autenticado.
private struct RecordReader {
    static let failure = VaultError.invalidVault("Registros CPV1 inválidos")
    let raw: UnsafeRawBufferPointer
    private var position = 0

    init(raw: UnsafeRawBufferPointer) { self.raw = raw }
    var isAtEnd: Bool { position == raw.count }

    mutating func bytes(_ count: Int) throws -> UnsafeRawBufferPointer {
        guard count >= 0, count <= raw.count - position else { throw Self.failure }
        defer { position += count }
        return UnsafeRawBufferPointer(rebasing: raw[position..<position + count])
    }

    /// Inteiro big-endian sem sinal; valores acima de `Int.max` são recusados.
    mutating func integer(_ width: Int) throws -> Int {
        let value = try bytes(width).reduce(UInt64(0)) { $0 << 8 | UInt64($1) }
        guard let result = Int(exactly: value) else { throw Self.failure }
        return result
    }
}
