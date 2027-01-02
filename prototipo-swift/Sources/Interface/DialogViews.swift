import Nucleo
import SwiftUI

/// Moldura comum: título, mensagem, conteúdo e botões à direita.
struct DialogFrame<Content: View, Actions: View>: View {
    let title: String
    let message: String
    var width: CGFloat = 440
    @ViewBuilder let content: Content
    @ViewBuilder let actions: Actions

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(title).font(Typeface.heading)
            Text(message).foregroundStyle(Palette.muted).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
            content
            HStack(spacing: 8) { Spacer(); actions }.padding(.top, 8)
        }
        .font(.system(size: 13)).padding(24).frame(width: width, alignment: .leading)
    }
}

extension DialogFrame where Content == EmptyView {
    init(title: String, message: String, @ViewBuilder actions: () -> Actions) {
        self.init(title: title, message: message, content: { EmptyView() }, actions: actions)
    }
}

/// Campo de senha; o texto existe só enquanto a folha está aberta.
struct PasswordField: View {
    let label: String
    @Binding var text: String

    var body: some View {
        PlainField { SecureField(label, text: $text) }
    }
}

/// Aparência comum dos campos de uma linha.
struct PlainField<Field: View>: View {
    @ViewBuilder let field: Field

    var body: some View {
        field.textFieldStyle(.plain).lineLimit(1).padding(.horizontal, 10).frame(height: 34)
            .background(Palette.control, in: .rect(cornerRadius: 8))
            .overlay { RoundedRectangle(cornerRadius: 8).strokeBorder(Palette.line) }
    }
}

struct PasswordDialog: View {
    let title: String, message: String, action: String
    let answer: (String?) -> Void
    @State private var password = ""
    @FocusState private var isFocused: Bool

    var body: some View {
        VStack(spacing: 10) {
            AppIconImage(size: 84)
            Text(title).font(Typeface.heading)
            Text(message).foregroundStyle(Palette.muted).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            PasswordField(label: "Senha da base", text: $password).focused($isFocused).padding(.top, 8)
            HStack(spacing: 8) {
                Button("Cancelar") { answer(nil) }.buttonStyle(CadernoButtonStyle()).keyboardShortcut(.cancelAction)
                Button(action) { answer(password) }.buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
            }.padding(.top, 10)
        }
        .font(.system(size: 13)).padding(28).frame(width: 380).onAppear { isFocused = true }
    }
}

struct TextDialog: View {
    let title: String, message: String, action: String
    @State var text: String
    let answer: (String?) -> Void
    @FocusState private var isFocused: Bool

    var body: some View {
        DialogFrame(title: title, message: message) {
            PlainField { TextField(message, text: $text) }.focused($isFocused)
        } actions: {
            Button("Cancelar") { answer(nil) }.buttonStyle(CadernoButtonStyle()).keyboardShortcut(.cancelAction)
            Button(action) { answer(text) }.buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
        }.onAppear { isFocused = true }
    }
}

struct PasswordChangeDialog: View {
    let attempt: @MainActor (String, String) async -> String?
    let answer: (Bool) -> Void
    @State private var current = ""
    @State private var new = ""
    @State private var confirmation = ""
    @State private var problem: String?
    @State private var isWorking = false
    @FocusState private var isFocused: Bool

    var body: some View {
        DialogFrame(title: "Alterar senha", message: "A base será protegida pela nova senha. Backups e cópias antigas continuam "
            + "abrindo com a senha anterior. Não há como recuperar uma senha esquecida.") {
            PasswordField(label: "Senha atual", text: $current).focused($isFocused)
            PasswordField(label: "Nova senha", text: $new)
            PasswordField(label: "Confirmar nova senha", text: $confirmation)
            Text(isWorking ? "Alterando a senha…" : problem ?? " ").foregroundStyle(isWorking ? Palette.muted : Palette.count)
                .fixedSize(horizontal: false, vertical: true)
        } actions: {
            Button("Cancelar") { answer(false) }.buttonStyle(CadernoButtonStyle()).keyboardShortcut(.cancelAction)
            Button("Alterar senha", action: submit).buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
        }.disabled(isWorking).onAppear { isFocused = true }
    }

    private func submit() {
        problem = PasswordRules.problem(current: current, new: new, confirmation: confirmation)
        guard problem == nil else { return }
        isWorking = true
        Task {
            problem = await attempt(current, new)
            isWorking = false
            if problem == nil { answer(true) }
        }
    }
}

struct CollectionOption: Identifiable, Equatable {
    let id: String?
    let label: String
}

/// Lista pesquisável de coleções; setas escolhem e Retorno aplica.
struct CollectionSwitcher: View {
    let options: [CollectionOption]
    let current: String?
    let answer: (CollectionOption?) -> Void
    @State private var search = ""
    @State private var index: Int?
    @FocusState private var isFocused: Bool

    private var visible: [CollectionOption] {
        search.isEmpty ? options : options.filter { $0.label.range(of: search, options: .caseInsensitive) != nil }
    }
    private var selected: Int { min(index ?? visible.firstIndex { $0.id == current } ?? 0, max(visible.count - 1, 0)) }

