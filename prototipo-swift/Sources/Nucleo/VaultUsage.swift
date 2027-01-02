import Cofre
import Foundation

/// Quanto do limite de textos e imagens a última revisão salva ocupa.
public struct VaultUsage: Equatable, Sendable {
    private static let megabyte = 1_000_000
    private static let limit = VaultLimits.content
    let bytes: Int

    /// Parte ocupada, de 0 a 1.
    public var fraction: Double { min(1, Double(bytes) / Double(Self.limit)) }

    /// A partir de 90% a interface destaca o indicador.
    public var isNearLimit: Bool { fraction >= 0.9 }

    /// Resumo em MB inteiros, arredondado para baixo para só mostrar o limite quando ele é atingido.
    public var label: String {
        bytes < Self.megabyte ? "Menos de 1 MB" : "\(bytes / Self.megabyte) de \(Self.limit / Self.megabyte) MB"
    }

    /// Explicação com uma casa decimal, ou em kB nas bases pequenas.
    public var detail: String {
        guard bytes > 0 else { return "Nenhum texto ou imagem salvo. O limite de cada base é \(Self.limit / Self.megabyte) MB." }
        let used = bytes < Self.megabyte ? NoteText.imageSize(bytes)
            : "\(bytes / Self.megabyte),\(bytes % Self.megabyte / 100_000) MB"
        return "Textos e imagens salvos: \(used). O limite de cada base é \(Self.limit / Self.megabyte) MB."
    }
}
