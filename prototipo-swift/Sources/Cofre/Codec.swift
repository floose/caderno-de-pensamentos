import CryptoKit
internal import CSodium
import Foundation

/// Limites do formato, iguais aos do app em Python. Mudá-los rompe a compatibilidade.
public enum VaultLimits {
    public static let content = 100_000_000
    public static let structure = 10 * 1024 * 1024
    public static let plaintext = content + structure
    public static let attachment = 8 * 1024 * 1024
    /// Caracteres de uma etiqueta e dos demais nomes.
    public static let tagLength = 256
    public static let nameLength = 4096
    static let chunk = 65_536
    static let header = 65
    static let tag = 17
    static let file = header + plaintext + ((plaintext + chunk - 1) / chunk + 1) * (4 + tag)
}

/// Chave derivada; os bytes são apagados quando a última referência termina.
final class VaultKey: @unchecked Sendable {
    static let size = 32
    let salt: [UInt8]
    fileprivate let bytes: UnsafeMutablePointer<UInt8>

    /// Deriva com o perfil Argon2id fixo do CPV1, nunca controlado pelo arquivo.
    init(password: String, salt: [UInt8]) throws {
        precondition(salt.count == Int(crypto_pwhash_argon2id_SALTBYTES))
        var secret = Array(password.precomposedStringWithCanonicalMapping.utf8)
        defer { sodium_memzero(&secret, secret.count) }
        guard (1...1024).contains(secret.count) else { throw VaultError.invalidPassword }
        self.salt = salt
        bytes = .allocate(capacity: Self.size)
        bytes.initialize(repeating: 0, count: Self.size)
        let status = secret.withUnsafeBytes {
            crypto_pwhash_argon2id(bytes, UInt64(Self.size), $0.bindMemory(to: CChar.self).baseAddress!,
                                   UInt64($0.count), salt, Codec.operations, Codec.memory,
                                   crypto_pwhash_argon2id_ALG_ARGON2ID13)
        }
        guard status == 0 else { throw VaultError.system(ENOMEM) }
    }

    /// Chave para uma nova proteção, com salt aleatório.
    convenience init(newPassword: String) throws {
        try Codec.startSodium()
        var salt = [UInt8](repeating: 0, count: Int(crypto_pwhash_argon2id_SALTBYTES))
        randombytes_buf(&salt, salt.count)
        try self.init(password: newPassword, salt: salt)
    }

    /// Compara em tempo constante. Senha vazia ou longa demais nunca protegeu um cofre.
    func matches(_ password: String) throws -> Bool {
        do {
            let other = try VaultKey(password: password, salt: salt)
            return sodium_memcmp(bytes, other.bytes, Self.size) == 0
        } catch VaultError.invalidPassword {
            return false
        }
    }

    deinit {
        sodium_memzero(bytes, Self.size)
        bytes.deallocate()
    }
}

/// Formato CPV1: cabeçalho autenticado e frames XChaCha20-Poly1305 secretstream.
enum Codec {
    static let operations: UInt64 = 3
    static let memory = 268_435_456
    private static let prefix: [UInt8] = Array("CPVAULT\0".utf8) + [0, 1, 1, 1, 0]
        + bigEndian(UInt32(operations)) + bigEndian(UInt64(memory))
    private static let messageTag = UInt8(crypto_secretstream_xchacha20poly1305_TAG_MESSAGE)
    private static let finalTag = UInt8(crypto_secretstream_xchacha20poly1305_TAG_FINAL)

    static func startSodium() throws {
        guard sodium_init() >= 0 else { throw VaultError.system(EIO) }
    }

    static func bigEndian<Value: FixedWidthInteger>(_ value: Value) -> [UInt8] {
        withUnsafeBytes(of: value.bigEndian) { Array($0) }
    }

    // MARK: Gravação

    /// Revisão validada e medida, pronta para cifrar sem serializar de novo.
    struct Prepared {
        let manifest: [UInt8]
        let attachments: [Attachment]
    }

