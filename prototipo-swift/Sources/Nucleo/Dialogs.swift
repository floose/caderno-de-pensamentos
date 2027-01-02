import Foundation

public enum UnsavedChoice: Sendable { case save, discard, cancel }

/// Pedido de arquivo feito pelos fluxos da base.
public struct FileRequest: Sendable {
    public enum Mode: Sendable { case open, save }
    public enum Kind: Sendable { case vault, markdown, pdf, image }
    public let mode: Mode
    public let kind: Kind
    public let title: String
    public let folder: URL
    /// Nome sugerido ao criar um arquivo.
    public let name: String
}

/// Perguntas que os fluxos fazem ao usuário. Os testes respondem com um roteiro.
@MainActor public protocol Dialogs: AnyObject {
    func alert(_ title: String, _ message: String) async
    func confirm(_ title: String, _ message: String, action: String, cancelByDefault: Bool) async -> Bool
    func password(_ title: String, _ message: String, action: String) async -> String?
    func text(_ title: String, _ message: String, action: String, initial: String) async -> String?
    func unsavedChanges() async -> UnsavedChoice
    /// Abre o seletor do sistema, que também concede acesso ao arquivo escolhido.
    func file(_ request: FileRequest) async -> URL?
    /// Mantém o pedido aberto, com o motivo, enquanto `attempt` devolver um erro.
    func changePassword(_ attempt: @escaping @MainActor (_ current: String, _ new: String) async -> String?) async -> Bool
}

/// Regras dos campos da troca de senha.
public enum PasswordRules {
    /// Aponta o que impede a troca antes de acionar o cofre; nil se os campos estiverem certos.
    public static func problem(current: String, new: String, confirmation: String) -> String? {
        if current.isEmpty { return "Digite a senha atual." }
        if new.isEmpty { return "Digite a nova senha." }
        if !new.unicodeScalars.elementsEqual(confirmation.unicodeScalars) { return "A confirmação não é igual à nova senha." }
        // `==` iguala grafias Unicode equivalentes, que o cofre também trata como a mesma senha.
        if new == current { return "A nova senha precisa ser diferente da atual." }
        return nil
    }
}
