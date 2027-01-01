import CryptoKit
import Foundation

/// SHA-256 dos bytes cifrados; identifica a revisão do arquivo.
typealias Fingerprint = SHA256.Digest

/// Traduz o resultado de uma chamada POSIX em erro do cofre.
@discardableResult
func posix(_ result: Int32) throws -> Int32 {
    guard result < 0 else { return result }
    throw errno == EEXIST ? VaultError.fileExists : VaultError.system(errno)
}

/// Leitura sequencial de um arquivo regular, com hash de tudo o que foi lido.
final class FileReader {
    let size: Int
    private let descriptor: Int32
    private var hash = SHA256()
    private var buffer = [UInt8](repeating: 0, count: 1 << 20)
    private var start = 0
    private var end = 0
    private var total = 0

    /// Recusa links, arquivos especiais e tamanhos acima do teto antes de ler.
    init(_ path: String) throws {
        descriptor = try posix(open(path, O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC))
        var info = stat()
        let status = fstat(descriptor, &info)
        size = Int(info.st_size)
        guard status == 0, info.st_mode & S_IFMT == S_IFREG else { throw VaultError.invalidPath("O cofre precisa ser um arquivo regular") }
        guard size <= VaultLimits.file else { throw VaultError.invalidVault("Tamanho de arquivo inválido") }
    }

    deinit { close(descriptor) }

    /// Hash do conteúdo; só representa o arquivo inteiro depois do fim.
    var fingerprint: Fingerprint { hash.finalize() }

    /// Devolve exatamente `count` bytes ou nil se o arquivo terminar antes.
    func read(_ count: Int) throws -> [UInt8]? {
        var result: [UInt8] = []
        result.reserveCapacity(count)
        while result.count < count {
            if start == end, try !fill() { return nil }
            let part = min(count - result.count, end - start)
            result.append(contentsOf: buffer[start..<start + part])
            start += part
        }
        return result
    }

    func isAtEnd() throws -> Bool { try start == end && !fill() }

    /// Lê o restante, entregando cada bloco.
    func drain(_ body: (UnsafeRawBufferPointer) throws -> Void = { _ in }) throws {
        while try !isAtEnd() {
            try buffer.withUnsafeBytes { try body(UnsafeRawBufferPointer(rebasing: $0[start..<end])) }
            start = end
        }
    }

    private func fill() throws -> Bool {
        var count: Int
        repeat { count = Darwin.read(descriptor, &buffer, buffer.count) } while count < 0 && errno == EINTR
        guard count >= 0 else { throw VaultError.system(errno) }
        total += count
        // O arquivo pode crescer depois da conferência inicial.
        guard total <= VaultLimits.file else { throw VaultError.invalidVault("Tamanho de arquivo inválido") }
        buffer.withUnsafeBytes { hash.update(bufferPointer: UnsafeRawBufferPointer(rebasing: $0[..<count])) }
        start = 0
        end = count
        return count > 0
    }
}

/// Escrita sequencial com buffer e hash do que foi gravado. Não é dona do descritor.
final class FileWriter {
    private let descriptor: Int32
    private var hash = SHA256()
    private var buffer: [UInt8] = []

    init(descriptor: Int32) {
        self.descriptor = descriptor
        buffer.reserveCapacity(1 << 20)
    }

    var fingerprint: Fingerprint { hash.finalize() }

    func write(_ bytes: [UInt8]) throws { try bytes.withUnsafeBytes { try write($0) } }

    func write(_ bytes: UnsafeRawBufferPointer) throws {
        buffer.append(contentsOf: bytes)
        if buffer.count >= 1 << 20 { try flush() }
    }

    /// Esvazia o buffer e pede ao sistema que persista o arquivo.
    func synchronize() throws {
        try flush()
        try posix(fsync(descriptor))
    }

    private func flush() throws {
        try buffer.withUnsafeBytes { bytes in
            hash.update(bufferPointer: bytes)
            var offset = 0
            while offset < bytes.count {
                let count = Darwin.write(descriptor, bytes.baseAddress! + offset, bytes.count - offset)
                if count < 0 && errno == EINTR { continue }
                guard count >= 0 else { throw VaultError.system(errno) }
                offset += count
            }
        }
        buffer.removeAll(keepingCapacity: true)
    }
}

/// Operações de caminho e publicação atômica.
enum Files {
    static func exists(_ path: String) -> Bool {
        var info = stat()
        return lstat(path, &info) == 0
    }

    static func fingerprint(_ path: String) throws -> Fingerprint {
        let reader = try FileReader(path)
        try reader.drain()
        return reader.fingerprint
    }

    /// Recusa links em qualquer componente, pastas graváveis por terceiros e cofres alheios.
    static func canonical(_ url: URL) throws -> String {
        let path = url.path(percentEncoded: false)
        guard path.hasPrefix("/"), !url.lastPathComponent.isEmpty, url.lastPathComponent != ".." else {
            throw VaultError.invalidPath("Caminho inválido")
        }
        var cursor = ""
        for component in path.split(separator: "/") {
            cursor += "/\(component)"
            var info = stat()
            if lstat(cursor, &info) == 0, info.st_mode & S_IFMT == S_IFLNK {
                throw VaultError.invalidPath("Caminhos com links simbólicos não são aceitos")
            }
        }
        let parent = (cursor as NSString).deletingLastPathComponent
        try checkOwnership(of: cursor, in: parent)
        guard let resolved = realpath(parent, nil) else { throw VaultError.system(errno) }
        defer { free(resolved) }
        let folder = String(cString: resolved)
        return (folder == "/" ? "" : folder) + "/" + (cursor as NSString).lastPathComponent
    }

