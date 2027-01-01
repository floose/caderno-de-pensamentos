import AppKit
import SwiftUI

/// Título em uma linha. O campo nativo mostra reticências quando o texto não cabe; o do SwiftUI só o corta.
struct TitleField: NSViewRepresentable {
    @Binding var text: String
    /// Número do último pedido de foco para o título; nil quando o pedido é de outro campo.
    let focusRequest: Int?
    let onSubmit: () -> Void
    let onEscape: () -> Void

    func makeNSView(context: Context) -> NSTextField {
        let field = NSTextField(string: text)
        field.isBordered = false
        field.drawsBackground = false
        field.focusRingType = .none
        field.font = Typeface.titleFont
        field.textColor = NSColor(Palette.ink)
        field.placeholderString = "Título"
        field.cell?.usesSingleLineMode = true
        field.lineBreakMode = .byTruncatingTail
        field.delegate = context.coordinator
        field.setAccessibilityLabel("Título")
        field.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        return field
    }

    func updateNSView(_ field: NSTextField, context: Context) {
        context.coordinator.parent = self
        if field.stringValue != text { field.stringValue = text }
        guard let focusRequest, context.coordinator.handledRequest != focusRequest else { return }
        context.coordinator.handledRequest = focusRequest
        // Na primeira exibição o campo ainda não está na janela.
        DispatchQueue.main.async { field.window?.makeFirstResponder(field) }
    }

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    @MainActor final class Coordinator: NSObject, NSTextFieldDelegate {
        var parent: TitleField
        var handledRequest: Int?
        init(_ parent: TitleField) { self.parent = parent }

        func controlTextDidChange(_ notification: Notification) {
            if let field = notification.object as? NSTextField { parent.text = field.stringValue }
        }

        func control(_ control: NSControl, textView: NSTextView, doCommandBy selector: Selector) -> Bool {
            switch selector {
            case #selector(NSResponder.insertNewline): parent.onSubmit()
            case #selector(NSResponder.cancelOperation): parent.onEscape()
            default: return false
            }
            return true
        }
    }
}
