import Cofre
import Foundation

/// Identidade do aplicativo. A versão em Swift usa outra para conviver com o app em Python.
public enum AppIdentity {
    public static let bundleID = "org.caderno.pensamentos.swift"
    public static let name = "Caderno de Pensamentos"
    public static let author = "floose"
    public static let repository = URL(string: "https://github.com/floose/caderno-de-pensamentos")!
    /// Fonte única da versão; `montar_app.command` a lê desta linha.
    public static let version = "2.0.0-beta.9"
    public static let versionLabel = "Versão \(version)"
    /// Rótulo curto para a barra da nota, que precisa caber na janela mínima.
    public static let shortVersionLabel = "2.0 beta"
    static let folder = "Caderno de Pensamentos (Swift)"
}

/// Ambiente de execução: pasta inicial, preferências e perfil de teste.
public struct AppEnvironment: Sendable {
    /// Pasta em que os seletores do sistema começam.
    public let initialFolder: URL
    /// Pasta sintética que limita todos os arquivos durante testes.
    public let testProfile: URL?
    let preferencesFolder: URL

    public init(initialFolder: URL, testProfile: URL?, preferencesFolder: URL) {
        self.initialFolder = initialFolder; self.testProfile = testProfile; self.preferencesFolder = preferencesFolder
    }

    /// Detecta o ambiente do processo atual.
    public static func current() -> AppEnvironment {
        let variables = ProcessInfo.processInfo.environment
        // No App Sandbox, `NSHomeDirectory` é o contêiner; os documentos ficam na conta.
        let account = getpwuid(getuid()).map { String(cString: $0.pointee.pw_dir) } ?? NSHomeDirectory()
        let support = variables["CADERNO_CONFIG_DIR"].map { URL(filePath: $0, directoryHint: .isDirectory) }
            ?? URL.applicationSupportDirectory
        let profile = variables["CADERNO_UI_TEST_PROFILE"].flatMap { resolved(URL(filePath: $0, directoryHint: .isDirectory)) }
        return AppEnvironment(
            initialFolder: profile ?? URL(filePath: account, directoryHint: .isDirectory).appending(path: "Documents"),
            testProfile: profile, preferencesFolder: support.appending(path: AppIdentity.folder)
        )
    }

    /// No perfil de teste, só arquivos abaixo da pasta sintética.
    public func allowsInTestProfile(_ url: URL) -> Bool {
        guard let testProfile else { return true }
        guard let parent = Self.resolved(url.deletingLastPathComponent()) else { return false }
        return Array(parent.pathComponents.prefix(testProfile.pathComponents.count)) == testProfile.pathComponents
    }

    /// Caminho real, por `realpath`: as APIs de URL encurtam `/private` e reintroduzem um link.
    public static func resolved(_ url: URL) -> URL? {
        guard let path = realpath(url.path(percentEncoded: false), nil) else { return nil }
        defer { free(path) }
        return URL(filePath: String(cString: path), directoryHint: .isDirectory)
    }
}

/// Lembra apenas onde está a última base; nunca senhas nem conteúdo.
struct Preferences {
    let folder: URL
    private var file: URL { folder.appending(path: "ultima-base") }

    /// Recupera a base e a permissão dada no seletor do sistema, mesmo após reiniciar.
    ///
    /// Devolve nil se não houver registro ou se ele puder ser lido por outros usuários.
    func lastVault() -> URL? {
        var info = stat()
        guard lstat(file.path(percentEncoded: false), &info) == 0, info.st_mode & S_IFMT == S_IFREG, info.st_mode & 0o077 == 0,
              let data = try? Data(contentsOf: file) else { return nil }
        var isStale = false
        guard let url = (try? URL(resolvingBookmarkData: data, options: .withSecurityScope, bookmarkDataIsStale: &isStale))
            ?? (try? URL(resolvingBookmarkData: data, options: [], bookmarkDataIsStale: &isStale)) else { return nil }
        _ = url.startAccessingSecurityScopedResource()
        return url
    }

