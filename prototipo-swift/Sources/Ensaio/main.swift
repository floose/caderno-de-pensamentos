import AppKit
import Interface

// Ensaios com dados inventados. Só --janela mostra algo na tela. Uso:
//   Ensaio --imagens <pasta>    desenha as telas em arquivos
//   Ensaio --interacao          exercita atalhos, edição e rascunhos na janela real, fora da tela
//   Ensaio --janela <pasta>     abre a janela real por alguns segundos e captura só ela

let arguments = CommandLine.arguments.dropFirst()
guard arguments.first == "--interacao" || (["--imagens", "--janela"].contains(arguments.first) && arguments.count == 2) else {
    print("Uso: Ensaio --imagens <pasta> | --interacao | --janela <pasta>")
    exit(2)
}
NSApplication.shared.setActivationPolicy(arguments.first == "--janela" ? .regular : .prohibited)
Task { @MainActor in
    do {
        if arguments.first == "--interacao" { exit(try await Interaction.run() ? 0 : 1) }
        if arguments.first == "--janela" { exit(try await OnScreen.run(to: URL(filePath: arguments.last!)) ? 0 : 1) }
        try await Offscreen.run(to: URL(filePath: arguments.last!))
        exit(0)
    } catch {
        print("ERRO \(error)")
        exit(1)
    }
}
NSApplication.shared.run()