    var body: some View {
        DialogFrame(title: "Filtrar por coleção", message: "Digite para buscar e use as setas para escolher.", width: 420) {
            PlainField { TextField("Buscar coleção", text: $search) }.focused($isFocused)
                .onKeyPress(.downArrow) { move(1) }.onKeyPress(.upArrow) { move(-1) }
                .onChange(of: search) { index = nil }
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 1) {
                        if visible.isEmpty { Text("Nenhuma coleção encontrada").foregroundStyle(Palette.muted).padding(8) }
                        ForEach(Array(visible.enumerated()), id: \.offset) { offset, option in row(option, isSelected: offset == selected) }
                    }
                }.frame(height: 230).onChange(of: selected) { proxy.scrollTo(selected) }
            }
        } actions: {
            Button("Cancelar") { answer(nil) }.buttonStyle(CadernoButtonStyle()).keyboardShortcut(.cancelAction)
            Button("Filtrar") { answer(visible[selected]) }.buttonStyle(CadernoButtonStyle(prominent: true))
                .keyboardShortcut(.defaultAction).disabled(visible.isEmpty)
        }.onAppear { isFocused = true }
    }

    private func row(_ option: CollectionOption, isSelected: Bool) -> some View {
        Button { answer(option) } label: {
            Text(option.label).lineLimit(1).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 10).frame(height: 28)
                .background(isSelected ? Palette.selection : .clear, in: .rect(cornerRadius: 7))
                .foregroundStyle(isSelected ? .white : Palette.ink).contentShape(.rect)
        }.buttonStyle(.plain)
    }

    private func move(_ step: Int) -> KeyPress.Result {
        index = min(max(selected + step, 0), max(visible.count - 1, 0))
        return .handled
    }
}

/// O que o aplicativo faz e o que mudou em cada versão. Responde verdadeiro para abrir o "Sobre".
struct VersionDialog: View {
    enum Tab: String, CaseIterable { case features = "Recursos", news = "Novidades" }
    @State var tab = Tab.features
    let answer: (_ opensAbout: Bool) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("Caderno \(AppIdentity.version)").font(Typeface.heading)
                Spacer()
                Picker("Conteúdo", selection: $tab) { ForEach(Tab.allCases, id: \.self) { Text($0.rawValue) } }
                    .pickerStyle(.segmented).labelsHidden().fixedSize()
            }
            // A identidade própria faz cada aba começar do alto.
            PreviewTextView(source: tab == .features ? Features.load() : ReleaseNotes.load(), onEscape: { answer(false) }).id(tab)
            HStack {
                Button("Sobre o Caderno") { answer(true) }.buttonStyle(.link).foregroundStyle(Palette.accent)
                Spacer()
                Button("Fechar") { answer(false) }.buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
            }
        }
        .padding(24).frame(width: 640, height: 560).onExitCommand { answer(false) }
    }
}

struct AboutDialog: View {
    let close: () -> Void

    var body: some View {
        VStack(spacing: 6) {
            AppIconImage(size: 88).padding(.bottom, 8)
            Text(AppIdentity.name).font(Typeface.heading)
            Text(AppIdentity.versionLabel).foregroundStyle(Palette.muted).textSelection(.enabled)
            Text("Autor: \(AppIdentity.author)").padding(.top, 10)
            Link("Código no GitHub", destination: AppIdentity.repository).foregroundStyle(Palette.accent).help(AppIdentity.repository.absoluteString)
            Button("Fechar", action: close).buttonStyle(CadernoButtonStyle(prominent: true)).keyboardShortcut(.defaultAction).padding(.top, 18)
        }
        .font(.system(size: 13)).padding(28).frame(width: 340).onExitCommand(perform: close)
    }
}

/// Imagem ampliada até caber na janela, sem passar do tamanho original.
struct ImageDialog: View {
    let image: CGImage
    let name: String
    let limit: CGSize
    let close: () -> Void

    private static let barHeight: CGFloat = 50
    private static let minimumArea = CGSize(width: 320, height: 160)

    /// Tamanho da imagem inteira, reduzida se necessário.
    private var size: CGSize {
        let width = CGFloat(image.width), height = CGFloat(image.height)
        let scale = min(1, limit.width / width, (limit.height - Self.barHeight) / height)
        return CGSize(width: width * scale, height: height * scale)
    }

    /// Área da imagem: fixa, pois com um mínimo a folha encolhe e corta a imagem.
    private var area: CGSize {
        CGSize(width: max(size.width, Self.minimumArea.width), height: max(size.height, Self.minimumArea.height))
    }

    /// Tamanho da folha que mostra a imagem inteira e a barra.
    var sheetSize: CGSize { CGSize(width: area.width, height: area.height + Self.barHeight) }

    var body: some View {
        VStack(spacing: 0) {
            Image(decorative: image, scale: 1).resizable().interpolation(.high).frame(width: size.width, height: size.height)
                .accessibilityLabel(name)
                .frame(width: area.width, height: area.height)
            HStack {
                Text(name).lineLimit(1).truncationMode(.middle).foregroundStyle(Palette.muted)
                Spacer()
                Button("Fechar", action: close).buttonStyle(CadernoButtonStyle()).keyboardShortcut(.defaultAction)
            }.font(.system(size: 12)).padding(.horizontal, 14).frame(width: area.width, height: Self.barHeight)
        }.onExitCommand(perform: close)
    }
}

struct AppIconImage: View {
    let size: CGFloat

    /// Símbolo do pacote ou, rodando da fonte, o arquivo em `CADERNO_ICONE`.
    private static let image = Bundle.main.url(forResource: "simbolo", withExtension: "png").flatMap(NSImage.init(contentsOf:))
        ?? ProcessInfo.processInfo.environment["CADERNO_ICONE"].flatMap(NSImage.init(contentsOfFile:)) ?? NSImage()

    var body: some View {
        // Como modelo, o símbolo escuro acompanha a cor do texto no modo escuro.
        Image(nsImage: Self.image).renderingMode(.template).resizable().interpolation(.high).foregroundStyle(Palette.ink).frame(width: size, height: size).accessibilityHidden(true)
    }
}
