import Foundation

/// Cofre desbloqueado. Mantém a chave em memória até `close()`.
///
/// As operações são serializadas por uma trava e podem ser chamadas fora da thread principal.
public final class VaultSession: @unchecked Sendable {
    private struct State {
        var snapshot: Snapshot
        var key: VaultKey
        var fingerprint: Fingerprint
    }

    public let url: URL
    private let path: String
    private let mutex = NSLock()
    private var state: State?

    private init(path: String, snapshot: Snapshot, key: VaultKey, fingerprint: Fingerprint) {
        self.path = path
        url = URL(filePath: path)
        state = State(snapshot: snapshot, key: key, fingerprint: fingerprint)
    }

    // MARK: Abertura

    /// Cria um cofre novo; lança `fileExists` em vez de sobrescrever.
    public static func create(at url: URL, password: String, snapshot: Snapshot) throws -> VaultSession {
        let path = try Files.canonical(url)
        guard !Files.exists(path) else { throw VaultError.fileExists }
        return try Files.withLock(path) {
            let key = try VaultKey(newPassword: password)
            let fingerprint = try write(snapshot, key: key, to: path, replacing: false)
            return VaultSession(path: path, snapshot: snapshot, key: key, fingerprint: fingerprint)
        }
    }

    /// Autentica e carrega o cofre inteiro antes de devolver a sessão.
    public static func open(_ url: URL, password: String) throws -> VaultSession {
        let path = try Files.canonical(url)
        return try Files.withLock(path) {
            let opened = try load(path, password: password)
            return VaultSession(path: path, snapshot: opened.snapshot, key: opened.key, fingerprint: opened.fingerprint)
        }
    }

    /// Valida um backup e copia os mesmos bytes para um arquivo novo, que passa a ser a base.
    public static func restore(backup: URL, to destination: URL, password: String) throws -> VaultSession {
        let source = try Files.canonical(backup)
        let target = try Files.canonical(destination)
        guard !Files.exists(target) else { throw VaultError.fileExists }
        return try Files.withLock(source) {
            let opened = try load(source, password: password)
            try Files.copy(source, to: target, expecting: opened.fingerprint)
            return VaultSession(path: target, snapshot: opened.snapshot, key: opened.key, fingerprint: opened.fingerprint)
        }
    }

    private static func load(_ path: String, password: String) throws -> Codec.Opened {
        let opened = try Codec.decrypt(FileReader(path), password: password)
        guard try Files.fingerprint(path) == opened.fingerprint else { throw VaultError.concurrentModification }
        return opened
    }

    private static func write(_ snapshot: Snapshot, key: VaultKey, to path: String, replacing: Bool,
                              onPublish: (Fingerprint) -> Void = { _ in }) throws -> Fingerprint {
        let prepared = try Codec.prepare(snapshot)
        var fingerprint: Fingerprint?
        do {
            try Files.publish(path, replacing: replacing) { output in
                try Codec.encrypt(prepared, key: key, to: output)
                try output.synchronize()
                fingerprint = output.fingerprint
            }
        } catch VaultError.durabilityUncertain {
            if let fingerprint { onPublish(fingerprint) }
            throw VaultError.durabilityUncertain
        }
        guard let fingerprint else { throw VaultError.system(EIO) }
        onPublish(fingerprint)
        return fingerprint
    }

    // MARK: Uso

    /// Revisão atual. Lança `sessionClosed` depois de `close()`.
    public var snapshot: Snapshot {
        get throws { try mutex.withLock { try current().snapshot } }
    }

    private func current() throws -> State {
        guard let state else { throw VaultError.sessionClosed }
        return state
    }

    /// Persiste a revisão com a chave atual e recusa sobrescrever mudança externa.
    public func save(_ snapshot: Snapshot) throws {
        try mutex.withLock { try store(snapshot, key: try current().key) }
    }

    /// Confere a senha atual e recifra com salt e chave novos.
    ///
    /// A conferência vale mesmo com a sessão desbloqueada. Senha atual errada lança
    /// `authentication` e senha nova inválida, `invalidPassword`, ambas antes de gravar.
    /// Cópias anteriores do arquivo continuam abrindo com a senha antiga.
    public func changePassword(from old: String, to new: String) throws {
        try mutex.withLock {
            let state = try current()
            guard try state.key.matches(old) else { throw VaultError.authentication }
            try store(state.snapshot, key: try VaultKey(newPassword: new))
        }
    }

    /// Copia os bytes cifrados atuais para um arquivo novo, sem sobrescrever.
    public func exportBackup(to destination: URL) throws {
        try mutex.withLock {
            let state = try current()
            let target = try Files.canonical(destination)
            guard !Files.exists(target) else { throw VaultError.fileExists }
            try Files.withLock(path) { try Files.copy(path, to: target, expecting: state.fingerprint) }
        }
    }

    /// Solta conteúdo e chave. A chave é apagada; não há garantia igual para os textos.
    public func close() {
        mutex.withLock { state = nil }
    }

    /// Com durabilidade incerta o arquivo já é o novo, então o estado também avança.
    private func store(_ snapshot: Snapshot, key: VaultKey) throws {
        let revision = try current().fingerprint
        try Files.withLock(path) {
            guard try Files.fingerprint(path) == revision else { throw VaultError.concurrentModification }
            _ = try Self.write(snapshot, key: key, to: path, replacing: true) {
                state = State(snapshot: snapshot, key: key, fingerprint: $0)
            }
        }
    }
}
