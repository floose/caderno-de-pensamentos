import Cofre
import Foundation

extension Unicode.Scalar {
    /// Letra ou número, como `\w` do Python sem o sublinhado.
    var isWordCharacter: Bool {
        switch properties.generalCategory {
        case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter,
             .decimalNumber, .letterNumber, .otherNumber: true
        default: false
        }
    }
}

extension String {
    /// Forma usada em comparações sem distinção de maiúsculas.
    var casefolded: String { folding(options: .caseInsensitive, locale: nil) }
}

/// Textos derivados do conteúdo de uma nota.
public enum NoteText {
    /// Conta palavras e números do Markdown; hífens e apóstrofos internos não separam.
    public static func wordCount(_ body: String) -> Int {
        let connectors: Set<Unicode.Scalar> = ["-", "'", "’", "\u{2011}"]
        var count = 0
        var previousIsWord = false
        var joined = false
        for scalar in body.precomposedStringWithCanonicalMapping.unicodeScalars {
            if scalar.isWordCharacter {
                if !previousIsWord && !joined { count += 1 }
                previousIsWord = true
                joined = false
            } else {
                joined = previousIsWord && connectors.contains(scalar)
                previousIsWord = false
            }
        }
        return count
    }

    public static func wordCountLabel(_ count: Int) -> String { count == 1 ? "1 palavra" : "\(count) palavras" }

    /// Espaço da imagem em kB de 1.000 bytes, com ponto nos milhares.
    public static func imageSize(_ bytes: Int) -> String {
        let digits = String(max(1, Int((Double(bytes) / 1000).rounded(.toNearestOrEven))))
        return grouped(digits, separator: ".") + " kB"
    }

    static func grouped(_ digits: String, separator: String) -> String {
        var result = ""
        for (offset, digit) in digits.enumerated() {
            if offset > 0 && (digits.count - offset) % 3 == 0 { result += separator }
            result.append(digit)
        }
        return result
    }

    /// Converte hashtags separadas por vírgula em nomes únicos, sem `#`.
    public static func parseTags(_ text: String) -> [String] {
        var seen = Set<ExactText>()
        return text.split(separator: ",").compactMap { part in
            let tag = String(String(part).trimmed.drop { $0 == "#" }).trimmed
            return !tag.isEmpty && seen.insert(ExactText(tag)).inserted ? tag : nil
        }
    }

    public static func tagsText(_ tags: [String]) -> String { tags.map { "#\($0)" }.joined(separator: ", ") }

    /// Início do corpo em uma linha, sem a marcação mais comum, para a lista de notas.
    public static func excerpt(_ body: String) -> String {
        let marks = CharacterSet(charactersIn: "#>*`_~$|")
        return body.prefix(400).split(whereSeparator: \.isNewline)
            .map { $0.unicodeScalars.filter { !marks.contains($0) }.reduce(into: "") { $0.unicodeScalars.append($1) }.trimmed }
            .filter { !$0.isEmpty }.joined(separator: " ")
    }
}

/// Datas no fuso local, em português.
public enum NoteDates {
    private static let locale = Locale(identifier: "pt_BR")

    private static func text(_ date: Date, _ format: String) -> String {
        let formatter = DateFormatter()
        formatter.locale = locale
        formatter.dateFormat = format
        return formatter.string(from: date)
    }

    public static func full(_ entry: Entry) -> String {
        let format = "dd/MM/yyyy 'às' HH:mm"
        guard let created = UTCDate.parse(entry.createdAt), let updated = UTCDate.parse(entry.updatedAt) else { return "" }
        return "Criada em \(text(created, format))  ·  Modificada em \(text(updated, format))"
    }

    /// Data curta da lista: hoje com hora, ontem ou o dia.
    public static func short(_ timestamp: String, now: Date = Date()) -> String {
        guard let date = UTCDate.parse(timestamp) else { return "" }
        let calendar = Calendar.current
        if calendar.isDate(date, inSameDayAs: now) { return "Hoje, " + text(date, "HH:mm") }
        if let yesterday = calendar.date(byAdding: .day, value: -1, to: now), calendar.isDate(date, inSameDayAs: yesterday) {
            return "Ontem"
        }
        return text(date, calendar.isDate(date, equalTo: now, toGranularity: .year) ? "d 'de' MMMM" : "d 'de' MMMM 'de' yyyy")
    }

    public static func day(_ date: Date) -> String { text(date, "dd/MM/yyyy") }

    public static func month(_ date: Date) -> String {
        let name = text(date, "MMMM yyyy")
        return name.prefix(1).uppercased() + name.dropFirst()
    }

    /// Dia local de criação, usado pelo calendário.
    static func createdDay(_ entry: Entry) -> Date? {
        UTCDate.parse(entry.createdAt).map { Calendar.current.startOfDay(for: $0) }
    }
}

/// Negrito e itálico em Markdown, aplicados à seleção.
public enum Emphasis {
    public struct Edit: Equatable {
        public let range: NSRange
        public let replacement: String
        public let selection: NSRange
    }

    /// Calcula uma única substituição, para desfazer de uma vez; nil se só há espaços.
    ///
    /// Dois asteriscos são negrito e três combinam os dois estilos.
    public static func toggle(_ marker: String, in text: NSString, selection: NSRange) -> Edit? {
        var start = selection.location
        var end = NSMaxRange(selection)
        if selection.length > 0 {
            let blank = CharacterSet.whitespacesAndNewlines.inverted
            let first = text.rangeOfCharacter(from: blank, range: selection)
            guard first.location != NSNotFound else { return nil }
            start = first.location
            end = NSMaxRange(text.rangeOfCharacter(from: blank, options: .backwards, range: selection))
        }
        let content = text.substring(with: NSRange(location: start, length: end - start))
        let width = marker.utf16.count
        let depth = min(stars(text, from: start - 1, step: -1), stars(text, from: end, step: 1))
        if depth == width || depth == 3 {
            return Edit(range: NSRange(location: start - width, length: end - start + 2 * width), replacement: content,
                        selection: NSRange(location: start - width, length: end - start))
        }
        return Edit(range: NSRange(location: start, length: end - start), replacement: marker + content + marker,
                    selection: NSRange(location: start + width, length: end - start))
    }

    private static func stars(_ text: NSString, from index: Int, step: Int) -> Int {
        var count = 0
        var position = index
        while count < 3, position >= 0, position < text.length, text.character(at: position) == 0x2A {
            count += 1
            position += step
        }
        return count
    }
}
