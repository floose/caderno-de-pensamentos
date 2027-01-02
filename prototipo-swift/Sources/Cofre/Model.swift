import Foundation

/// Coleção que agrupa notas.
public struct NoteCollection: Equatable, Sendable, Identifiable {
    public let id: String
    public var name: String
    public init(id: String, name: String) { self.id = id; self.name = name }
}

/// Descritor de uma imagem no documento; os bytes ficam em `Attachment`.
public struct AttachmentDescriptor: Equatable, Sendable {
    public let id: String
    public let entryID: String
    public let filename: String
    public let mediaType: String
    public init(id: String, entryID: String, filename: String, mediaType: String) {
        self.id = id; self.entryID = entryID; self.filename = filename; self.mediaType = mediaType
    }
}

/// Nota do caderno. Datas ficam no texto original para regravar sem alteração.
public struct Entry: Equatable, Sendable, Identifiable {
    public let id: String
    public var title: String
    public var body: String
    public var collectionID: String
    public var tags: [String]
    public var createdAt: String
    public var updatedAt: String
    public var publishedAt: String?
    public var favorite: Bool
    public var attachments: [String]

    public init(id: String, title: String, body: String, collectionID: String, tags: [String],
                createdAt: String, updatedAt: String, publishedAt: String?, favorite: Bool, attachments: [String]) {
        self.id = id; self.title = title; self.body = body; self.collectionID = collectionID
        self.tags = tags; self.createdAt = createdAt; self.updatedAt = updatedAt
        self.publishedAt = publishedAt; self.favorite = favorite; self.attachments = attachments
    }
}

/// Documento no schema v1.
public struct Document: Equatable, Sendable {
    public var collections: [NoteCollection]
    public var attachments: [AttachmentDescriptor]
    public var entries: [Entry]
    public init(collections: [NoteCollection], attachments: [AttachmentDescriptor] = [], entries: [Entry] = []) {
        self.collections = collections; self.attachments = attachments; self.entries = entries
    }
}

/// Imagem armazenada no cofre, com os bytes originais.
public struct Attachment: Equatable, Sendable, Identifiable {
    public let id: String
    public var name: String
    public let mediaType: String
    public let data: Data
    public init(id: String, name: String, mediaType: String, data: Data) {
        self.id = id; self.name = name; self.mediaType = mediaType; self.data = data
    }
}

/// Revisão completa do cofre, imutável por ser um valor.
public struct Snapshot: Equatable, Sendable {
    public let document: Document
    public let attachments: [Attachment]
    public init(document: Document, attachments: [Attachment] = []) {
        self.document = document; self.attachments = attachments
    }

    /// Bytes de títulos, corpos e imagens, comparados com `VaultLimits.content`. Não inclui metadados.
    public var contentSize: Int {
        let text = document.entries.reduce(0) { $0 + $1.title.utf8.count + $1.body.utf8.count }
        return attachments.reduce(text) { $0 + $1.data.count }
    }
}

/// Orçamento excedido numa gravação recusada.
public enum CapacityReason: String, Sendable {
    case content, structure, manifest, items, attachment, plaintext, file
}

/// Falhas do cofre. As mensagens nunca incluem conteúdo, senha ou chave.
public enum VaultError: Error, Equatable, Sendable {
    /// Gravação recusada antes de publicar. `items` não informa bytes.
    case capacityExceeded(CapacityReason, actualBytes: Int?, limitBytes: Int?)
    /// O arquivo não corresponde a uma estrutura CPV1 válida.
    case invalidVault(String)
    /// Senha incorreta ou dados ausentes, alterados ou malformados.
    case authentication
    /// O arquivo mudou desde a abertura e não pode ser sobrescrito.
    case concurrentModification
    /// A troca do arquivo ocorreu, mas a persistência do diretório é incerta.
    case durabilityUncertain
    /// Senha vazia ou acima de 1024 bytes em UTF-8.
    case invalidPassword
    case invalidPath(String)
    case fileExists
    case sessionClosed
    case system(Int32)
}

/// Compara textos pelos bytes. `==` do Swift trata grafias Unicode equivalentes como
/// iguais, mas o formato e o app em Python as distinguem.
public struct ExactText: Hashable, Sendable {
    private let bytes: [UInt8]
    public init(_ text: String) { bytes = Array(text.utf8) }
    public static func same(_ first: String, _ second: String) -> Bool {
        first.utf8.count == second.utf8.count && first.utf8.elementsEqual(second.utf8)
    }
}
