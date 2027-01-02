import Foundation

/// Bases abertas nas janelas do aplicativo, para que a mesma não seja aberta duas vezes.
@MainActor public final class OpenVaults {
    private var vaults: [ObjectIdentifier: URL] = [:]

    public init() {}

    func register(_ url: URL, for notebook: Notebook) { vaults[ObjectIdentifier(notebook)] = url }
    func remove(_ notebook: Notebook) { vaults[ObjectIdentifier(notebook)] = nil }

    func isOpenElsewhere(_ url: URL, than notebook: Notebook) -> Bool {
        vaults.contains { $0.key != ObjectIdentifier(notebook) && Self.isSameFile($0.value, url) }
    }

    /// Compara o arquivo, e não o nome: o mesmo cofre pode ser alcançado por um link ou com outra grafia.
    ///
    /// A identidade é lida na hora, pois cada salvamento substitui o arquivo.
    private static func isSameFile(_ first: URL, _ second: URL) -> Bool {
        let paths = (first.path(percentEncoded: false), second.path(percentEncoded: false))
        var one = stat(), other = stat()
        guard stat(paths.0, &one) == 0, stat(paths.1, &other) == 0 else { return paths.0 == paths.1 }
        return one.st_dev == other.st_dev && one.st_ino == other.st_ino
    }
}
