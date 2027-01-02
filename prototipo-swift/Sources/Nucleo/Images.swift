import Cofre
import Foundation
import ImageIO
import UniformTypeIdentifiers

/// Motivo interno de recusa; a interface mostra uma mensagem única.
public enum ImageError: Error { case invalid }

/// Leitura limitada, validação e exibição das imagens anexadas.
public enum Images {
    static let maximumBytes = VaultLimits.attachment
    /// Um TIFF copiado não tem compressão; o limite do cofre vale para o PNG gerado a partir dele.
    private static let maximumClipboardBytes = 64 * 1024 * 1024
    private static let maximumSide = 8_000
    private static let maximumPixels = 12_000_000
    public static let suffixes: [String: [String]] = [
        "image/png": [".png"], "image/jpeg": [".jpg", ".jpeg"], "image/gif": [".gif"], "image/webp": [".webp"],
    ]
    private static let mediaTypes: [UTType: String] = [
        .png: "image/png", .jpeg: "image/jpeg", .gif: "image/gif", .webP: "image/webp",
    ]

    /// Lê um arquivo regular, sem seguir links, e mantém os bytes originais.
    public static func load(_ url: URL) throws -> Attachment {
        let data = try read(url)
        let (source, type) = try open(data)
        guard let mediaType = mediaTypes[type] else { throw ImageError.invalid }
        _ = try decode(source, maximumSide: 256)
        return Attachment(id: UUID().uuidString.lowercased(), name: url.lastPathComponent, mediaType: mediaType, data: data)
    }

    /// Valida PNG ou TIFF copiado e o guarda como PNG, sem metadados.
    public static func fromClipboard(_ data: Data) throws -> Attachment {
        let (source, type) = try open(data, limit: maximumClipboardBytes)
        guard type == .tiff || mediaTypes[type] != nil else { throw ImageError.invalid }
        let image = try decode(source, maximumSide: maximumSide)
        let output = NSMutableData()
        guard let writer = CGImageDestinationCreateWithData(output, UTType.png.identifier as CFString, 1, nil) else {
            throw ImageError.invalid
        }
        CGImageDestinationAddImage(writer, image, nil)
        guard CGImageDestinationFinalize(writer), output.length <= maximumBytes else { throw ImageError.invalid }
        return Attachment(id: UUID().uuidString.lowercased(), name: "imagem-colada.png", mediaType: "image/png", data: output as Data)
    }

    /// Primeiro quadro orientado, reduzido para caber em `maximumSide` pixels; nunca ampliado.
    public static func preview(_ data: Data, maximumSide: Int) throws -> CGImage {
        try decode(try open(data).0, maximumSide: maximumSide)
    }

    /// Dimensões em pixels na orientação exibida, sem decodificar a imagem.
    public static func size(_ data: Data) throws -> CGSize {
        let properties = CGImageSourceCopyPropertiesAtIndex(try open(data).0, 0, nil) as? [CFString: Any]
        guard let width = properties?[kCGImagePropertyPixelWidth] as? Int, let height = properties?[kCGImagePropertyPixelHeight] as? Int else {
            throw ImageError.invalid
        }
        // As orientações 5 a 8 giram a imagem um quarto de volta.
        let isTurned = (properties?[kCGImagePropertyOrientation] as? Int ?? 1) >= 5
        return isTurned ? CGSize(width: height, height: width) : CGSize(width: width, height: height)
    }

    /// Renomeia mantendo bytes, ID e a extensão do formato real.
    public static func rename(_ attachment: Attachment, to requested: String) throws -> Attachment {
        guard let allowed = suffixes[attachment.mediaType] else { throw ImageError.invalid }
        let name = requested.precomposedStringWithCanonicalMapping.trimmed
        guard !name.isEmpty, !name.unicodeScalars.contains(where: { "/\\".unicodeScalars.contains($0) || $0.value < 32 || $0.value == 127 }) else {
            throw ImageError.invalid
        }
        let supplied = suffixes.values.joined().first { name.lowercased().hasSuffix($0) }
        guard supplied.map(allowed.contains) ?? true else { throw ImageError.invalid }
        let stem = String(name.dropLast(supplied?.count ?? 0))
        guard !stem.isEmpty, stem != ".", stem != ".." else { throw ImageError.invalid }
        let current = allowed.first { attachment.name.lowercased().hasSuffix($0) }
        let suffix = current.map { String(attachment.name.suffix($0.count)) } ?? allowed[0]
        guard stem.unicodeScalars.count + suffix.count <= 255 else { throw ImageError.invalid }
        var renamed = attachment
        renamed.name = stem + suffix
        return renamed
    }

    private static func read(_ url: URL) throws -> Data {
        let descriptor = Darwin.open(url.path(percentEncoded: false), O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC)
        guard descriptor >= 0 else { throw ImageError.invalid }
        let handle = FileHandle(fileDescriptor: descriptor, closeOnDealloc: true)
        var info = stat()
        guard fstat(descriptor, &info) == 0, info.st_mode & S_IFMT == S_IFREG, info.st_size <= maximumBytes,
              let data = try handle.read(upToCount: maximumBytes + 1), data.count <= maximumBytes else { throw ImageError.invalid }
        return data
    }

    /// Identifica o formato e confere as dimensões antes de decodificar qualquer pixel.
    private static func open(_ data: Data, limit: Int = maximumBytes) throws -> (CGImageSource, UTType) {
        guard !data.isEmpty, data.count <= limit, let source = CGImageSourceCreateWithData(data as CFData, nil),
              let type = (CGImageSourceGetType(source) as String?).flatMap({ UTType($0) }),
              CGImageSourceGetStatusAtIndex(source, 0) == .statusComplete,
              let properties = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let width = properties[kCGImagePropertyPixelWidth] as? Int,
              let height = properties[kCGImagePropertyPixelHeight] as? Int,
              (1...maximumSide).contains(width), (1...maximumSide).contains(height), width * height <= maximumPixels else {
            throw ImageError.invalid
        }
        return (source, type)
    }

    private static func decode(_ source: CGImageSource, maximumSide: Int) throws -> CGImage {
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceShouldCacheImmediately: true, kCGImageSourceThumbnailMaxPixelSize: max(1, maximumSide),
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { throw ImageError.invalid }
        return image
    }
}
