import Cofre
import CryptoKit
import Foundation

// Uso: CofrePonte <comando> <arquivo> [destino], com uma senha por linha na entrada padrão.
// Existe só para testes com dados sintéticos: o comando `ler` mostra o conteúdo decifrado.

let arguments = CommandLine.arguments
let passwords = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
    .split(separator: "\n", omittingEmptySubsequences: false).map(String.init)
guard arguments.count >= 3, let password = passwords.first else {
    print("Uso: CofrePonte ler|recriar|salvar|trocar|backup|restaurar <arquivo> [destino]")
    exit(2)
}
let source = URL(filePath: arguments[2])
let destination = arguments.count > 3 ? URL(filePath: arguments[3]) : source

/// Recebe do processo de teste a mesma permissão que o seletor do sistema daria a um arquivo.
func consumeTestPermissions() {
    typealias Consume = @convention(c) (UnsafePointer<CChar>) -> Int64
    guard let tokens = ProcessInfo.processInfo.environment["CADERNO_TESTE_PERMISSOES"],
          let symbol = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "sandbox_extension_consume") else { return }
    let consume = unsafeBitCast(symbol, to: Consume.self)
    for token in tokens.split(separator: "\n") { _ = consume(String(token)) }
}
consumeTestPermissions()

/// Descreve o conteúdo de modo comparável com o Python.
func describe(_ snapshot: Snapshot) throws -> String {
    let document = snapshot.document
    let value: [String: Any] = [
        "collections": document.collections.map { ["id": $0.id, "name": $0.name] },
        "attachments": document.attachments.map {
            ["id": $0.id, "entry_id": $0.entryID, "filename": $0.filename, "media_type": $0.mediaType]
        },
        "entries": document.entries.map { entry -> [String: Any] in
            ["id": entry.id, "title": entry.title, "body_markdown": entry.body, "collection_id": entry.collectionID,
             "tags": entry.tags, "created_at": entry.createdAt, "updated_at": entry.updatedAt,
             "published_at": entry.publishedAt as Any? ?? NSNull(), "favorite": entry.favorite,
             "attachments": entry.attachments]
        },
        "binaries": snapshot.attachments.map {
            [$0.id, $0.name, $0.mediaType, SHA256.hash(data: $0.data).map { String(format: "%02x", $0) }.joined()]
        },
    ]
    return String(decoding: try JSONSerialization.data(withJSONObject: value), as: UTF8.self)
}

do {
    let clock = ContinuousClock()
    let start = clock.now
    var session = arguments[1] == "restaurar"
        ? try VaultSession.restore(backup: source, to: destination, password: password)
        : try VaultSession.open(source, password: password)
    let opened = start.duration(to: clock.now)
    switch arguments[1] {
    case "recriar": session = try .create(at: destination, password: password, snapshot: try session.snapshot)
    case "salvar": try session.save(try session.snapshot)
    case "trocar": try session.changePassword(from: password, to: passwords[1])
    case "backup": try session.exportBackup(to: destination)
    case "ler": print(try describe(try session.snapshot))
    default: break
    }
    FileHandle.standardError.write(Data("abertura \(opened)\n".utf8))
} catch {
    print("ERRO \(error)")
    exit(1)
}
