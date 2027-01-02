import Nucleo
import Observation
import SwiftUI

/// Posição na sequência de imagens de uma nota; para na primeira e na última.
@MainActor @Observable final class ImageGallery {
    let images: [Attachment]
    private(set) var index: Int

    /// `images` não pode ser vazio.
    init(_ images: [Attachment], startingAt index: Int = 0) {
        self.images = images
        self.index = index
    }

    var current: Attachment { images[index] }
    var position: String { "\(index + 1) de \(images.count)" }

    func canMove(_ step: Int) -> Bool { images.indices.contains(index + step) }
    func move(_ step: Int) { if canMove(step) { index += step } }
}

/// Imagens da nota ampliadas até caber na janela, uma por vez, sem passar do tamanho original.
struct ImageDialog: View {
    let gallery: ImageGallery
    let close: () -> Void
    /// Área comum a todas as imagens: fixa, para a folha não pular na navegação nem encolher e cortar.
    private let area: CGSize
    @State private var picture: Picture?

    private struct Picture { let id: String, image: CGImage? }

    private static let barHeight: CGFloat = 50
    private static let minimumArea = CGSize(width: 320, height: 160)
    private static let maximumPixels = 2400

    init(gallery: ImageGallery, limit: CGSize, close: @escaping () -> Void) {
        self.gallery = gallery
        self.close = close
        let available = CGSize(width: limit.width, height: limit.height - Self.barHeight)
        area = gallery.images.reduce(Self.minimumArea) { area, image in
            guard let size = try? Images.size(image.data) else { return area }
            let fitted = Self.fit(size, in: available)
            return CGSize(width: max(area.width, fitted.width), height: max(area.height, fitted.height))
        }
    }

    /// Tamanho da folha que mostra qualquer das imagens inteira e a barra.
    var sheetSize: CGSize { CGSize(width: area.width, height: area.height + Self.barHeight) }

    private static func fit(_ size: CGSize, in area: CGSize) -> CGSize {
        let scale = min(1, area.width / size.width, area.height / size.height)
        return CGSize(width: size.width * scale, height: size.height * scale)
    }

    var body: some View {
        VStack(spacing: 0) {
            content.frame(width: area.width, height: area.height)
            HStack(spacing: 10) {
                Text(gallery.current.name).lineLimit(1).truncationMode(.middle).foregroundStyle(Palette.muted)
                Spacer(minLength: 0)
                if gallery.images.count > 1 { navigation }
                Button("Fechar", action: close).buttonStyle(CadernoButtonStyle()).keyboardShortcut(.defaultAction)
            }.font(.system(size: 12)).padding(.horizontal, 14).frame(width: area.width, height: Self.barHeight)
        }
        .closesOnEscape(close)
        // Só a imagem exibida fica decodificada; trocar depressa descarta as intermediárias.
        .task(id: gallery.index) {
            let current = gallery.current, pixels = Self.maximumPixels
            let image = await Task.detached { try? Images.preview(current.data, maximumSide: pixels) }.value
            if !Task.isCancelled { picture = Picture(id: current.id, image: image) }
        }
    }

    @ViewBuilder private var content: some View {
        if let picture, picture.id == gallery.current.id {
            if let image = picture.image {
                let size = Self.fit(CGSize(width: image.width, height: image.height), in: area)
                Image(decorative: image, scale: 1).resizable().interpolation(.high).frame(width: size.width, height: size.height)
                    .accessibilityLabel(gallery.current.name)
            } else {
                Text("Não foi possível exibir esta imagem.").foregroundStyle(Palette.muted)
            }
        } else {
            Color.clear
        }
    }

    private var navigation: some View {
        HStack(spacing: 6) {
            arrow("chevron.left", "Imagem anterior (←)", step: -1, key: .leftArrow)
            Text(gallery.position).monospacedDigit().foregroundStyle(Palette.muted)
            arrow("chevron.right", "Próxima imagem (→)", step: 1, key: .rightArrow)
        }.fixedSize()
    }

    /// Nas pontas o botão só esmaece: desativado, a tecla soaria o alerta do sistema.
    private func arrow(_ symbol: String, _ label: String, step: Int, key: KeyEquivalent) -> some View {
        Button { gallery.move(step) } label: { Image(systemName: symbol).frame(width: 22, height: 22).contentShape(.rect) }
            .buttonStyle(.plain).keyboardShortcut(key, modifiers: []).opacity(gallery.canMove(step) ? 1 : 0.3)
            .help(label).accessibilityLabel(label)
    }
}

extension View {
    /// Fecha a folha com Esc mesmo sem foco em nenhum campo; `onExitCommand` exige foco.
    func closesOnEscape(_ close: @escaping () -> Void) -> some View {
        background { Button("", action: close).keyboardShortcut(.cancelAction).hidden() }
    }
}
