import Cofre
import Nucleo
import SwiftUI

/// Imagens lado a lado, com nome e tamanho. Aceita arquivos arrastados.
struct AttachmentStrip: View {
    let workspace: Workspace
    @State private var isTargeted = false

    var body: some View {
        let notebook = workspace.notebook
        let images = notebook.editor.attachments
        let isNormal = notebook.writingMode == .normal
        Group {
            if isNormal || !images.isEmpty {
                ScrollView(.horizontal) {
                    LazyHStack(spacing: 14) {
                        ForEach(images) { ImageCard(workspace: workspace, image: $0) }
                        addButton(isCompact: images.isEmpty)
                    }.padding(.horizontal, isNormal ? 54 : 24).padding(.vertical, 12)
                }.frame(height: images.isEmpty ? 64 : Metrics.cardSize.height + 24)
            }
        }
        .dropDestination(for: URL.self) { urls, _ in
            workspace.run { book in for url in urls { await book.addImage(from: url) } }
            return !urls.isEmpty
        } isTargeted: { isTargeted = $0 }
    }

    private func addButton(isCompact: Bool) -> some View {
        Button { workspace.run { await $0.addImage() } } label: {
            let layout = isCompact ? AnyLayout(HStackLayout(spacing: 8)) : AnyLayout(VStackLayout(spacing: 7))
            layout { Image(systemName: "plus"); Text("Arraste, cole ou clique") }
                .font(.system(size: 11.5)).foregroundStyle(Palette.muted)
                .frame(width: isCompact ? 200 : Metrics.cardSize.width, height: isCompact ? 38 : Metrics.cardSize.height)
                .background(isTargeted ? Palette.control : .clear, in: .rect(cornerRadius: 10))
                .overlay { RoundedRectangle(cornerRadius: 10).strokeBorder(Palette.line, style: StrokeStyle(lineWidth: 1, dash: [4, 3])) }
                .contentShape(.rect)
        }.buttonStyle(.plain).accessibilityLabel("Adicionar imagem")
    }
}

private struct ImageCard: View {
    let workspace: Workspace
    let image: Attachment
    @State private var thumbnail: CGImage?

    var body: some View {
        VStack(spacing: 0) {
            Button { workspace.showImage(image.id) } label: {
                ZStack {
                    Palette.card
                    if let thumbnail { Image(decorative: thumbnail, scale: 2).resizable().scaledToFill() }
                }.frame(width: Metrics.cardSize.width, height: Metrics.thumbnailHeight).clipped().contentShape(.rect)
            }.buttonStyle(.plain).help("Clique para ampliar").accessibilityLabel("Ampliar \(image.name)")
            HStack(spacing: 6) {
                Text(image.name).lineLimit(1).truncationMode(.middle)
                Spacer(minLength: 0)
                Text(NoteText.imageSize(image.data.count)).foregroundStyle(Palette.muted).layoutPriority(1)
                Menu { actions } label: { Image(systemName: "ellipsis") }
                    .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().accessibilityLabel("Ações de \(image.name)")
            }.font(.system(size: 11.5)).padding(.horizontal, 10).frame(height: Metrics.cardSize.height - Metrics.thumbnailHeight).background(Palette.card)
        }
        .frame(width: Metrics.cardSize.width).clipShape(.rect(cornerRadius: 10))
        .overlay { RoundedRectangle(cornerRadius: 10).strokeBorder(Palette.line) }
        .contextMenu { actions }
        // Decodificar fora da tela principal mantém a nota responsiva com muitas imagens.
        .task(id: image.id) {
            let data = image.data
            thumbnail = await Task.detached { try? Images.preview(data, maximumSide: 480) }.value
        }
    }

    @ViewBuilder private var actions: some View {
        Button("Ampliar") { workspace.showImage(image.id) }
        Button("Renomear…") { workspace.run { await $0.renameImage(image.id) } }
        Button("Remover…") { workspace.run { await $0.removeImage(image.id) } }
    }
}