    /// Valida e mede tudo antes de qualquer byte de saída.
    static func prepare(_ snapshot: Snapshot) throws -> Prepared {
        try Schema.validate(snapshot.document, snapshot.attachments)
        let content = try contentSize(snapshot)
        for item in snapshot.attachments where item.data.count > VaultLimits.attachment {
            throw VaultError.capacityExceeded(.attachment, actualBytes: item.data.count, limitBytes: VaultLimits.attachment)
        }
        let manifest = Manifest.encode(snapshot)
        let records = snapshot.attachments.reduce(5 + manifest.count) { $0 + 11 + $1.id.utf8.count + $1.data.count }
        try checkStructure(records - content)
        return Prepared(manifest: manifest, attachments: snapshot.attachments)
    }

    /// Títulos, corpos e imagens, sem metadados nem escapes do JSON.
    private static func contentSize(_ snapshot: Snapshot) throws -> Int {
        let text = snapshot.document.entries.reduce(0) { $0 + $1.title.utf8.count + $1.body.utf8.count }
        let size = snapshot.attachments.reduce(text) { $0 + $1.data.count }
        guard size <= VaultLimits.content else {
            throw VaultError.capacityExceeded(.content, actualBytes: size, limitBytes: VaultLimits.content)
        }
        return size
    }

    /// Com conteúdo e estrutura dentro dos limites, plaintext e arquivo também ficam.
    private static func checkStructure(_ size: Int) throws {
        guard size >= 0 else { throw VaultError.invalidVault("Contagem de estrutura inválida") }
        guard size <= VaultLimits.structure else {
            throw VaultError.capacityExceeded(.structure, actualBytes: size, limitBytes: VaultLimits.structure)
        }
    }

    /// Cifra em frames e encerra com a marca final vazia. Não fecha nem sincroniza a saída.
    static func encrypt(_ prepared: Prepared, key: VaultKey, to output: FileWriter) throws {
        try startSodium()
        var state = crypto_secretstream_xchacha20poly1305_state()
        var streamHeader = [UInt8](repeating: 0, count: Int(crypto_secretstream_xchacha20poly1305_HEADERBYTES))
        guard crypto_secretstream_xchacha20poly1305_init_push(&state, &streamHeader, key.bytes) == 0 else {
            throw VaultError.system(EIO)
        }
        defer { sodium_memzero(&state, MemoryLayout.size(ofValue: state)) }
        let header = prefix + key.salt + streamHeader
        try output.write(header)
        var frames = FrameEncoder(state: state, header: header, output: output)
        try frames.append([1] + bigEndian(UInt32(prepared.manifest.count)))
        try frames.append(prepared.manifest)
        for item in prepared.attachments {
            try frames.append([2] + bigEndian(UInt16(item.id.utf8.count)) + Array(item.id.utf8) + bigEndian(UInt64(item.data.count)))
            try item.data.withUnsafeBytes { try frames.append($0) }
        }
        try frames.finish()
    }

    /// Agrupa registros em blocos de 64 KiB e cifra cada um.
    private struct FrameEncoder {
        var state: crypto_secretstream_xchacha20poly1305_state
        let header: [UInt8]
        let output: FileWriter
        private var pending: [UInt8] = []
        private var cipher = [UInt8](repeating: 0, count: VaultLimits.chunk + VaultLimits.tag)

        init(state: crypto_secretstream_xchacha20poly1305_state, header: [UInt8], output: FileWriter) {
            self.state = state; self.header = header; self.output = output
            pending.reserveCapacity(VaultLimits.chunk)
        }

        mutating func append(_ bytes: [UInt8]) throws {
            try bytes.withUnsafeBytes { try append($0) }
        }

        mutating func append(_ bytes: UnsafeRawBufferPointer) throws {
            var rest = bytes[...]
            while !rest.isEmpty {
                let part = rest.prefix(VaultLimits.chunk - pending.count)
                pending.append(contentsOf: part)
                rest = rest.dropFirst(part.count)
                if pending.count == VaultLimits.chunk { try flush(tag: Codec.messageTag) }
            }
        }

        mutating func finish() throws {
            if !pending.isEmpty { try flush(tag: Codec.messageTag) }
            try flush(tag: Codec.finalTag)
            sodium_memzero(&state, MemoryLayout.size(ofValue: state))
        }