    private static func checkOwnership(of path: String, in parent: String) throws {
        var folder = stat()
        try posix(stat(parent, &folder))
        guard folder.st_mode & S_IFMT == S_IFDIR else { throw VaultError.invalidPath("A pasta do cofre é inválida") }
        let isSticky = folder.st_mode & S_ISVTX != 0
        guard folder.st_mode & 0o022 == 0 || isSticky else {
            throw VaultError.invalidPath("Pastas graváveis por terceiros não são aceitas")
        }
        var file = stat()
        if isSticky, stat(path, &file) == 0, file.st_uid != getuid() {
            throw VaultError.invalidPath("Cofres de outro usuário não são aceitos")
        }
    }

    /// Escreve um temporário privado no mesmo volume e o publica de uma vez.
    ///
    /// O temporário fica na área de substituição do sistema: no App Sandbox, o app tem acesso
    /// ao arquivo escolhido, não à pasta dele. Com `replacing` falso, nunca sobrescreve.
    /// `durabilityUncertain` significa que o arquivo já foi publicado; qualquer outro erro
    /// deixa o destino intacto.
    static func publish(_ path: String, replacing: Bool, _ write: (FileWriter) throws -> Void) throws {
        let manager = FileManager.default
        let area = try manager.url(for: .itemReplacementDirectory, in: .userDomainMask,
                                   appropriateFor: URL(filePath: path), create: true)
        defer { try? manager.removeItem(at: area) }
        let temporary = area.appending(path: "cofre.tmp").path(percentEncoded: false)
        let descriptor = try posix(open(temporary, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600))
        defer { close(descriptor) }
        let writer = FileWriter(descriptor: descriptor)
        try write(writer)
        try writer.synchronize()
        try posix(replacing ? rename(temporary, path) : renamex_np(temporary, path, UInt32(RENAME_EXCL)))
        try synchronizeName(of: path, descriptor: descriptor)
    }

    /// Copia os bytes cifrados se ainda forem os da revisão esperada.
    static func copy(_ source: String, to target: String, expecting fingerprint: Fingerprint) throws {
        try publish(target, replacing: false) { output in
            let reader = try FileReader(source)
            try reader.drain { try output.write($0) }
            guard reader.fingerprint == fingerprint else { throw VaultError.concurrentModification }
        }
    }

    /// Persiste o nome publicado. Sem acesso à pasta, força o disco a concluir a transação.
    private static func synchronizeName(of path: String, descriptor: Int32) throws {
        let folder = open((path as NSString).deletingLastPathComponent, O_RDONLY | O_CLOEXEC)
        defer { if folder >= 0 { close(folder) } }
        guard folder >= 0 ? fsync(folder) == 0 : fcntl(descriptor, F_FULLFSYNC) == 0 else { throw VaultError.durabilityUncertain }
    }

    /// Executa `body` com a trava que serializa escritores, inclusive o app em Python.
    static func withLock<Result>(_ path: String, _ body: () throws -> Result) throws -> Result {
        let descriptor = try openLock(path)
        defer { close(descriptor) }
        while flock(descriptor, LOCK_EX) != 0 {
            guard errno == EINTR else { throw VaultError.system(errno) }
        }
        return try body()
    }

    private static func openLock(_ path: String) throws -> Int32 {
        let folder = (NSTemporaryDirectory() as NSString).appendingPathComponent("caderno-vault-locks-\(getuid())")
        if mkdir(folder, 0o700) != 0, errno != EEXIST { throw VaultError.system(errno) }
        var info = stat()
        try posix(lstat(folder, &info))
        guard info.st_mode & S_IFMT == S_IFDIR, info.st_uid == getuid(), info.st_mode & 0o077 == 0 else {
            throw VaultError.invalidPath("Pasta privada de travas insegura")
        }
        let lock = "\(folder)/\(try lockName(path))"
        // O_EXCL distingue a criação do caso em que outro escritor chegou primeiro.
        let created = open(lock, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600)
        if created >= 0 { return created }
        guard errno == EEXIST else { throw VaultError.system(errno) }
        return try posix(open(lock, O_RDWR | O_NOFOLLOW | O_CLOEXEC))
    }

    /// Identifica o arquivo pela pasta e pelo nome sem caixa: o APFS iguala essas grafias.
    static func lockName(_ path: String) throws -> String {
        var info = stat()
        try posix(stat((path as NSString).deletingLastPathComponent, &info))
        let name = (path as NSString).lastPathComponent.decomposedStringWithCanonicalMapping
            .folding(options: .caseInsensitive, locale: nil).precomposedStringWithCanonicalMapping
        let digest = SHA256.hash(data: Data("\(info.st_dev):\(info.st_ino):\(name)".utf8))
        return digest.map { String(format: "%02x", $0) }.joined()
    }
}
