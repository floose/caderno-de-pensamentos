import Nucleo
import SwiftUI

public struct RootView: View {
    let workspace: Workspace

    public init(workspace: Workspace) { self.workspace = workspace }

    public var body: some View {
        let notebook = workspace.notebook
        Group {
            if notebook.isOpen { OpenView(workspace: workspace) } else { LockedView(workspace: workspace) }
        }
        .overlay { if let activity = notebook.activity { ActivityBadge(text: activity) } }
        .font(.system(size: 13)).foregroundStyle(Palette.ink).tint(Palette.accent)
        .frame(minWidth: Metrics.minimumWindowSize.width, maxWidth: .infinity,
               minHeight: Metrics.minimumWindowSize.height, maxHeight: .infinity)
        .background(Palette.window).ignoresSafeArea()
        .onChange(of: notebook.fileName, initial: true) { workspace.nameWindow() }
        .onExitCommand { workspace.run { await $0.escape() } }
    }
}

private struct ActivityBadge: View {
    let text: String

    var body: some View {
        HStack(spacing: 10) { ProgressView().controlSize(.small); Text(text) }
            .padding(.horizontal, 18).padding(.vertical, 12).background(.regularMaterial, in: .capsule)
            .shadow(color: .black.opacity(0.15), radius: 10, y: 3)
    }
}

/// Três colunas; no modo expandido resta só o editor, que nunca é recriado.
private struct OpenView: View {
    let workspace: Workspace

    var body: some View {
        HStack(spacing: 0) {
            if workspace.notebook.writingMode == .normal {
                SidebarView(workspace: workspace).frame(width: Metrics.sidebarWidth)
                Palette.line.frame(width: 1)
                NoteListView(workspace: workspace).frame(width: Metrics.listWidth)
                Palette.line.frame(width: 1)
            }
            EditorPane(workspace: workspace)
        }
    }
}

struct LockedView: View {
    let workspace: Workspace

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 14) {
                Spacer()
                Button("Sobre") { workspace.showAbout() }.buttonStyle(.link).font(.system(size: 11)).foregroundStyle(Palette.accent)
                VersionLink(workspace: workspace)
            }.padding(.horizontal, 20).frame(height: Metrics.barHeight)
            Spacer()
            AppIconImage(size: 104)
            Text("Seu caderno começa com uma ideia.").font(.system(size: 27, weight: .semibold, design: .serif)).padding(.top, 14)
            Text("Abra ou crie uma base criptografada para começar.").foregroundStyle(Palette.muted).padding(.top, 7)
            HStack(spacing: 10) {
                Button("Escolher base…") { workspace.run { await $0.chooseVault() } }.buttonStyle(CadernoButtonStyle(prominent: true))
                Button("Criar base…") { workspace.run { await $0.createVault() } }.buttonStyle(CadernoButtonStyle())
            }.padding(.top, 26)
            note.padding(.top, 40)
            Spacer()
            Spacer().frame(height: Metrics.barHeight)
        }.frame(maxWidth: .infinity)
    }

    private var note: some View {
        VStack(spacing: 5) {
            Text("Onde fica a sua base?").fontWeight(.semibold)
            Text("Em um arquivo que você escolhe. O macOS dá ao Caderno acesso apenas a esse arquivo, e não ao resto da pasta. "
                + "A senha nunca é guardada e não pode ser recuperada.")
                .foregroundStyle(Palette.muted).multilineTextAlignment(.center)
        }.font(.system(size: 12)).frame(maxWidth: 420)
    }
}
