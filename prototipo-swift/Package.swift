// swift-tools-version: 6.0
import PackageDescription

// libsodium estática gerada por scripts/build_libsodium.command, fora do Git.
let sodium = "\(Context.packageDirectory)/../build/libsodium"
let sodiumHeaders: [SwiftSetting] = [.unsafeFlags(["-Xcc", "-I\(sodium)/include"])]

let package = Package(
    name: "CadernoSwift",
    platforms: [.macOS(.v14)],
    targets: [
        .target(
            name: "CSodium",
            cSettings: [.unsafeFlags(["-I\(sodium)/include"])],
            linkerSettings: [.unsafeFlags(["\(sodium)/lib/libsodium.a"])]
        ),
        // Formato CPV1 e arquivos. Não depende das telas.
        .target(name: "Cofre", dependencies: ["CSodium"], swiftSettings: sodiumHeaders),
        // Regras e fluxos do caderno, sem telas.
        .target(name: "Nucleo", dependencies: ["Cofre"], swiftSettings: sodiumHeaders),
        .target(name: "Interface", dependencies: ["Nucleo"], swiftSettings: sodiumHeaders),
        .executableTarget(name: "Caderno", dependencies: ["Interface"], swiftSettings: sodiumHeaders),
        // Ferramentas de teste. Não vão no aplicativo.
        .executableTarget(name: "CofrePonte", dependencies: ["Cofre"], swiftSettings: sodiumHeaders),
        .executableTarget(name: "Ensaio", dependencies: ["Interface"], swiftSettings: sodiumHeaders),
        .testTarget(name: "CofreTests", dependencies: ["Cofre"], swiftSettings: sodiumHeaders),
        .testTarget(name: "NucleoTests", dependencies: ["Nucleo"], swiftSettings: sodiumHeaders),
    ]
)
