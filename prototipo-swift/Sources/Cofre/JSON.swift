import Foundation

/// Valor JSON com as distinções exigidas pelo schema: inteiro não é decimal nem booleano.
enum JSONValue {
    case object([JSONMember])
    case array([JSONValue])
    case string(String)
    case integer(Int)
    case other
    case bool(Bool)
    case null
}

struct JSONMember {
    let key: String
    let value: JSONValue
}

/// Leitor JSON estrito: recusa chaves repetidas, que `JSONSerialization` aceitaria em
/// silêncio, e limita quantidade e profundidade antes de alocar a árvore.
struct JSONReader {
    private let bytes: UnsafeBufferPointer<UInt8>
    private var position = 0
    private var remaining: Int
    private static let maximumDepth = 68

    private init(_ bytes: UnsafeBufferPointer<UInt8>, maximumValues: Int) {
        self.bytes = bytes
        remaining = maximumValues
    }

    /// Interpreta todo o buffer ou lança `invalidVault`.
    static func parse(_ bytes: UnsafeBufferPointer<UInt8>, maximumValues: Int) throws -> JSONValue {
        var reader = JSONReader(bytes, maximumValues: maximumValues)
        let value = try reader.value(depth: 0)
        reader.skipSpace()
        guard reader.position == bytes.count else { throw reader.failure() }
        return value
    }

    private func failure() -> VaultError { .invalidVault("JSON inválido") }
    private var current: UInt8? { position < bytes.count ? bytes[position] : nil }

    private mutating func skipSpace() {
        while let byte = current, byte == 0x20 || byte == 0x0A || byte == 0x0D || byte == 0x09 { position += 1 }
    }

    private mutating func expect(_ byte: UInt8) throws {
        guard current == byte else { throw failure() }
        position += 1
    }

    private mutating func value(depth: Int) throws -> JSONValue {
        remaining -= 1
        guard remaining >= 0, depth <= Self.maximumDepth else {
            throw VaultError.invalidVault("Capacidade do cofre excede o limite")
        }
        skipSpace()
        switch current {
        case UInt8(ascii: "{"): return try object(depth: depth)
        case UInt8(ascii: "["): return try array(depth: depth)
        case UInt8(ascii: "\""): return .string(try string())
        case UInt8(ascii: "t"): try literal("true"); return .bool(true)
        case UInt8(ascii: "f"): try literal("false"); return .bool(false)
        case UInt8(ascii: "n"): try literal("null"); return .null
        default: return try number()
        }
    }

    private mutating func literal(_ text: StaticString) throws {
        let count = text.utf8CodeUnitCount
        guard position + count <= bytes.count,
              memcmp(bytes.baseAddress! + position, text.utf8Start, count) == 0 else { throw failure() }
        position += count
    }

    private mutating func object(depth: Int) throws -> JSONValue {
        position += 1
        var members: [JSONMember] = []
        var keys = Set<ExactText>()
        skipSpace()
        if current == UInt8(ascii: "}") { position += 1; return .object([]) }
        while true {
            skipSpace()
            guard current == UInt8(ascii: "\"") else { throw failure() }
            let key = try string()
            guard keys.insert(ExactText(key)).inserted else {
                throw VaultError.invalidVault("Chave JSON duplicada")
            }
            skipSpace()
            try expect(UInt8(ascii: ":"))
            members.append(JSONMember(key: key, value: try value(depth: depth + 1)))
            skipSpace()
            if current == UInt8(ascii: ",") { position += 1; continue }
            try expect(UInt8(ascii: "}"))
            return .object(members)
        }
    }

    private mutating func array(depth: Int) throws -> JSONValue {
        position += 1
        var items: [JSONValue] = []
        skipSpace()
        if current == UInt8(ascii: "]") { position += 1; return .array([]) }
        while true {
            items.append(try value(depth: depth + 1))
            skipSpace()
            if current == UInt8(ascii: ",") { position += 1; continue }
            try expect(UInt8(ascii: "]"))
            return .array(items)
        }
    }

    private mutating func number() throws -> JSONValue {
        let start = position
        if current == UInt8(ascii: "-") { position += 1 }
        let digits = position
        skipDigits()
        guard position > digits, position == digits + 1 || bytes[digits] != UInt8(ascii: "0") else { throw failure() }
        var isInteger = true
        if current == UInt8(ascii: ".") {
            isInteger = false; position += 1
            try requireDigits()
        }
        if current == UInt8(ascii: "e") || current == UInt8(ascii: "E") {
            isInteger = false; position += 1
            if current == UInt8(ascii: "+") || current == UInt8(ascii: "-") { position += 1 }
            try requireDigits()
        }
        let text = String(decoding: bytes[start..<position], as: UTF8.self)
        guard isInteger, let integer = Int(text) else { return .other }
        return .integer(integer)
    }

