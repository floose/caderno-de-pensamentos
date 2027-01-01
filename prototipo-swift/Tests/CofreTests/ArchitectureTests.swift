import Foundation
import Testing

/// Cada camada só importa o que está nesta lista. O cofre não conhece telas, e as telas não conhecem o cofre.
@Suite struct ArchitectureTests {
    private static let allowed: [String: Set<String>] = [
        "Cofre": ["CSodium", "CryptoKit", "Foundation"],
        "Nucleo": ["Cofre", "Foundation", "ImageIO", "Observation", "UniformTypeIdentifiers"],
        "Interface": ["Nucleo", "AppKit", "Observation", "SwiftUI", "UniformTypeIdentifiers"],
        "Caderno": ["Interface"],
    ]
    private static let sources = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "../../Sources").standardizedFileURL

    @Test(arguments: allowed.keys.sorted()) func layerImportsOnlyItsNeighbors(layer: String) throws {
        let files = try FileManager.default.subpathsOfDirectory(atPath: Self.sources.appending(path: layer).path(percentEncoded: false))
            .filter { $0.hasSuffix(".swift") }
        #expect(!files.isEmpty)
        for file in files {
            let text = try String(contentsOf: Self.sources.appending(path: "\(layer)/\(file)"), encoding: .utf8)
            // Vale também para formas como `@testable import X` e `import struct X.Y`.
            let pattern = /^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:\w+\s+)?import\s+(?:(?:struct|class|enum|protocol|func|var|let|typealias)\s+)?(\w+)/
                .anchorsMatchLineEndings()
            for match in text.matches(of: pattern) {
                let module = String(match.output.1)
                #expect(Self.allowed[layer]!.contains(module), "\(layer)/\(file) importa \(module)")
            }
        }
    }
}
