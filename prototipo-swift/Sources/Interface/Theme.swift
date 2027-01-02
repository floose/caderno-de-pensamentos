import AppKit
import Nucleo
import SwiftUI

/// Identidade azul da versão em Swift, com variantes clara e escura que seguem o sistema.
///
/// O azul do ícone (#007AFF) não tem contraste para texto pequeno; aqui se usa um tom mais profundo.
enum Palette {
    static let window = dynamic(0xFFFFFF, 0x1B1D21)
    static let sidebar = dynamic(0xEBF0F7, 0x252931)
    static let list = dynamic(0xF8FAFD, 0x202329)
    static let ink = dynamic(0x1A1D23, 0xECEFF4)
    static let muted = dynamic(0x576170, 0x9BA5B4)
    static let line = dynamic(0xD8DFE9, 0x383E48)
    static let selection = dynamic(0x0060D0, 0x0A62CC)
    static let accent = dynamic(0x0062D6, 0x6CB5FF)
    static let card = dynamic(0xF2F6FB, 0x272B33)
    static let desk = dynamic(0xE2E9F3, 0x131519)
    static let page = dynamic(0xFFFFFF, 0x1B1D21)
    static let count = dynamic(0xB3261E, 0xFF8A80)
    static let control = Color.primary.opacity(0.07)

    static let inkText = nsColor(0x1A1D23, 0xECEFF4)
    static let mutedText = nsColor(0x576170, 0x9BA5B4)
    static let accentText = nsColor(0x0062D6, 0x6CB5FF)
    static let codeText = nsColor(0xE8EEF6, 0x2D323B)

    private static func dynamic(_ light: Int, _ dark: Int) -> Color { Color(nsColor: nsColor(light, dark)) }

    private static func nsColor(_ light: Int, _ dark: Int) -> NSColor {
        NSColor(name: nil) { appearance in
            let value = appearance.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? dark : light
            return NSColor(srgbRed: CGFloat(value >> 16 & 0xFF) / 255, green: CGFloat(value >> 8 & 0xFF) / 255,
                           blue: CGFloat(value & 0xFF) / 255, alpha: 1)
        }
    }
}

enum Metrics {
    static let windowSize = NSSize(width: 1320, height: 852)
    static let minimumWindowSize = NSSize(width: 1000, height: 620)
    static let sidebarWidth: CGFloat = 226
    static let listWidth: CGFloat = 290
    static let barHeight: CGFloat = 52
    static let footerHeight: CGFloat = 36
    static let pageWidth: CGFloat = 760
    static let pagePadding: CGFloat = 84
    static let cardSize = CGSize(width: 176, height: 126)
    static let thumbnailHeight: CGFloat = 92
    /// Espaço dos botões de fechar, minimizar e ampliar.
    static let windowControlsWidth: CGFloat = 80
}

enum Typeface {
    static func serif(_ size: CGFloat, _ weight: NSFont.Weight = .regular) -> NSFont {
        let base = NSFont.systemFont(ofSize: size, weight: weight)
        return base.fontDescriptor.withDesign(.serif).flatMap { NSFont(descriptor: $0, size: size) } ?? base
    }

    static var titleFont: NSFont { serif(31, .semibold) }
    static let title = Font(titleFont as CTFont)
    static let heading = Font.system(size: 21, weight: .semibold, design: .serif)
}

/// Botão do desenho: principal em azul ou secundário discreto.
struct CadernoButtonStyle: ButtonStyle {
    var prominent = false
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 13, weight: prominent ? .semibold : .regular))
            .foregroundStyle(prominent ? Color.white : Palette.ink)
            .padding(.horizontal, 12).frame(minHeight: 28)
            .background(prominent ? Palette.selection : Palette.control, in: .rect(cornerRadius: 8))
            .opacity(isEnabled ? (configuration.isPressed ? 0.7 : 1) : 0.4)
            .contentShape(.rect)
    }
}

/// Ícone da barra de ferramentas, com nome para o VoiceOver e dica com o atalho.
struct ToolButton: View {
    let title: String
    let symbol: String
    var help: String?
    var isFilled = false
    let action: () -> Void

    var body: some View {
        Button(action: action) { ToolIcon(symbol: symbol, isFilled: isFilled) }
            .buttonStyle(.plain).help(help ?? title).accessibilityLabel(title)
    }
}

struct ToolIcon: View {
    let symbol: String
    var isFilled = false

    var body: some View {
        Image(systemName: symbol).font(.system(size: 14))
            .frame(width: 32, height: 30)
            .background(isFilled ? Palette.control : .clear, in: .rect(cornerRadius: 8))
            .foregroundStyle(Palette.ink).contentShape(.rect)
    }
}

/// Link discreto com a versão, que abre os recursos e as novidades.
struct VersionLink: View {
    let workspace: Workspace
    var label = AppIdentity.versionLabel

    var body: some View {
        Button(label) { workspace.showVersion() }
            .buttonStyle(.link).font(.system(size: 11)).tint(Palette.accent).foregroundStyle(Palette.accent)
            .help("Ver os recursos e as novidades")
    }
}
