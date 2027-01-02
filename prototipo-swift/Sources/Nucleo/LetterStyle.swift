import Foundation
import Observation

/// Aparência do Modo Carta, comum a todas as janelas e lembrada neste Mac.
///
/// Não altera as notas nem vai para o cofre.
@MainActor @Observable public final class LetterStyle {
    public private(set) var isJustified: Bool
    @ObservationIgnored private let folder: URL
    /// A existência do arquivo já é a escolha; ele fica vazio.
    private var file: URL { folder.appending(path: "carta-justificada") }

    public init(environment: AppEnvironment) {
        folder = environment.preferencesFolder
        isJustified = FileManager.default.fileExists(atPath: folder.appending(path: "carta-justificada").path(percentEncoded: false))
    }

    /// Alterna a justificação. Se não der para lembrar a escolha, ela vale até encerrar.
    public func toggleJustified() {
        isJustified.toggle()
        let manager = FileManager.default
        guard isJustified else { return _ = try? manager.removeItem(at: file) }
        try? manager.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        _ = manager.createFile(atPath: file.path(percentEncoded: false), contents: nil, attributes: [.posixPermissions: 0o600])
    }
}
