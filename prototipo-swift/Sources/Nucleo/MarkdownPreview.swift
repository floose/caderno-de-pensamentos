import Foundation

/// Trecho de texto com estilo, derivado do Markdown.
public struct PreviewSegment: Equatable, Sendable {
    public enum Style: Hashable, Sendable {
        case bold, italic, strike, code, link, quote, bullet, rule, notice
        case heading(Int)
    }

    public var text: String
    public var styles: Set<Style> = []
}

/// Visualização local do Markdown. Não executa HTML, não abre links, arquivos nem rede.
public enum MarkdownPreview {
    static let maximumCharacters = 1_048_576
    static let maximumSegments = 20_000

    /// Converte a fonte em texto estilizado; fórmulas aparecem literais.
    public static func render(_ source: String) -> [PreviewSegment] {
        guard source.unicodeScalars.count <= maximumCharacters else {
            return [PreviewSegment(text: "Visualização limitada a 1 MiB. O texto original continua disponível em Editar.", styles: [.notice])]
        }
        let protected = Formulas(source)
        let options = AttributedString.MarkdownParsingOptions(
            allowsExtendedAttributes: false, interpretedSyntax: .full, failurePolicy: .returnPartiallyParsedIfPossible
        )
        guard let parsed = try? AttributedString(markdown: protected.text, options: options) else {
            return [PreviewSegment(text: source)]
        }
        var builder = PreviewBuilder(formulas: protected)
        for run in parsed.runs { builder.add(run, text: String(parsed[run.range].characters)) }
        return builder.segments
    }
}

/// Troca fórmulas por marcas que o Markdown não altera e as devolve no fim.
private struct Formulas {
    private(set) var text = ""
    private var sources: [String] = []
    private let prefix = "FORMULA" + UUID().uuidString.replacingOccurrences(of: "-", with: "") + "N"