    private mutating func skipDigits() {
        while let byte = current, (0x30...0x39).contains(byte) { position += 1 }
    }

    private mutating func requireDigits() throws {
        let start = position
        skipDigits()
        guard position > start else { throw failure() }
    }

    /// Copia trechos sem escape de uma vez: corpos de nota podem ter megabytes.
    private mutating func string() throws -> String {
        position += 1
        var buffer: [UInt8] = []
        while true {
            let start = position
            while let byte = current, byte != 0x22, byte != 0x5C, byte >= 0x20 { position += 1 }
            buffer.append(contentsOf: bytes[start..<position])
            guard let byte = current, byte >= 0x20 else { throw failure() }
            position += 1
            if byte == 0x22 { break }
            try escape(into: &buffer)
        }
        // A conversão troca bytes inválidos por U+FFFD; comparar revela a troca.
        let text = String(decoding: buffer, as: UTF8.self)
        guard text.utf8.elementsEqual(buffer) else { throw failure() }
        return text
    }

    private mutating func escape(into buffer: inout [UInt8]) throws {
        guard let byte = current else { throw failure() }
        position += 1
        switch byte {
        case 0x22, 0x5C, 0x2F: buffer.append(byte)
        case UInt8(ascii: "b"): buffer.append(0x08)
        case UInt8(ascii: "f"): buffer.append(0x0C)
        case UInt8(ascii: "n"): buffer.append(0x0A)
        case UInt8(ascii: "r"): buffer.append(0x0D)
        case UInt8(ascii: "t"): buffer.append(0x09)
        case UInt8(ascii: "u"): buffer.append(contentsOf: Array(String(try unicodeEscape()).utf8))
        default: throw failure()
        }
    }

    /// Junta pares substitutos; um substituto isolado não é texto UTF-8 válido.
    private mutating func unicodeEscape() throws -> Character {
        var code = try hexadecimal()
        if (0xD800..<0xDC00).contains(code) {
            try expect(0x5C)
            try expect(UInt8(ascii: "u"))
            let low = try hexadecimal()
            guard (0xDC00..<0xE000).contains(low) else { throw failure() }
            code = 0x10000 + (code - 0xD800) << 10 + (low - 0xDC00)
        }
        guard let scalar = Unicode.Scalar(code) else { throw failure() }
        return Character(scalar)
    }

    private mutating func hexadecimal() throws -> UInt32 {
        guard position + 4 <= bytes.count else { throw failure() }
        var code: UInt32 = 0
        for _ in 0..<4 {
            guard let digit = Character(Unicode.Scalar(bytes[position])).hexDigitValue, bytes[position] < 0x80 else {
                throw failure()
            }
            code = code << 4 | UInt32(digit)
            position += 1
        }
        return code
    }
}

/// Escreve JSON compacto com os mesmos bytes de `json.dumps(..., ensure_ascii=False)`.
struct JSONWriter {
    private(set) var bytes: [UInt8] = []

    mutating func raw(_ text: String) { bytes.append(contentsOf: text.utf8) }

    mutating func string(_ text: String) {
        bytes.append(0x22)
        for byte in text.utf8 {
            switch byte {
            case 0x22: raw("\\\"")
            case 0x5C: raw("\\\\")
            case 0x0A: raw("\\n")
            case 0x0D: raw("\\r")
            case 0x09: raw("\\t")
            case 0x08: raw("\\b")
            case 0x0C: raw("\\f")
            case 0..<0x20: raw("\\u00" + (byte < 16 ? "0" : "") + String(byte, radix: 16))
            default: bytes.append(byte)
            }
        }
        bytes.append(0x22)
    }

    mutating func member(_ key: StaticString, _ text: String, opening: Bool = false) {
        raw((opening ? "{\"" : ",\"") + "\(key)\":")
        string(text)
    }

    mutating func list<Item>(_ items: [Item], _ write: (inout JSONWriter, Item) -> Void) {
        bytes.append(UInt8(ascii: "["))
        for (index, item) in items.enumerated() {
            if index > 0 { bytes.append(UInt8(ascii: ",")) }
            write(&self, item)
        }
        bytes.append(UInt8(ascii: "]"))
    }
}