        private mutating func flush(tag: UInt8) throws {
            guard crypto_secretstream_xchacha20poly1305_push(
                &state, &cipher, nil, pending, UInt64(pending.count), header, UInt64(header.count), tag
            ) == 0 else { throw VaultError.system(EIO) }
            let size = pending.count + VaultLimits.tag
            try output.write(Codec.bigEndian(UInt32(size)))
            try cipher.withUnsafeBytes { try output.write(UnsafeRawBufferPointer(rebasing: $0[..<size])) }
            pending.withUnsafeMutableBytes { sodium_memzero($0.baseAddress, $0.count) }
            pending.removeAll(keepingCapacity: true)
        }
    }

    // MARK: Leitura

    /// Cofre autenticado por inteiro, com o hash dos bytes lidos.
    struct Opened {
        let snapshot: Snapshot
        let key: VaultKey
        let fingerprint: Fingerprint
    }

    /// Autentica todo o arquivo antes de interpretar ou devolver qualquer conteúdo.
    static func decrypt(_ source: FileReader, password: String) throws -> Opened {
        guard source.size >= VaultLimits.header + 4 + VaultLimits.tag, source.size <= VaultLimits.file else {
            throw VaultError.invalidVault("Tamanho de arquivo inválido")
        }
        try startSodium()
        // Valida identificadores e perfil antes de gastar memória com a derivação.
        guard let header = try source.read(VaultLimits.header), header.starts(with: prefix) else {
            throw VaultError.invalidVault("Arquivo de cofre inválido")
        }
        let salt = Array(header[prefix.count..<prefix.count + Int(crypto_pwhash_argon2id_SALTBYTES)])
        let key = try VaultKey(password: password, salt: salt)
        let plaintext = UnsafeMutableRawBufferPointer.allocate(byteCount: source.size, alignment: 16)
        var count = 0
        defer {
            sodium_memzero(plaintext.baseAddress, count)
            plaintext.deallocate()
        }
        count = try pullFrames(source, header: header, key: key, into: plaintext)
        let snapshot = try parse(UnsafeRawBufferPointer(rebasing: plaintext[..<count]))
        return Opened(snapshot: snapshot, key: key, fingerprint: source.fingerprint)
    }

    /// Decifra até a marca final, que precisa ser vazia e a última coisa do arquivo.
    private static func pullFrames(_ source: FileReader, header: [UInt8], key: VaultKey,
                                   into plaintext: UnsafeMutableRawBufferPointer) throws -> Int {
        var state = crypto_secretstream_xchacha20poly1305_state()
        defer { sodium_memzero(&state, MemoryLayout.size(ofValue: state)) }
        let streamHeader = Array(header.suffix(Int(crypto_secretstream_xchacha20poly1305_HEADERBYTES)))
        guard crypto_secretstream_xchacha20poly1305_init_pull(&state, streamHeader, key.bytes) == 0 else {
            throw VaultError.authentication
        }
        var count = 0
        while true {
            guard let length = try source.read(4) else { throw VaultError.authentication }
            let size = length.reduce(0) { $0 << 8 | Int($1) }
            guard (VaultLimits.tag...VaultLimits.chunk + VaultLimits.tag).contains(size),
                  let cipher = try source.read(size) else { throw VaultError.authentication }
            var tag: UInt8 = 0
            // O plaintext nunca excede o arquivo, então o buffer sempre comporta o frame.
            let target = plaintext.baseAddress!.advanced(by: count).assumingMemoryBound(to: UInt8.self)
            guard crypto_secretstream_xchacha20poly1305_pull(
                &state, target, nil, &tag, cipher, UInt64(size), header, UInt64(header.count)
            ) == 0 else { throw VaultError.authentication }
            count += size - VaultLimits.tag
            if tag == finalTag && size == VaultLimits.tag { break }
            guard tag == messageTag else { throw VaultError.authentication }
            guard count <= VaultLimits.plaintext else { throw VaultError.invalidVault("Conteúdo excede o limite") }
        }
        guard try source.isAtEnd() else { throw VaultError.authentication }
        return count
    }

    /// Valida registros, manifesto e schema; excesso na leitura é arquivo inválido.
    private static func parse(_ raw: UnsafeRawBufferPointer) throws -> Snapshot {
        do {
            let snapshot = try Manifest.decode(raw)
            try Schema.validate(snapshot.document, snapshot.attachments)
            try checkStructure(raw.count - contentSize(snapshot))
            return snapshot
        } catch VaultError.capacityExceeded {
            throw VaultError.invalidVault("Capacidade do cofre excede o limite")
        }
    }
}