    // Código vem antes na alternância: um cifrão dentro dele não é fórmula.
    private static let pattern = try! NSRegularExpression(pattern: #"""
        ^\ {0,3}(`{3,}|~{3,})[\s\S]*?(?:^\ {0,3}\1[`~]*[\ \t]*$|\z)
        |^(?:\ {4}|\t).*$
        |(?<!`)(`+)(?!`)(?:(?!\n[\ \t]*\n)[\s\S])*?(?<!`)\2(?!`)
        |(?<block>^[\ \t]*\$\$[\ \t]*\n[\s\S]*?^[\ \t]*\$\$[\ \t]*$|^[\ \t]*\$\$.*\S.*\$\$[\ \t]*$)
        |(?<inline>(?<!\\)\$(?!\$)[^$\n]+?(?<!\\)\$(?!\$))
        """#, options: [.anchorsMatchLines, .allowCommentsAndWhitespace])

    init(_ source: String) {
        let whole = source as NSString
        var output = ""
        var position = 0
        for match in Self.pattern.matches(in: source, range: NSRange(location: 0, length: whole.length)) {
            let isBlock = match.range(withName: "block").location != NSNotFound
            guard isBlock || match.range(withName: "inline").location != NSNotFound else { continue }
            output += whole.substring(with: NSRange(location: position, length: match.range.location - position))
            let mark = "\(prefix)\(sources.count)E"
            output += isBlock ? "\n\n\(mark)\n\n" : mark
            sources.append(whole.substring(with: match.range))
            position = NSMaxRange(match.range)
        }
        text = output + whole.substring(from: position)
    }

    func restore(_ text: String) -> String {
        guard text.contains(prefix) else { return text }
        var result = ""
        for (index, part) in text.components(separatedBy: prefix).enumerated() {
            let digits = part.prefix { $0.isNumber }
            if index > 0, let number = Int(digits), sources.indices.contains(number) {
                result += sources[number] + part.dropFirst(digits.count + 1)
            } else {
                result += part
            }
        }
        return result
    }
}

/// Junta os trechos analisados, quebrando linhas entre blocos.
private struct PreviewBuilder {
    let formulas: Formulas
    private(set) var segments: [PreviewSegment] = []
    private var block: [Int] = []
    private var items = Set<Int>()
    private var html = InlineHTML()

    init(formulas: Formulas) { self.formulas = formulas }

    mutating func add(_ run: AttributedString.Runs.Run, text: String) {
        let components = run.presentationIntent?.components ?? []
        open(components)
        if components.contains(where: { $0.kind == .thematicBreak }) {
            append("────────────────────────", [.rule])
            return
        }
        let inline = run.inlinePresentationIntent ?? []
        if inline.contains(.inlineHTML) || inline.contains(.blockHTML) {
            for (piece, styles) in html.read(text) { append(piece, styles.union(blockStyles(components))) }
            return
        }
        guard !html.isBlocked else { return }
        var styles = blockStyles(components).union(inlineStyles(inline)).union(html.styles)
        if run.link != nil { styles.insert(.link) }
        if run.imageURL != nil {
            append(text.isEmpty ? "" : "[imagem: \(text)]", styles)
        } else if inline.contains(.softBreak) || inline.contains(.lineBreak) {
            append("\n", styles)
        } else {
            append(formulas.restore(text), styles)
        }
    }

    /// Começa uma linha quando o bloco muda e põe a marca do item de lista.
    private mutating func open(_ components: [PresentationIntent.IntentType]) {
        let identity = components.map(\.identity)
        guard identity != block else { return }
        let isSameRow = Self.row(components) != nil && Self.row(components) == row
        row = Self.row(components)
        block = identity
        if isSameRow { append("\t", []); return }
        if let last = segments.last, !last.text.hasSuffix("\n") { append("\n", []) }
        guard let index = components.firstIndex(where: { if case .listItem = $0.kind { true } else { false } }),
              case .listItem(let ordinal) = components[index].kind, items.insert(components[index].identity).inserted else { return }
        let isOrdered = components[(index + 1)...].first.map { $0.kind == .orderedList } ?? false
        let depth = components.count { $0.kind == .orderedList || $0.kind == .unorderedList }
        append(String(repeating: "    ", count: max(0, depth - 1)) + (isOrdered ? "\(ordinal). " : "• "), [.bullet])
    }

    private var row: Int?

    private static func row(_ components: [PresentationIntent.IntentType]) -> Int? {
        components.first { if case .tableRow = $0.kind { true } else { $0.kind == .tableHeaderRow } }?.identity
    }

    private func blockStyles(_ components: [PresentationIntent.IntentType]) -> Set<PreviewSegment.Style> {
        var styles = Set<PreviewSegment.Style>()
        for component in components {
            switch component.kind {
            case .header(let level): styles.insert(.heading(level))
            case .codeBlock: styles.insert(.code)
            case .blockQuote: styles.insert(.quote)
            case .tableHeaderRow: styles.insert(.bold)
            default: break
            }
        }
        return styles
    }

    private func inlineStyles(_ intent: InlinePresentationIntent) -> Set<PreviewSegment.Style> {
        var styles = Set<PreviewSegment.Style>()
        if intent.contains(.stronglyEmphasized) { styles.insert(.bold) }
        if intent.contains(.emphasized) { styles.insert(.italic) }
        if intent.contains(.strikethrough) { styles.insert(.strike) }
        if intent.contains(.code) { styles.insert(.code) }
        return styles
    }

    private mutating func append(_ text: String, _ styles: Set<PreviewSegment.Style>) {
        guard !text.isEmpty, segments.count < MarkdownPreview.maximumSegments else { return }
        guard segments.count < MarkdownPreview.maximumSegments - 1 else {
            segments.append(PreviewSegment(text: "\nPré-visualização abreviada; o texto completo continua disponível em Editar.", styles: [.notice]))
            return
        }
        segments.append(PreviewSegment(text: text, styles: styles))
    }
}

/// Aproveita só a ênfase do HTML e descarta elementos ativos com o conteúdo deles.
private struct InlineHTML {
    private static let blocked: Set = ["script", "style", "iframe", "object", "embed", "svg", "form"]
    private static let emphasis: [String: PreviewSegment.Style] = [
        "strong": .bold, "b": .bold, "em": .italic, "i": .italic, "del": .strike, "s": .strike, "code": .code,
    ]
    private var open: [(name: String, style: PreviewSegment.Style)] = []
    private var ignored: [String] = []

    var isBlocked: Bool { !ignored.isEmpty }
    var styles: Set<PreviewSegment.Style> { Set(open.map(\.style)) }

    /// Separa etiquetas e texto; atributos nunca são lidos.
    mutating func read(_ html: String) -> [(String, Set<PreviewSegment.Style>)] {
        var output: [(String, Set<PreviewSegment.Style>)] = []
        var rest = html[...]
        while let start = rest.firstIndex(of: "<") {
            if !isBlocked { output.append((String(rest[..<start]), styles)) }
            guard let end = rest[start...].firstIndex(of: ">") else { return output }
            tag(rest[rest.index(after: start)..<end])
            rest = rest[rest.index(after: end)...]
        }
        if !isBlocked { output.append((String(rest), styles)) }
        return output
    }

    private mutating func tag(_ content: Substring) {
        let isClosing = content.hasPrefix("/")
        let name = content.drop { $0 == "/" }.prefix { $0.isLetter || $0.isNumber }.lowercased()
        if isClosing {
            if ignored.last == name { ignored.removeLast() }
            if !isBlocked, let index = open.lastIndex(where: { $0.name == name }) { open.remove(at: index) }
        } else if Self.blocked.contains(name) {
            ignored.append(name)
        } else if !isBlocked, let style = Self.emphasis[name] {
            open.append((name, style))
        }
    }
}