    /// Grava um marcador do sistema, que continua válido depois de cada salvamento.
    func save(lastVault: URL) throws {
        let manager = FileManager.default
        try manager.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        // Fora do App Sandbox não há permissão a guardar, e o marcador comum basta.
        let data = try (try? lastVault.bookmarkData(options: .withSecurityScope)) ?? lastVault.bookmarkData()
        let temporary = folder.appending(path: ".ultima-base-\(UUID().uuidString)").path(percentEncoded: false)
        defer { unlink(temporary) }
        guard manager.createFile(atPath: temporary, contents: data, attributes: [.posixPermissions: 0o600]),
              rename(temporary, file.path(percentEncoded: false)) == 0 else { throw CocoaError(.fileWriteUnknown) }
    }
}

/// Nota pronta para virar páginas, já sem ligação com o cofre.
public struct PrintableNote: Sendable {
    public struct Picture: Sendable { public let name: String, data: Data }
    public let title: String
    public let segments: [PreviewSegment]
    public let images: [Picture]
}

/// Exportação de uma nota para fora do cofre.
enum NoteExport {
    /// Grava no local escolhido no seletor do sistema, que já confirmou uma substituição.
    static func writeMarkdown(to target: URL, title: String, body: String) throws {
        var trailing = body
        while let last = trailing.unicodeScalars.last, String(last).isBlank { trailing.unicodeScalars.removeLast() }
        let content = "# \(title.trimmed)\n" + (trailing.isEmpty ? "" : "\n\(trailing)\n")
        try write(Data(content.utf8), to: target)
    }

    static func write(_ data: Data, to target: URL) throws {
        try data.write(to: target, options: .atomic)
        // Só o dono lê a nota exportada; a falha aqui não desfaz a exportação.
        chmod(target.path(percentEncoded: false), 0o600)
    }

    /// Nome de arquivo curto e legível, sem separadores nem pontos nas pontas.
    static func safeStem(_ title: String) -> String {
        let kept = Set(" .()-_".unicodeScalars)
        var stem = String.UnicodeScalarView()
        var replaced = false
        for scalar in title.unicodeScalars {
            let isSafe = scalar.isWordCharacter || kept.contains(scalar)
            if isSafe && !(scalar == " " && stem.last == " ") { stem.append(scalar) }
            if !isSafe && !replaced { stem.append("-") }
            replaced = !isSafe
        }
        let edges = CharacterSet(charactersIn: " .")
        let short = String(String.UnicodeScalarView(String(stem).trimmingCharacters(in: edges).unicodeScalars.prefix(120)))
        let result = short.trimmingCharacters(in: edges)
        return result.isEmpty ? "nota-sem-titulo" : result
    }
}

/// Novidades exibidas no app, extraídas do CHANGELOG sem os detalhes técnicos.
public enum ReleaseNotes {
    public static let unavailable = "As novidades desta versão não estão disponíveis nesta cópia do aplicativo."

    /// Devolve nil se a primeira versão do texto não for `version` ou não tiver novidades.
    public static func publicNotes(_ changelog: String, version: String) -> String? {
        let sections = changelog.components(separatedBy: "\n## ").dropFirst()
            .filter { $0.first?.isNumber ?? false }
            .map { ($0.components(separatedBy: "### Detalhes técnicos")[0]).trimmed }
        guard let first = sections.first, first.split(whereSeparator: \.isWhitespace).first.map(String.init) == version,
              first.contains("\n") else { return nil }
        return sections.map { "## \($0)" }.joined(separator: "\n\n") + "\n"
    }

    public static func load() -> String {
        PackagedText.load("novidades", source: "CADERNO_CHANGELOG").flatMap { publicNotes($0, version: AppIdentity.version) } ?? unavailable
    }
}

/// Recursos do aplicativo, mostrados ao lado das novidades.
public enum Features {
    public static func load() -> String {
        PackagedText.load("recursos", source: "CADERNO_RECURSOS") ?? "A lista de recursos não está disponível nesta cópia do aplicativo."
    }
}

private enum PackagedText {
    /// Lê um texto do pacote ou, rodando da fonte, do arquivo indicado na variável `source`.
    ///
    /// O caminho vem do ambiente para que o executável não guarde pastas da máquina.
    static func load(_ name: String, source: String) -> String? {
        let file = Bundle.main.url(forResource: name, withExtension: "md")
            ?? ProcessInfo.processInfo.environment[source].map { URL(filePath: $0) }
        return file.flatMap { try? String(contentsOf: $0, encoding: .utf8) }
    }
}
