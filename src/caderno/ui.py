import os
import re
import unicodedata
import tkinter as tk
import calendar as month_calendar
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from tkinter import filedialog, font
from typing import Literal
from uuid import uuid4

if __package__:
    from .preferences import load_last_vault, save_last_vault
    from .sandbox import allowed_path as sandbox_allowed_path, container_home, default_vault_directory
    from .markdown_preview import render_markdown
    from .release_notes import load_release_notes
    from .markdown_export import export_markdown_note as write_markdown_note
    from .clipboard_images import read_clipboard_image_data
    from .image_attachments import (
        load_clipboard_image, load_image_attachment, preview_for_bytes, rename_image_attachment,
        thumbnail_for_bytes,
    )
    from .vault import (
        AuthenticationError, CapacityExceededError, DurabilityUncertainError, VaultSession, VaultSnapshot,
        create_vault, open_vault, restore_backup as restore_vault_backup,
    )
else:
    from preferences import load_last_vault, save_last_vault
    from sandbox import allowed_path as sandbox_allowed_path, container_home, default_vault_directory
    from markdown_preview import render_markdown
    from release_notes import load_release_notes
    from markdown_export import export_markdown_note as write_markdown_note
    from clipboard_images import read_clipboard_image_data
    from image_attachments import (
        load_clipboard_image, load_image_attachment, preview_for_bytes, rename_image_attachment,
        thumbnail_for_bytes,
    )
    from vault import (
        AuthenticationError, CapacityExceededError, DurabilityUncertainError, VaultSession, VaultSnapshot,
        create_vault, open_vault, restore_backup as restore_vault_backup,
    )

ButtonVariant = Literal["primary", "secondary"]
DEFAULT_SORT_MODE = "updated_desc"
APP_VERSION = "1.4.7"
CLICKABLE_CURSOR = "pointinghand"
NEW_ENTRY_LABEL = "+  Novo texto    ⌘N"
NOTE_FOCUS_SHORTCUT_LABEL = "⌃⌘E"
LETTER_MODE_SHORTCUT_LABEL = "⌃⌘L"
RELEASE_NOTES_UNAVAILABLE = "As novidades desta versão não estão disponíveis nesta cópia do aplicativo."
UNSAVED_NOTE_DATES_LABEL = "Nota ainda não salva"
BASE_FOLDER_NOTE = (
    "Por que o Caderno pede uma pasta?",
    "O macOS só permite que o Caderno acesse as pastas que você autorizar. "
    "Ao criar ou escolher uma base, selecione a pasta onde ela fica ou ficará guardada. "
    "A permissão vale para essa pasta e suas subpastas, e pode ser pedida de novo "
    "ao reabrir o aplicativo.",
)
PASSWORD_CHANGE_NOTE = (
    "A base será protegida pela nova senha. Backups e cópias antigas continuam abrindo com a "
    "senha anterior. Não há como recuperar uma senha esquecida."
)
WORD_PATTERN = re.compile(r"[^\W_]+(?:[-'’‑][^\W_]+)*")
APP_ICON_PATH = Path(__file__).with_name("assets") / "icon.png"
SORT_OPTIONS = (
    ("updated_desc", "Última edição — mais recentes primeiro"),
    ("updated_asc", "Última edição — mais antigas primeiro"),
    ("created_desc", "Criação — mais recentes primeiro"),
    ("created_asc", "Criação — mais antigas primeiro"),
    ("title_asc", "Título — A–Z"),
    ("title_desc", "Título — Z–A"),
)
SORT_BUTTON_LABELS = {
    "updated_desc": "edição ↓",
    "updated_asc": "edição ↑",
    "created_desc": "criação ↓",
    "created_asc": "criação ↑",
    "title_asc": "título A–Z",
    "title_desc": "título Z–A",
}
MONTH_NAMES_PT = (
    "", "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


def word_count_label(body: str) -> str:
    """Conta palavras e números do corpo Markdown, preservando hífens e apóstrofos internos."""
    count = sum(1 for _ in WORD_PATTERN.finditer(unicodedata.normalize("NFC", body)))
    return "1 palavra" if count == 1 else f"{count} palavras"


def attachment_list_height(window_height: int) -> int:
    """Altura máxima da lista de imagens: divide com o texto o que excede a janela mínima."""
    layout = THEME.layout
    spare = max(0, window_height - layout.minimum_window_size[1])
    # Cada linha extra exige uma linha e meia de folga; a sobra amplia o texto.
    rows = 1 + 2 * spare // (3 * layout.attachment_row_height)
    return min(rows, layout.attachment_max_rows) * layout.attachment_row_height


def format_image_size(size: int) -> str:
    """Mostra em kB (1.000 bytes) o espaço que a imagem ocupa, com ponto nos milhares."""
    return f"{max(1, round(size / 1000)):,} kB".replace(",", ".")


def ellipsize(text: str, max_width: int, measure) -> str:
    """Encurta `text` com reticências para caber em `max_width`, segundo `measure`."""
    if measure(text) <= max_width:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if measure(text[:middle].rstrip() + "…") <= max_width:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + "…"


def local_created_date(entry: dict) -> date:
    """Converte `created_at` UTC para o dia local usado pelo calendário."""
    timestamp = datetime.fromisoformat(entry["created_at"].replace("Z", "+00:00"))
    return timestamp.astimezone().date()


@dataclass(frozen=True)
class ButtonStyle:
    """Cores semânticas de um botão em repouso, ativo e com foco."""

    background: str
    foreground: str
    active_background: str
    active_foreground: str
    focus: str


@dataclass(frozen=True)
class UILayout:
    """Dimensões e espaçamentos usados para compor a janela."""

    window_size: tuple
    minimum_window_size: tuple
    sidebar_width: int
    sidebar_padding_x: int
    sidebar_padding_y: int
    brand_icon_size: int
    main_horizontal_padding: int
    main_vertical_padding: int
    topbar_vertical_padding: int
    state_horizontal_padding: int
    state_vertical_padding: int
    button_horizontal_padding: int
    highlight_thickness: int
    button_vertical_padding: int
    search_gap: int
    search_vertical_padding: int
    search_bottom_padding: int
    state_description_wrap: int
    state_description_padding: tuple
    state_action_padding: int
    state_note_padding: tuple
    welcome_title_padding: tuple
    welcome_bottom_padding: int
    password_dialog_size: tuple
    password_dialog_padding: int
    password_prompt_wrap: int
    password_change_dialog_width: int
    alert_dialog_size: tuple
    alert_dialog_padding: int
    text_dialog_size: tuple
    text_dialog_padding: int
    path_dialog_size: tuple
    path_dialog_padding: int
    choice_dialog_size: tuple
    choice_dialog_padding: int
    filter_dialog_size: tuple
    filter_dialog_padding: int
    calendar_dialog_size: tuple
    release_notes_dialog_size: tuple
    unsaved_dialog_size: tuple
    unsaved_dialog_padding: int
    notes_list_width: int
    notes_list_gap: int
    list_inner_padding: int
    field_inner_padding: int
    editor_text_padding: tuple
    attachment_row_height: int
    attachment_max_rows: int
    focus_padding: tuple
    focus_editor_horizontal_margin: int
    focus_letter_page_width: int
    focus_letter_page_padding: int
    focus_letter_page_vertical_padding: int


@dataclass(frozen=True)
class UITheme:
    """Tokens visuais compartilhados pela interface Tkinter."""

    paper: str
    sidebar: str
    panel: str
    ink: str
    muted: str
    line: str
    green: str
    sage: str
    state_panel: str
    field_border: str
    state_icon_background: str
    state_icon_foreground: str
    state_title: str
    selected_navigation_background: str
    selected_navigation_foreground: str
    locked_status: str
    welcome_title: str
    calendar_count: str
    empty_state_border: str
    on_primary_button: str
    primary_button_background: str
    primary_button_active_background: str
    secondary_button_background: str
    secondary_button_active_background: str
    disabled_button_background: str
    font_body: tuple
    font_text: tuple
    font_fixed: tuple
    font_button: tuple
    font_label: tuple
    font_tiny: tuple
    font_brand_name: tuple
    font_section: tuple
    font_collection_add: tuple
    font_brand_subtitle: tuple
    font_icon: tuple
    font_title: tuple
    font_heading: tuple
    font_mono_small: tuple
    layout: UILayout

    @property
    def primary_button(self) -> ButtonStyle:
        return ButtonStyle(
            self.primary_button_background, self.on_primary_button,
            self.primary_button_active_background, self.on_primary_button,
            self.green,
        )

    @property
    def secondary_button(self) -> ButtonStyle:
        return ButtonStyle(
            self.secondary_button_background, self.ink,
            self.secondary_button_active_background, self.ink, self.green,
        )

    @property
    def disabled_button(self) -> ButtonStyle:
        return ButtonStyle(
            self.disabled_button_background, self.muted,
            self.disabled_button_background, self.muted, self.green,
        )


THEME = UITheme(
    paper="#f5f3ee", sidebar="#f0eee8", panel="#fffefa", ink="#202622",
    muted="#5f665e", line="#e8e6df", green="#355c47", sage="#536b56",
    state_panel="#f7f6f1", field_border="#7c8278",
    state_icon_background="#f1f2ec", state_icon_foreground="#6d826f",
    state_title="#38453b", selected_navigation_background="#e4e5dd",
    selected_navigation_foreground="#273b30", locked_status="#5b655c",
    welcome_title="#252c27", calendar_count="#a0202c", empty_state_border="#dcdcd3",
    on_primary_button="#202622", primary_button_background="#c8d5c7",
    primary_button_active_background="#c0cfbe",
    secondary_button_background="#dfe4dc", secondary_button_active_background="#cfd8cc",
    disabled_button_background="#e3e5de",
    font_body=("Arial", 12), font_text=("Georgia", 14),
    font_fixed=("Courier New", 12), font_button=("Arial", 12, "bold"),
    font_label=("Arial", 11), font_tiny=("Arial", 10),
    font_brand_name=("Arial", 12, "bold"),
    font_section=("Georgia", 16, "bold"), font_collection_add=("Arial", 18, "bold"),
    font_brand_subtitle=("Georgia", 11, "italic"), font_icon=("Georgia", 22),
    font_title=("Georgia", 34), font_heading=("Georgia", 22),
    font_mono_small=("Courier New", 10),
    layout=UILayout(
        window_size=(1180, 760), minimum_window_size=(1000, 620),
        sidebar_width=250, sidebar_padding_x=18, sidebar_padding_y=24, brand_icon_size=48,
        main_horizontal_padding=24, main_vertical_padding=20,
        topbar_vertical_padding=12, state_horizontal_padding=16,
        state_vertical_padding=20, button_horizontal_padding=12,
        highlight_thickness=1, button_vertical_padding=9,
        search_gap=12, search_vertical_padding=10, search_bottom_padding=18,
        state_description_wrap=480,
        state_description_padding=(7, 15), state_action_padding=5,
        state_note_padding=(22, 4), welcome_title_padding=(9, 4), welcome_bottom_padding=24,
        password_dialog_size=(480, 300), password_dialog_padding=24,
        password_prompt_wrap=380, password_change_dialog_width=480,
        alert_dialog_size=(460, 220), alert_dialog_padding=24,
        text_dialog_size=(480, 260), text_dialog_padding=24,
        path_dialog_size=(720, 520), path_dialog_padding=20,
        choice_dialog_size=(440, 380), choice_dialog_padding=22,
        filter_dialog_size=(560, 560), filter_dialog_padding=22,
        calendar_dialog_size=(516, 476),
        release_notes_dialog_size=(640, 560),
        unsaved_dialog_size=(520, 220), unsaved_dialog_padding=24,
        notes_list_width=190, notes_list_gap=18, list_inner_padding=5,
        field_inner_padding=6, editor_text_padding=(12, 10),
        attachment_row_height=60, attachment_max_rows=3, focus_padding=(24, 16),
        focus_editor_horizontal_margin=48,
        focus_letter_page_width=816, focus_letter_page_padding=96,
        focus_letter_page_vertical_padding=48,
    ),
)


def make_password_field(parent, label: str) -> tk.Entry:
    """Cria um rótulo e um campo que oculta a senha digitada."""
    tk.Label(
        parent, text=label, bg=THEME.state_panel, fg=THEME.ink, font=THEME.font_label,
    ).pack(anchor="w", pady=(0, 5))
    entry = tk.Entry(
        parent, show="•", bg=THEME.panel, fg=THEME.ink,
        insertbackground=THEME.green, highlightbackground=THEME.field_border,
        highlightcolor=THEME.green, highlightthickness=THEME.layout.highlight_thickness,
        relief="flat", font=THEME.font_body,
    )
    entry.pack(fill="x", ipady=7)
    return entry


class PasswordDialog:
    """Diálogo modal de senha com os mesmos tokens visuais da janela principal."""

    def __init__(self, parent, title: str, prompt: str, submit_label: str):
        self.result = None
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(title)
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content(prompt, submit_label)
        self.window.bind("<Return>", self._submit_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.password_entry.focus_set)

    def _build_content(self, prompt: str, submit_label: str):
        layout = THEME.layout
        self.window.geometry(f"{layout.password_dialog_size[0]}x{layout.password_dialog_size[1]}")
        panel = tk.Frame(self.window, bg=THEME.state_panel, padx=layout.password_dialog_padding)
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text=self.window.title(), bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel, text=prompt, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_body, wraplength=layout.password_prompt_wrap, justify="left",
        ).pack(anchor="w", pady=(0, 18))
        self.password_entry = make_password_field(panel, "Senha")
        self.password_entry.bind("<Return>", self._submit_event)
        self._build_actions(panel, submit_label)

    def _build_actions(self, parent, submit_label: str):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(22, 0))
        actions.columnconfigure(0, weight=1)
        cancel_button = make_button(
            actions, "Cancelar", "secondary", pady=8, command=self.cancel,
        )
        submit_button = make_button(
            actions, submit_label, "primary", pady=8, command=self.submit,
        )
        cancel_button.grid(row=0, column=0, sticky="e", padx=(0, 8))
        submit_button.grid(row=0, column=1, sticky="e")
        cancel_button.bind("<Return>", self._submit_event)
        submit_button.bind("<Return>", self._submit_event)

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.password_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def _submit_event(self, _event=None):
        self.submit()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def submit(self):
        self.result = self.password_entry.get()
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


def ask_password(parent, title: str, prompt: str, submit_label: str) -> str | None:
    """Mostra o diálogo modal de senha e devolve o valor ou None ao cancelar."""
    dialog = PasswordDialog(parent, title, prompt, submit_label)
    parent.wait_window(dialog.window)
    return dialog.result


class PasswordChangeDialog:
    """Pede a senha atual e a nova; continua aberta, com o motivo, enquanto a troca for recusada."""

    def __init__(self, parent, change):
        """`change(atual, nova)` tenta a troca e devolve None ou o texto do erro."""
        self.changed = False
        self._change = change
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("Alterar senha")
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content()
        self.window.bind("<Return>", self._submit_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self.window.update_idletasks()
        width = THEME.layout.password_change_dialog_width
        height = self.window.winfo_reqheight()
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.current_entry.focus_set)

    def _build_content(self):
        layout = THEME.layout
        wrap = layout.password_change_dialog_width - 2 * (18 + layout.password_dialog_padding)
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=layout.password_dialog_padding, pady=16,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text="Alterar senha", bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel, text=PASSWORD_CHANGE_NOTE, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_body, wraplength=wrap, justify="left",
        ).pack(anchor="w", pady=(0, 14))
        self.current_entry = make_password_field(panel, "Senha atual")
        tk.Frame(panel, bg=THEME.state_panel, height=12).pack()
        self.new_entry = make_password_field(panel, "Nova senha")
        tk.Frame(panel, bg=THEME.state_panel, height=12).pack()
        self.confirmation_entry = make_password_field(panel, "Confirmar nova senha")
        # Duas linhas reservadas: a janela não muda de tamanho quando um erro aparece.
        self.message = tk.Label(
            panel, text="", bg=THEME.state_panel, fg=THEME.calendar_count, height=2,
            font=THEME.font_label, wraplength=wrap, justify="left", anchor="nw",
        )
        self.message.pack(fill="x", pady=(8, 0))
        self._build_actions(panel)

    def _build_actions(self, parent):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(8, 0))
        self.submit_button = make_button(
            actions, "Alterar senha", "primary", pady=8, command=self.submit,
        )
        self.submit_button.pack(side="right")
        make_button(
            actions, "Cancelar  Esc", "secondary", pady=8, command=self.cancel,
        ).pack(side="right", padx=(0, 8))

    def _submit_event(self, _event=None):
        self.submit()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def submit(self):
        """Confere os campos, tenta a troca e só fecha se ela for concluída."""
        current, new = self.current_entry.get(), self.new_entry.get()
        error = password_change_problem(current, new, self.confirmation_entry.get())
        if error is None:
            self.message.configure(text="Alterando a senha…", fg=THEME.muted)
            self.window.update_idletasks()
            error = self._change(current, new)
        if error is not None:
            self.message.configure(text=error, fg=THEME.calendar_count)
            return
        self.changed = True
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


def password_change_problem(current: str, new: str, confirmation: str) -> str | None:
    """Aponta o que impede a troca antes de acionar o cofre; None se os campos estiverem certos."""
    if not current:
        return "Digite a senha atual."
    if not new:
        return "Digite a nova senha."
    if new != confirmation:
        return "A confirmação não é igual à nova senha."
    # O cofre normaliza em NFC: grafias Unicode diferentes podem ser a mesma senha.
    if unicodedata.normalize("NFC", new) == unicodedata.normalize("NFC", current):
        return "A nova senha precisa ser diferente da atual."
    return None


def ask_password_change(parent, change) -> bool:
    """Mostra a troca de senha e informa se ela foi concluída."""
    dialog = PasswordChangeDialog(parent, change)
    parent.wait_window(dialog.window)
    return dialog.changed


class AlertDialog:
    """Exibe um alerta modal com as cores, fontes e botões do tema do app."""

    def __init__(self, parent, title: str, message: str):
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(title)
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content(title, message)
        self.window.bind("<Return>", self._dismiss_event)
        self.window.bind("<Escape>", self._dismiss_event)
        self.window.protocol("WM_DELETE_WINDOW", self.dismiss)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.dismiss_button.focus_set)

    def _build_content(self, title: str, message: str):
        width, height = THEME.layout.alert_dialog_size
        self.window.geometry(f"{width}x{height}")
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.alert_dialog_padding, pady=20,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        content = tk.Frame(panel, bg=THEME.state_panel)
        content.pack(fill="both", expand=True)
        tk.Label(
            content, text="!", bg=THEME.state_icon_background,
            fg=THEME.state_icon_foreground, font=THEME.font_icon, width=2,
        ).pack(side="left", anchor="n", padx=(0, 12))
        details = tk.Frame(content, bg=THEME.state_panel)
        details.pack(side="left", fill="both", expand=True)
        tk.Label(
            details, text=title, bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            details, text=message, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_body, wraplength=width - 2 * (18 + THEME.layout.alert_dialog_padding) - 60,
            justify="left",
        ).pack(anchor="w")
        actions = tk.Frame(panel, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(16, 0))
        self.dismiss_button = make_button(
            actions, "Entendi", "primary", pady=8, command=self.dismiss,
        )
        self.dismiss_button.pack(side="right")

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.alert_dialog_size
        height = max(height, self.window.winfo_reqheight())
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def _dismiss_event(self, _event=None):
        self.dismiss()
        return "break"

    def dismiss(self):
        """Fecha o alerta pelo botão, Escape, Enter ou controle da janela."""
        self.window.destroy()


def show_alert(parent, title: str, message: str) -> None:
    """Mostra um alerta modal seguindo o tema da interface."""
    dialog = AlertDialog(parent, title, message)
    parent.wait_window(dialog.window)


class ImagePreviewDialog:
    """Mostra uma única imagem do rascunho em memória, sem recorrer ao arquivo externo."""

    def __init__(self, parent, data: bytes):
        from PIL import ImageTk

        screen_width, screen_height = parent.winfo_screenwidth(), parent.winfo_screenheight()
        bounds = (int(screen_width * 0.8), int(screen_height * 0.8) - 80)
        with preview_for_bytes(data, bounds) as image:
            self.photo = ImageTk.PhotoImage(image, master=parent)
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("Imagem anexada")
        self.window.configure(bg=THEME.state_panel, padx=16, pady=14)
        self.window.resizable(False, False)
        self.window.transient(parent)
        tk.Label(self.window, image=self.photo, bg=THEME.state_panel).pack(expand=True)
        self.close_button = make_button(self.window, "Fechar", "secondary", pady=6, command=self.cancel)
        self.close_button.pack(pady=(10, 0))
        self.window.bind("<Escape>", self.cancel)
        self.window.bind("<Return>", self.cancel)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self.window.update_idletasks()
        width = max(240, self.window.winfo_reqwidth())
        height = self.window.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        x = max(0, min(x, screen_width - width))
        y = max(0, min(y, screen_height - height))
        self.window.geometry(f"{width}x{height}+{x}+{y}")
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.close_button.focus_set)

    def cancel(self, _event=None):
        """Fecha a prévia, encerra a captura local e libera a referência à imagem Tk."""
        self.window.destroy()
        self.photo = None
        return "break"


class ReleaseNotesDialog:
    """Mostra as novidades das versões em texto formatado, rolável e somente leitura."""

    def __init__(self, parent, notes: str):
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(f"Novidades da versão {APP_VERSION}")
        self.window.configure(bg=THEME.state_panel, padx=18, pady=16)
        self.window.transient(parent)
        self._build_content(notes)
        for sequence in ("<Escape>", "<Return>"):
            self.window.bind(sequence, self.dismiss)
        self.window.protocol("WM_DELETE_WINDOW", self.dismiss)
        width, height = THEME.layout.release_notes_dialog_size
        self.window.minsize(width // 2, height // 2)
        parent.update_idletasks()
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.text.focus_set)

    def _build_content(self, notes: str):
        self.close_button = make_button(
            self.window, "Fechar  Esc", "secondary", pady=6, command=self.dismiss,
        )
        self.close_button.pack(side="bottom", anchor="e", pady=(12, 0))
        self.text = tk.Text(
            self.window, bg=THEME.panel, fg=THEME.ink, font=THEME.font_text, wrap="word",
            relief="flat", padx=20, pady=12, spacing2=2, spacing3=7, cursor="arrow",
            highlightthickness=THEME.layout.highlight_thickness,
            highlightbackground=THEME.field_border, highlightcolor=THEME.field_border,
        )
        scrollbar = tk.Scrollbar(self.window, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        configure_markdown_tags(self.text)
        self.text.tag_configure("heading2", spacing1=20, spacing3=8)
        self.text.tag_configure("heading3", font=(*THEME.font_text[:2], "bold"), spacing1=10)
        self.text.tag_configure("item", lmargin1=6, lmargin2=15)
        show_markdown(self.text, notes)
        self._tidy_lines()

    def _tidy_lines(self):
        """Troca as linhas vazias da prévia por espaçamento e alinha o texto dos itens."""
        self.text.configure(state="normal")
        for number in range(int(self.text.index("end-1c").split(".")[0]), 0, -1):
            start, end = f"{number}.0", f"{number + 1}.0"
            line = self.text.get(start, end)
            if not line.strip():
                self.text.delete(start, end)
            elif line.startswith("•"):
                self.text.tag_add("item", start, end)
        self.text.configure(state="disabled")

    def dismiss(self, _event=None):
        """Fecha pelo botão, Escape, Enter ou controle da janela."""
        self.window.destroy()
        return "break"


class ConfirmationDialog:
    """Pede confirmação explícita antes de uma ação destrutiva."""

    def __init__(self, parent, title: str, message: str, confirm_label: str, *, cancel_by_default=False):
        self.result = False
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(title)
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        width, height = THEME.layout.alert_dialog_size
        panel = tk.Frame(self.window, bg=THEME.state_panel, padx=24, pady=20)
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(panel, text=title, bg=THEME.state_panel, fg=THEME.state_title,
                 font=THEME.font_heading).pack(anchor="w", pady=(0, 8))
        tk.Label(panel, text=message, bg=THEME.state_panel, fg=THEME.muted,
                 font=THEME.font_body, wraplength=width - 100, justify="left").pack(anchor="w")
        actions = tk.Frame(panel, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(18, 0))
        self.cancel_button = make_button(actions, "Cancelar", "secondary", pady=8, command=self.cancel)
        self.cancel_button.pack(side="right", padx=(8, 0))
        self.confirm_button = make_button(
            actions, confirm_label, "primary", pady=8, command=self.confirm,
        )
        self.confirm_button.pack(side="right")
        self.window.bind("<Return>", self._cancel_event if cancel_by_default else self._confirm_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self.window.geometry(f"{width}x{height}")
        self.window.update_idletasks()
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")
        self.window.deiconify()
        self.window.grab_set()
        default = self.cancel_button if cancel_by_default else self.confirm_button
        self.window.after_idle(default.focus_set)

    def _confirm_event(self, _event=None):
        self.confirm()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def confirm(self):
        self.result = True
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


def ask_confirmation(
    parent, title: str, message: str, confirm_label: str, *, cancel_by_default=False,
) -> bool:
    """Exibe confirmação modal e retorna True somente após confirmação explícita."""
    dialog = ConfirmationDialog(
        parent, title, message, confirm_label, cancel_by_default=cancel_by_default,
    )
    parent.wait_window(dialog.window)
    return dialog.result


class TextInputDialog:
    """Pede um texto em modal próprio e devolve None quando cancelado."""

    def __init__(self, parent, title: str, prompt: str, action_label: str = "Criar",
                 initial_value: str = ""):
        self.result = None
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(title)
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content(prompt, action_label, initial_value)
        self.window.bind("<Return>", self._submit_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.text_entry.focus_set)

    def _build_content(self, prompt: str, action_label: str, initial_value: str):
        width, height = THEME.layout.text_dialog_size
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.text_dialog_padding,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text=self.window.title(), bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel, text=prompt, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_body, wraplength=width - 2 * THEME.layout.text_dialog_padding,
            justify="left",
        ).pack(anchor="w", pady=(0, 16))
        self.text_entry = tk.Entry(
            panel, bg=THEME.panel, fg=THEME.ink, insertbackground=THEME.green,
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
            highlightthickness=THEME.layout.highlight_thickness, relief="flat",
            font=THEME.font_body,
        )
        self.text_entry.pack(fill="x", ipady=7)
        self.text_entry.insert(0, initial_value)
        self._build_actions(panel, action_label)

    def _build_actions(self, parent, action_label: str):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(22, 0))
        actions.columnconfigure(0, weight=1)
        make_button(actions, "Cancelar", "secondary", pady=8, command=self.cancel).grid(
            row=0, column=0, sticky="e", padx=(0, 8),
        )
        make_button(actions, action_label, "primary", pady=8, command=self.submit).grid(
            row=0, column=1, sticky="e",
        )

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.text_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def _submit_event(self, _event=None):
        self.submit()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def submit(self):
        self.result = self.text_entry.get()
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


def ask_text(parent, title: str, prompt: str, action_label: str = "Criar",
             initial_value: str = "") -> str | None:
    """Mostra entrada de texto modal; retorna None se for cancelada."""
    dialog = TextInputDialog(parent, title, prompt, action_label, initial_value)
    parent.wait_window(dialog.window)
    return dialog.result


class PathDialog:
    """Navega diretórios e seleciona um caminho sem abrir painéis do sistema."""

    def __init__(self, parent, mode: Literal["open", "save"], initialdir: Path,
                 allowed_root: Path | None = None, purpose: str | None = None,
                 allowed_suffixes: tuple[str, ...] | None = None):
        self.mode = mode
        self.purpose = purpose or ("Abrir base" if mode == "open" else "Criar base")
        self.allowed_suffixes = tuple(suffix.casefold() for suffix in allowed_suffixes or ())
        self.result = None
        self.allowed_root = self._resolved_directory(allowed_root) if allowed_root else None
        self.directory = self._initial_directory(initialdir)
        self.path_items = []
        self.show_all_files = False
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(self.purpose)
        self.window.configure(bg=THEME.paper)
        self.window.resizable(True, True)
        self.window.transient(parent)
        self._build_content()
        self.window.bind("<Return>", self._submit_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self._refresh_items()
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.name_entry.focus_set)

    def _build_content(self):
        width, height = THEME.layout.path_dialog_size
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.path_dialog_padding,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text=self.window.title(), bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 10))
        self._build_location_row(panel)
        self._build_file_list(panel)
        self._build_filename_row(panel)
        self._build_actions(panel)
        self.window.minsize(width, height)

    def _build_location_row(self, parent):
        row = tk.Frame(parent, bg=THEME.state_panel)
        row.pack(fill="x", pady=(0, 10))
        tk.Label(
            row, text="Pasta", bg=THEME.state_panel,
            fg=THEME.ink, font=THEME.font_label,
        ).pack(side="left", padx=(0, 8))
        self.location_entry = tk.Entry(
            row, bg=THEME.panel, fg=THEME.ink, insertbackground=THEME.green,
            font=THEME.font_body, relief="flat",
        )
        self.location_entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.location_entry.bind("<Return>", self._go_to_location_event)
        make_button(row, "Ir", "secondary", pady=5, command=self._go_to_location).pack(
            side="left", padx=(8, 0),
        )
        if self.mode == "open":
            filter_label = "Bases .cpv" if not self.allowed_suffixes else "Tipos permitidos"
            self.filter_button = make_button(
                row, filter_label, "secondary", pady=5, command=self._toggle_file_filter,
            )
            self.filter_button.pack(side="left", padx=(8, 0))

    def _build_file_list(self, parent):
        area = tk.Frame(parent, bg=THEME.state_panel)
        area.pack(fill="both", expand=True)
        self.file_list = tk.Listbox(
            area, bg=THEME.panel, fg=THEME.ink,
            selectbackground=THEME.selected_navigation_background,
            selectforeground=THEME.selected_navigation_foreground,
            font=THEME.font_body, relief="flat",
            highlightbackground=THEME.field_border,
            highlightcolor=THEME.green, highlightthickness=THEME.layout.highlight_thickness,
        )
        scrollbar = tk.Scrollbar(area, orient="vertical", command=self.file_list.yview)
        self.file_list.configure(yscrollcommand=scrollbar.set)
        self.file_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.file_list.bind("<<ListboxSelect>>", self._select_item)
        self.file_list.bind("<Double-Button-1>", self._activate_item)

    def _build_filename_row(self, parent):
        row = tk.Frame(parent, bg=THEME.state_panel)
        row.pack(fill="x", pady=(10, 0))
        tk.Label(
            row, text="Nome", bg=THEME.state_panel,
            fg=THEME.ink, font=THEME.font_label,
        ).pack(side="left", padx=(0, 8))
        self.name_entry = tk.Entry(
            row, bg=THEME.panel, fg=THEME.ink, insertbackground=THEME.green,
            font=THEME.font_body, relief="flat",
        )
        self.name_entry.pack(side="left", fill="x", expand=True, ipady=5)

    def _build_actions(self, parent):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(12, 0))
        make_button(actions, "Cancelar", "secondary", pady=7, command=self.cancel).pack(side="right", padx=(8, 0))
        label = "Abrir" if self.mode == "open" else "Criar"
        make_button(actions, label, "primary", pady=7, command=self.submit).pack(side="right")

    def _refresh_items(self):
        self.location_entry.delete(0, "end")
        self.location_entry.insert(0, str(self.directory))
        self.file_list.delete(0, "end")
        try:
            entries = list(self.directory.iterdir())
        except OSError:
            show_alert(self.window, "Pasta indisponível", "Não foi possível listar esta pasta.")
            self.path_items = []
            return
        directories = sorted((item for item in entries if item.is_dir()), key=lambda item: item.name.casefold())
        files = sorted((item for item in entries if item.is_file()), key=lambda item: item.name.casefold())
        if self.mode == "open" and not self.show_all_files:
            suffixes = self.allowed_suffixes or (".cpv",)
            files = [item for item in files if item.suffix.casefold() in suffixes]
        self.path_items = directories + files
        for item in self.path_items:
            label = f"[Pasta] {item.name}" if item.is_dir() else item.name
            self.file_list.insert("end", label)

    def _selected_path(self):
        selection = self.file_list.curselection()
        if not selection:
            return None
        index = selection[0]
        return self.path_items[index] if index < len(self.path_items) else None

    def _select_item(self, _event=None):
        selected = self._selected_path()
        if selected is not None and selected.is_file():
            self._set_name(selected.name)

    def _activate_item(self, _event=None):
        selected = self._selected_path()
        if selected is None:
            return "break"
        if selected.is_dir():
            self._navigate(selected)
        elif self.mode == "open":
            self._set_name(selected.name)
            self.submit()
        return "break"

    def _set_name(self, name: str):
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, name)

    def _navigate(self, path: Path):
        try:
            candidate = Path(os.path.abspath(Path(path).expanduser()))
            if self._contains_symlink(candidate):
                raise ValueError
            target = candidate.resolve(strict=True)
            if not target.is_dir() or not self._is_allowed(target):
                raise ValueError
        except (OSError, RuntimeError, ValueError):
            show_alert(self.window, "Pasta indisponível", "Escolha uma pasta acessível dentro do perfil atual.")
            return False
        self.directory = target
        self._refresh_items()
        return True

    def _go_to_location(self):
        return self._navigate(Path(self.location_entry.get().strip()))

    def _go_to_location_event(self, _event=None):
        self._go_to_location()
        return "break"

    def _toggle_file_filter(self):
        self.show_all_files = not self.show_all_files
        default_label = "Bases .cpv" if not self.allowed_suffixes else "Tipos permitidos"
        label = "Todos os arquivos" if self.show_all_files else default_label
        self.filter_button.configure(text=label)
        self._refresh_items()

    def _candidate_path(self):
        name = self.name_entry.get().strip()
        if not name:
            show_alert(self.window, "Nome necessário", "Selecione um arquivo ou informe um nome.")
            return None
        candidate = Path(name).expanduser()
        if self.mode == "save" and candidate.name != name:
            show_alert(self.window, "Nome inválido", "Informe apenas o nome do arquivo nesta pasta.")
            return None
        if not candidate.is_absolute():
            candidate = self.directory / candidate
        try:
            candidate = Path(os.path.abspath(candidate))
            if self._contains_symlink(candidate):
                show_alert(
                    self.window,
                    "Caminho inválido",
                    "Caminhos com links simbólicos não são aceitos.",
                )
                return None
            resolved = candidate.resolve(strict=self.mode == "open")
            if not self._is_allowed(resolved):
                raise ValueError
            if self.mode == "open":
                if not resolved.is_file():
                    raise ValueError
                suffixes = self.allowed_suffixes or (".cpv",)
                if not self.show_all_files and resolved.suffix.casefold() not in suffixes:
                    raise ValueError
            else:
                if resolved.parent != self.directory or not resolved.parent.is_dir():
                    raise ValueError
                if resolved.suffix and resolved.suffix.casefold() != ".cpv":
                    show_alert(
                        self.window,
                        "Extensão inválida",
                        "As bases do Caderno usam a extensão .cpv. Informe um nome terminado em .cpv.",
                    )
                    return None
                if not resolved.suffix:
                    candidate = candidate.with_suffix(".cpv")
                    resolved = resolved.with_suffix(".cpv")
        except (OSError, RuntimeError, ValueError):
            show_alert(self.window, "Caminho inválido", "Escolha um arquivo permitido nesta pasta.")
            return None
        return candidate

    @staticmethod
    def _contains_symlink(path: Path) -> bool:
        """Detecta links em qualquer componente sem resolver o caminho antes da API."""
        current = path
        while current != current.parent:
            if current.is_symlink():
                return True
            current = current.parent
        return current.is_symlink()

    def _is_allowed(self, path: Path) -> bool:
        if self.allowed_root is None:
            return True
        return path == self.allowed_root or self.allowed_root in path.parents

    def submit(self):
        self.result = self._candidate_path()
        if self.result is not None:
            self.window.destroy()

    def _submit_event(self, _event=None):
        self.submit()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def cancel(self):
        self.window.destroy()

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.path_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    @staticmethod
    def _initial_directory(initialdir: Path) -> Path:
        try:
            candidate = Path(initialdir).expanduser().resolve(strict=True)
            return candidate if candidate.is_dir() else Path.home().resolve()
        except (OSError, RuntimeError):
            return Path.home().resolve()

    @staticmethod
    def _resolved_directory(directory: Path) -> Path:
        return Path(directory).expanduser().resolve(strict=True)


def ask_path(parent, mode: Literal["open", "save"], initialdir: Path,
             allowed_root: Path | None = None, purpose: str | None = None,
             allowed_suffixes: tuple[str, ...] | None = None) -> Path | None:
    """Solicita acesso ao arquivo de imagem ou à pasta de trabalho do cofre."""
    home = container_home()
    if home is not None:
        if mode == "open" and allowed_suffixes:
            return _select_sandbox_image(parent, initialdir, home, allowed_root, allowed_suffixes)
        folder = _authorize_sandbox_folder(parent, initialdir, home, allowed_root)
        if folder is None:
            return None
        initialdir = allowed_root = folder
    dialog = PathDialog(parent, mode, initialdir, allowed_root, purpose, allowed_suffixes)
    parent.wait_window(dialog.window)
    if home is not None and dialog.result is not None and not sandbox_allowed_path(dialog.result, home):
        show_alert(parent, "Caminho indisponível", "Escolha um arquivo em uma pasta pessoal autorizada.")
        return None
    return dialog.result


def _select_sandbox_image(parent, initialdir, home, allowed_root, suffixes):
    """Autoriza apenas o arquivo de imagem escolhido e respeita o perfil sintético."""
    selected = filedialog.askopenfilename(
        parent=parent, initialdir=str(initialdir), title="Escolher imagem",
        filetypes=(("Imagens", tuple(f"*{suffix}" for suffix in suffixes)),),
    )
    if not selected:
        return None
    image = Path(selected)
    if (not sandbox_allowed_path(image, home) or image.suffix.casefold() not in suffixes
            or (allowed_root is not None and not image.is_relative_to(allowed_root))):
        show_alert(parent, "Imagem indisponível", "Escolha uma imagem em uma pasta permitida.")
        return None
    return image


def _authorize_sandbox_folder(parent, initialdir, home, allowed_root=None):
    """Solicita acesso a uma pasta pelo painel nativo, necessário para gravação atômica."""
    if not sandbox_allowed_path(initialdir, home):
        initialdir = default_vault_directory(home)
    selected = filedialog.askdirectory(
        parent=parent, initialdir=str(initialdir), mustexist=True,
        title="Autorizar pasta para o Caderno",
    )
    if not selected:
        return None
    folder = Path(selected)
    if not sandbox_allowed_path(folder, home) or not folder.is_dir():
        show_alert(parent, "Pasta indisponível", "Escolha uma pasta pessoal fora de bibliotecas e aplicativos.")
        return None
    if allowed_root is not None and not folder.is_relative_to(allowed_root):
        show_alert(parent, "Pasta fora do perfil de teste", "Escolha a pasta sintética indicada.")
        return None
    return folder


def _vault_dialog_initial_directory(test_profile: str | None) -> Path:
    """Inicia em Documentos ou no perfil sintético, antes da autorização nativa."""
    if test_profile:
        return Path(test_profile)
    home = container_home()
    # No app empacotado, Path.home() aponta para o container. O painel nativo
    # recebe o caminho externo sem tentar listar Documentos antes da autorização.
    user_home = home.parents[3] if home is not None else Path.home()
    return user_home / "Documents"


class ChoiceDialog:
    """Oferece opções em uma lista modal que segue o tema do aplicativo."""

    def __init__(self, parent, title: str, prompt: str, options: list[tuple[str, str]], selected_id):
        self.result = None
        self.options = list(options)
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title(title)
        self.window.configure(bg=THEME.paper)
        self.window.resizable(True, True)
        self.window.transient(parent)
        self._build_content(prompt, selected_id)
        self.window.bind("<Return>", self._choose_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.option_list.focus_set)

    def _build_content(self, prompt: str, selected_id):
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.choice_dialog_padding,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text=self.window.title(), bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel, text=prompt, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_body, wraplength=360, justify="left",
        ).pack(anchor="w", pady=(0, 12))
        self._build_option_list(panel, selected_id)
        self._build_actions(panel)

    def _build_option_list(self, parent, selected_id):
        area = tk.Frame(parent, bg=THEME.state_panel)
        area.pack(fill="both", expand=True)
        self.option_list = tk.Listbox(
            area, bg=THEME.panel, fg=THEME.ink,
            selectbackground=THEME.selected_navigation_background,
            selectforeground=THEME.selected_navigation_foreground,
            font=THEME.font_body, relief="flat",
            highlightbackground=THEME.field_border,
            highlightcolor=THEME.green, highlightthickness=THEME.layout.highlight_thickness,
        )
        scrollbar = tk.Scrollbar(area, orient="vertical", command=self.option_list.yview)
        self.option_list.configure(yscrollcommand=scrollbar.set)
        self.option_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.selected_index = 0
        for index, (identifier, label) in enumerate(self.options):
            self.option_list.insert("end", label)
            if identifier == selected_id:
                self.selected_index = index
        if self.options:
            self.option_list.selection_set(self.selected_index)
            self.option_list.see(self.selected_index)
        self.option_list.bind("<Double-Button-1>", self._choose_event)

    def _build_actions(self, parent):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(12, 0))
        make_button(actions, "Cancelar", "secondary", pady=7, command=self.cancel).pack(
            side="right", padx=(8, 0),
        )
        make_button(actions, "Escolher", "primary", pady=7, command=self.choose).pack(side="right")

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.choice_dialog_size
        self.window.geometry(f"{width}x{height}")
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def choose(self):
        selection = self.option_list.curselection()
        if selection and selection[0] < len(self.options):
            self.result = self.options[selection[0]][0]
            self.window.destroy()

    def _choose_event(self, _event=None):
        self.choose()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def cancel(self):
        self.window.destroy()


def ask_choice(parent, title: str, prompt: str, options: list[tuple[str, str]], selected_id):
    """Mostra seletor modal próprio e retorna o identificador ou None ao cancelar."""
    dialog = ChoiceDialog(parent, title, prompt, options, selected_id)
    parent.wait_window(dialog.window)
    return dialog.result


class CollectionSearchDialog:
    """Busca uma coleção por nome e devolve o filtro confirmado."""

    def __init__(self, parent, collections, selected_collection):
        self.result = None
        self.options = [(None, "Todas as coleções"), *collections]
        self.visible_options = []
        self.selected_collection = selected_collection
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("Buscar coleção")
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content()
        self.window.bind("<Return>", self._choose_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.search_entry.focus_set)

    def _build_content(self):
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.choice_dialog_padding,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text="Buscar coleção", bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel, text="Digite para filtrar · use ↓, ↑ e Enter para escolher",
            bg=THEME.state_panel, fg=THEME.muted, font=THEME.font_tiny,
        ).pack(anchor="w", pady=(0, 8))
        self.search_entry = tk.Entry(
            panel, bg=THEME.panel, fg=THEME.ink, insertbackground=THEME.green,
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
            highlightthickness=THEME.layout.highlight_thickness, relief="flat",
            font=THEME.font_body,
        )
        self.search_entry.pack(fill="x", ipady=6, pady=(0, 10))
        self.search_entry.bind("<KeyRelease>", self._filter_options)
        self.search_entry.bind("<Down>", self._move_to_results)
        self.search_entry.bind("<Up>", self._move_to_results)
        self._build_results(panel)
        self._build_actions(panel)
        self._filter_options()

    def _build_results(self, parent):
        area = tk.Frame(parent, bg=THEME.state_panel)
        area.pack(fill="both", expand=True)
        self.result_list = tk.Listbox(
            area, bg=THEME.panel, fg=THEME.ink,
            selectbackground=THEME.selected_navigation_background,
            selectforeground=THEME.selected_navigation_foreground,
            font=THEME.font_body, relief="flat",
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
            highlightthickness=THEME.layout.highlight_thickness,
        )
        scrollbar = tk.Scrollbar(area, orient="vertical", command=self.result_list.yview)
        self.result_list.configure(yscrollcommand=scrollbar.set)
        self.result_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.result_list.bind("<Double-Button-1>", self._choose_event)

    def _filter_options(self, _event=None):
        query = self.search_entry.get().strip().casefold()
        self.visible_options = [
            item for item in self.options if query in item[1].casefold()
        ]
        self.result_list.delete(0, "end")
        if not self.visible_options:
            self.result_list.insert("end", "Nenhuma coleção encontrada")
            return "break"
        for _identifier, label in self.visible_options:
            self.result_list.insert("end", label)
        selected_index = next(
            (index for index, item in enumerate(self.visible_options)
             if item[0] == self.selected_collection),
            0,
        )
        self.result_list.selection_set(selected_index)
        self.result_list.see(selected_index)
        return "break"

    def _move_to_results(self, _event=None):
        self.result_list.focus_set()
        return "break"

    def _build_actions(self, parent):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(12, 0))
        make_button(actions, "Cancelar", "secondary", pady=7, command=self.cancel).pack(
            side="right", padx=(8, 0),
        )
        make_button(actions, "Filtrar", "primary", pady=7, command=self.choose).pack(side="right")

    def choose(self):
        selection = self.result_list.curselection()
        if selection and selection[0] < len(self.visible_options):
            self.result = (True, self.visible_options[selection[0]][0])
            self.window.destroy()

    def _choose_event(self, _event=None):
        self.choose()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def cancel(self):
        self.window.destroy()

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.choice_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")


def ask_collection_filter(parent, collections, selected_collection):
    """Retorna `(True, collection_id)` ao confirmar ou None quando cancelar."""
    dialog = CollectionSearchDialog(parent, collections, selected_collection)
    parent.wait_window(dialog.window)
    return dialog.result


class FilterDialog:
    """Seleciona coleção e hashtag em um modal estilizado do aplicativo."""

    def __init__(self, parent, collections, tags, selected_collection, selected_tag,
                 favorites_only=False):
        self.result = None
        self.favorites_only = favorites_only
        self.collection_options = [(None, "Todas as coleções"), *collections]
        self.tag_options = [(None, "Todas as hashtags"), *((tag, tag) for tag in tags)]
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("Filtrar notas")
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content(selected_collection, selected_tag)
        self.window.bind("<Return>", self._apply_event)
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.collection_list.focus_set)

    def _build_content(self, selected_collection, selected_tag):
        width, height = THEME.layout.filter_dialog_size
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.filter_dialog_padding,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text="Filtrar notas", bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 12))
        self.collection_list = self._build_picker(
            panel, "Coleção", self.collection_options, selected_collection,
        )
        self.tag_list = self._build_picker(panel, "Hashtag", self.tag_options, selected_tag)
        self._build_favorites_toggle(panel)
        self._build_actions(panel)
        self.window.geometry(f"{width}x{height}")
        self.window.minsize(width, height)

    def _build_picker(self, parent, title, options, selected_value):
        group = tk.Frame(parent, bg=THEME.state_panel)
        group.pack(fill="both", expand=True, pady=(0, 10))
        tk.Label(
            group, text=title, bg=THEME.state_panel, fg=THEME.ink, font=THEME.font_label,
        ).pack(anchor="w", pady=(0, 4))
        area = tk.Frame(group, bg=THEME.state_panel)
        area.pack(fill="both", expand=True)
        items = tk.Listbox(
            area, bg=THEME.panel, fg=THEME.ink,
            selectbackground=THEME.selected_navigation_background,
            selectforeground=THEME.selected_navigation_foreground,
            font=THEME.font_body, relief="flat",
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
            highlightthickness=THEME.layout.highlight_thickness,
        )
        scrollbar = tk.Scrollbar(area, orient="vertical", command=items.yview)
        items.configure(yscrollcommand=scrollbar.set)
        items.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        selected_index = 0
        for index, (value, label) in enumerate(options):
            items.insert("end", label)
            if value == selected_value:
                selected_index = index
        items.selection_set(selected_index)
        items.see(selected_index)
        return items

    def _build_actions(self, parent):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(4, 0))
        make_button(actions, "Cancelar", "secondary", pady=8, command=self.cancel).pack(
            side="right", padx=(8, 0),
        )
        make_button(actions, "Aplicar", "primary", pady=8, command=self.apply).pack(side="right")

    def _build_favorites_toggle(self, parent):
        label = "★ Somente favoritas" if self.favorites_only else "☆ Somente favoritas"
        self.favorites_button = make_button(
            parent, label, "secondary", pady=5, command=self.toggle_favorites,
        )
        self.favorites_button.pack(anchor="w", pady=(0, 8))

    def toggle_favorites(self):
        self.favorites_only = not self.favorites_only
        label = "★ Somente favoritas" if self.favorites_only else "☆ Somente favoritas"
        self.favorites_button.configure(text=label)

    def apply(self):
        collection = self._selected_value(self.collection_list, self.collection_options)
        tag = self._selected_value(self.tag_list, self.tag_options)
        self.result = collection, tag, self.favorites_only
        self.window.destroy()

    @staticmethod
    def _selected_value(listbox, options):
        selection = listbox.curselection()
        index = selection[0] if selection and selection[0] < len(options) else 0
        return options[index][0]

    def _apply_event(self, _event=None):
        self.apply()
        return "break"

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def cancel(self):
        self.window.destroy()

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.filter_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")


def ask_filters(parent, collections, tags, selected_collection, selected_tag, favorites_only=False):
    """Abre o modal de filtros e retorna as escolhas ou None ao cancelar."""
    dialog = FilterDialog(
        parent, collections, tags, selected_collection, selected_tag, favorites_only,
    )
    parent.wait_window(dialog.window)
    return dialog.result


class CalendarDialog:
    """Navega meses e escolhe uma data de criação sem editar notas."""

    def __init__(
        self, parent, initial_month: date, counts: dict[date, int],
        selected: date | None, on_result,
    ):
        self.result = None
        self.on_result = on_result
        self.completed = False
        self.month = initial_month.replace(day=1)
        self.counts = counts
        self.selected = selected
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("Calendário de notas")
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self._build_content()
        self.window.bind("<Escape>", self._cancel_event)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.previous_button.focus_set)

    def _build_content(self):
        panel = tk.Frame(self.window, bg=THEME.state_panel, padx=18, pady=18)
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text="Calendário de notas", bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 10))
        self.month_header = tk.Frame(panel, bg=THEME.state_panel)
        self.month_header.pack(fill="x", pady=(0, 8))
        self.previous_button = make_button(
            self.month_header, "‹ Mês anterior", "secondary", pady=5,
            command=lambda: self._shift_month(-1),
        )
        self.previous_button.pack(side="left")
        self.month_label = tk.Label(
            self.month_header, bg=THEME.state_panel, fg=THEME.ink,
            font=THEME.font_label,
        )
        self.month_label.pack(side="left", expand=True, padx=8)
        self.next_button = make_button(
            self.month_header, "Próximo mês ›", "secondary", pady=5,
            command=lambda: self._shift_month(1),
        )
        self.next_button.pack(side="right")
        self.days_panel = tk.Frame(panel, bg=THEME.state_panel)
        self.days_panel.pack(fill="both", expand=True)
        tk.Label(
            panel, text="O número em vermelho após · indica quantas notas foram criadas no dia.",
            bg=THEME.state_panel, fg=THEME.muted, font=THEME.font_tiny,
        ).pack(anchor="w", pady=(6, 0))
        actions = tk.Frame(panel, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(10, 0))
        self.clear_button = make_button(
            actions, "Limpar data", "secondary", pady=7, command=self.clear,
        )
        self.clear_button.pack(side="left")
        make_button(
            actions, "Cancelar", "secondary", pady=7, command=self.cancel,
        ).pack(side="right")
        self._render_days()

    def _render_days(self):
        for child in self.days_panel.winfo_children():
            child.destroy()
        self.month_label.configure(
            text=f"{MONTH_NAMES_PT[self.month.month].capitalize()} {self.month.year}",
        )
        for column, label in enumerate(("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")):
            tk.Label(
                self.days_panel, text=label, bg=THEME.state_panel,
                fg=THEME.muted, font=THEME.font_tiny,
            ).grid(row=0, column=column, sticky="nsew", padx=2, pady=3)
        self.day_buttons = {}
        for week_number, week in enumerate(
            month_calendar.monthcalendar(self.month.year, self.month.month), start=1,
        ):
            for weekday, day_number in enumerate(week):
                if day_number:
                    self.day_buttons[day_number] = self._render_day_button(
                        week_number, weekday, day_number,
                    )
        for column in range(7):
            self.days_panel.grid_columnconfigure(column, weight=1, uniform="calendar-day")

    def _render_day_button(self, row, column, day_number):
        selected_date = self.month.replace(day=day_number)
        count = self.counts.get(selected_date, 0)
        prefix = "✓ " if selected_date == self.selected else ""
        day = f"{prefix}{day_number}"
        button = make_button(
            self.days_panel, day,
            "primary" if selected_date == self.selected else "secondary",
            pady=7, command=lambda: self.choose(selected_date),
        )
        button.configure(width=7, padx=0)
        button.grid(row=row, column=column, sticky="nsew", padx=2, pady=2)
        if count:
            self._show_inline_count(button, day, count)
        return button

    def _show_inline_count(self, button, day, count):
        """Mantém dia e total na mesma linha, com a ação de teclado do botão original."""
        # Tk aceita uma única cor por botão. A linha central permite colorir só o total.
        background = button.cget("background")
        line = tk.Frame(button, bg=background)
        line.place(relx=0.5, rely=0.5, anchor="center")
        size = THEME.font_button if len(str(count)) < 3 else THEME.font_tiny
        for text, color in ((f"{day} · ", button.cget("fg")), (str(count), THEME.calendar_count)):
            label = tk.Label(
                line, text=text, fg=color, bg=background, font=size,
                padx=0, pady=0, borderwidth=0, cursor=CLICKABLE_CURSOR,
            )
            label.pack(side="left")
            label.bind("<Button-1>", lambda _event: button.invoke())

    def _shift_month(self, offset):
        month_index = self.month.year * 12 + self.month.month - 1 + offset
        year, month_zero = divmod(month_index, 12)
        self.month = date(year, month_zero + 1, 1)
        self._render_days()

    def choose(self, selected: date):
        self._complete(("date", selected))

    def clear(self):
        self._complete(("clear", None))

    def _complete(self, result):
        """Fecha uma vez e entrega o resultado sem bloquear o loop Tk."""
        if self.completed:
            return
        self.completed = True
        self.result = result
        if self.window.winfo_exists():
            try:
                self.window.grab_release()
            except tk.TclError:
                pass
            self.window.destroy()
        callback, self.on_result = self.on_result, None
        callback(result)

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.calendar_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def _cancel_event(self, _event=None):
        self.cancel()
        return "break"

    def cancel(self):
        self._complete(None)


def ask_calendar(parent, initial_month: date, counts: dict[date, int], selected, on_result):
    """Abre o calendário e entrega a escolha ao callback sem bloquear o Tk."""
    return CalendarDialog(parent, initial_month, counts, selected, on_result)


class UnsavedChangesDialog:
    """Pede uma decisão explícita antes de descartar um rascunho alterado."""

    def __init__(self, parent):
        self.result = "cancel"
        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.title("Alterações não salvas")
        self.window.configure(bg=THEME.paper)
        self.window.resizable(False, False)
        self.window.transient(parent)
        width, height = THEME.layout.unsaved_dialog_size
        self.window.geometry(f"{width}x{height}")
        panel = tk.Frame(
            self.window, bg=THEME.state_panel, padx=THEME.layout.unsaved_dialog_padding, pady=20,
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        tk.Label(
            panel, text="Este rascunho tem alterações.", bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel, text="Salve antes de continuar ou descarte o que ainda não foi salvo.",
            bg=THEME.state_panel, fg=THEME.muted, font=THEME.font_body,
            wraplength=width - 2 * (18 + THEME.layout.unsaved_dialog_padding), justify="left",
        ).pack(anchor="w")
        self._build_actions(panel)
        self.window.bind("<Return>", lambda _event: self.choose("save"))
        self.window.bind("<Command-s>", lambda _event: self.choose("save"))
        self.window.bind("<Escape>", lambda _event: self.choose("cancel"))
        self.window.bind("<Command-BackSpace>", lambda _event: self.choose("discard"))
        self.window.protocol("WM_DELETE_WINDOW", lambda: self.choose("cancel"))
        self._center_on_parent(parent)
        self.window.deiconify()
        self.window.grab_set()
        self.window.after_idle(self.save_button.focus_set)

    def _build_actions(self, parent):
        actions = tk.Frame(parent, bg=THEME.state_panel)
        actions.pack(fill="x", pady=(24, 0))
        actions.columnconfigure(0, weight=1)
        self.save_button = make_button(
            actions, "Salvar  ⌘S", "primary", pady=8, command=lambda: self.choose("save"),
        )
        discard_button = make_button(
            actions, "Descartar  ⌘⌫", "secondary", pady=8, command=lambda: self.choose("discard"),
        )
        cancel_button = make_button(
            actions, "Cancelar  Esc", "secondary", pady=8, command=lambda: self.choose("cancel"),
        )
        self.save_button.grid(row=0, column=0, sticky="e", padx=(0, 8))
        discard_button.grid(row=0, column=1, sticky="e", padx=(0, 8))
        cancel_button.grid(row=0, column=2, sticky="e")

    def _center_on_parent(self, parent):
        self.window.update_idletasks()
        width, height = THEME.layout.unsaved_dialog_size
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def choose(self, result: str):
        self.result = result
        self.window.destroy()


def ask_unsaved_changes(parent) -> str:
    """Devolve save, discard ou cancel depois de uma escolha explícita."""
    dialog = UnsavedChangesDialog(parent)
    parent.wait_window(dialog.window)
    return dialog.result


class CadernoApp:
    """Coordena o ciclo de abertura e fechamento do cofre pela interface."""

    _attachment_dialog: ImagePreviewDialog | ConfirmationDialog | None = None
    # A lista real substitui esta função por outra que mede e encurta o título.
    _note_list_label = staticmethod(str)

    def __init__(self, root: tk.Tk):
        self.root = root
        self.session: VaultSession | None = None
        self.active_entry_id = None
        self.saved_title = ""
        self.saved_body = ""
        self.saved_collection_id = None
        self.saved_tags = []
        self.favorite_choice = False
        self.saved_favorite = False
        self.collection_id_by_label = {}
        self.collection_filter_id = None
        self.tag_filter = None
        self.favorites_only = False
        self.created_date_filter: date | None = None
        self.sort_mode = DEFAULT_SORT_MODE
        self.editor_metadata_ready = False
        self.focus_mode = False
        self.letter_mode = False
        self._focus_pack_info = {}
        root.title("Caderno de Pensamentos")
        root.geometry(f"{THEME.layout.window_size[0]}x{THEME.layout.window_size[1]}")
        root.minsize(*THEME.layout.minimum_window_size)
        root.bind("<Configure>", self._on_window_resize, add="+")
        root.configure(bg=THEME.paper)
        self._configure_close_handlers()
        root.bind("<Command-n>", self._new_entry_shortcut)
        root.bind("<Command-j>", self._focus_body_shortcut)
        root.bind("<Command-f>", self._focus_search_shortcut)
        root.bind("<Command-k>", self._collection_switcher_shortcut)
        root.bind("<Control-Command-e>", self._toggle_note_focus_shortcut)
        root.bind("<Control-Command-l>", self._letter_mode_shortcut)
        configure_fonts()
        shell = tk.Frame(root, bg=THEME.paper)
        shell.pack(fill="both", expand=True)
        build_sidebar(shell, self)
        build_main_panel(shell, self)
        self.show_locked()
        self._restore_binding = root.bind("<Map>", self._restore_after_map, add="+")

    def _configure_close_handlers(self):
        """Encaminha janela, atalho e menu Aqua ao mesmo fechamento com rascunho."""
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        self.root.bind("<Command-q>", self._close_app_shortcut)
        if self.root.tk.call("tk", "windowingsystem") == "aqua":
            self.root.createcommand("::tk::mac::Quit", self.close_app)

    def show_release_notes(self):
        """Abre as novidades sem tocar na base nem no rascunho; sem o texto, explica a ausência."""
        try:
            notes = load_release_notes(APP_VERSION)
        except (OSError, ValueError):
            notes = RELEASE_NOTES_UNAVAILABLE
        return ReleaseNotesDialog(self.root, notes)

    def _close_app_shortcut(self, _event=None):
        self.close_app()
        return "break"

    def _restore_after_map(self, event):
        """Só inicia a restauração depois que a janela principal foi mapeada."""
        if event.widget is not self.root:
            return
        self.root.unbind("<Map>", self._restore_binding)
        self.root.after_idle(self.restore_last_vault)

    def create(self):
        """Pede destino e senha, cria cofre vazio e só então lembra o caminho."""
        profile = os.environ.get("CADERNO_UI_TEST_PROFILE")
        initialdir = _vault_dialog_initial_directory(profile)
        target = ask_path(self.root, "save", initialdir, Path(profile) if profile else None)
        if target is None:
            return
        if not self._path_allowed_in_test_profile(target):
            show_alert(
                self.root,
                "Arquivo fora da pasta de teste",
                "No perfil de teste, crie a base dentro da pasta de teste indicada no Terminal.",
            )
            return
        if target.exists():
            show_alert(self.root, "Não foi possível criar", "Já existe uma base com esse nome nesta pasta.")
            return
        password = ask_password(self.root, "Criar base", "Escolha uma senha para esta base.", "Continuar")
        if password is None:
            return
        confirmation = ask_password(
            self.root, "Confirmar senha", "Digite a senha novamente para confirmar.", "Confirmar"
        )
        if confirmation is None:
            return
        if not password or password != confirmation:
            show_alert(self.root, "Não foi possível criar", "A senha está vazia ou as confirmações não coincidem.")
            return
        if not self._confirm_pending_changes():
            return
        document = {
            "schema_version": 1,
            "collections": [{"id": "default", "name": "Geral"}],
            "attachments": [],
            "entries": [],
        }
        try:
            session = create_vault(target, password, VaultSnapshot(document))
        except FileExistsError:
            show_alert(self.root, "Não foi possível criar", "Já existe uma base com esse nome nesta pasta.")
            return
        except DurabilityUncertainError:
            show_alert(
                self.root,
                "Gravação incerta",
                "O arquivo pode ter sido criado, mas não foi possível confirmar sua gravação. "
                "Não tente sobrescrevê-lo; escolha-o e tente abri-lo para validar.",
            )
            return
        except Exception:
            show_alert(self.root, "Não foi possível criar", "Verifique o local escolhido e tente novamente.")
            return
        self._activate(session)
        self._remember_path(target)

    def choose(self):
        """Seleciona um arquivo de cofre e solicita a senha sem persistí-la."""
        profile = os.environ.get("CADERNO_UI_TEST_PROFILE")
        initialdir = _vault_dialog_initial_directory(profile)
        target = ask_path(self.root, "open", initialdir, Path(profile) if profile else None)
        if target is not None:
            self.unlock(target)

    def unlock(self, path: Path):
        """Abre um cofre; mensagens de falha não revelam detalhes internos do arquivo."""
        if not self._path_allowed_in_test_profile(path):
            show_alert(
                self.root,
                "Arquivo fora da pasta de teste",
                "No perfil de teste, escolha um arquivo dentro da pasta de teste indicada no Terminal.",
            )
            return
        if self._is_current_vault(path):
            return
        password = ask_password(self.root, "Abrir base", "Digite a senha desta base para desbloqueá-la.", "Abrir base")
        if password is None:
            return
        try:
            session = open_vault(path, password)
        except Exception:
            show_alert(
                self.root,
                "Não foi possível abrir a base",
                "A senha pode estar incorreta ou o arquivo pode estar inválido ou indisponível.",
            )
            return
        if not self._confirm_pending_changes():
            session.close()
            return
        self._activate(session)
        self._remember_path(path)

    def _is_current_vault(self, path: Path) -> bool:
        if self.session is None:
            return False
        try:
            return Path(path).expanduser().resolve(strict=False) == self.session.path
        except (AttributeError, OSError, RuntimeError):
            return False

    @staticmethod
    def _path_allowed_in_test_profile(path: Path) -> bool:
        """Restringe cofres ao perfil descartável quando o launcher de UI está ativo."""
        profile = os.environ.get("CADERNO_UI_TEST_PROFILE")
        if not profile:
            return True
        try:
            root = Path(profile).expanduser().resolve()
            target = Path(path).expanduser().resolve()
            return target != root and target.is_relative_to(root)
        except (OSError, RuntimeError):
            return False

    def _remember_path(self, path: Path):
        try:
            save_last_vault(path)
        except OSError:
            show_alert(self.root, "Base aberta", "A base está aberta, mas não foi possível lembrar este caminho.")

    def _activate(self, session: VaultSession):
        """Efetiva uma abertura já confirmada e libera os dados da sessão anterior."""
        self._release_session_references()
        self.session = session
        self._reset_search_for_locked_view()
        self.active_entry_id = self._first_entry_id(session.snapshot.document)
        self.show_unlocked(session)

    def _release_session_references(self):
        """Fecha a sessão e solta dados e widgets do editor, sem prometer zeroização.

        Deve ser chamada somente após confirmar alterações pendentes. A próxima
        renderização destrói os widgets antigos; cancelar uma troca não chega aqui.
        """
        if self.focus_mode:
            self.exit_note_focus()
        if self.session is not None:
            self.session.close()
        self.session = None
        self.active_entry_id = None
        self.saved_title = self.saved_body = ""
        self.saved_collection_id = None
        self.saved_tags = []
        self.favorite_choice = self.saved_favorite = False
        self.new_entry_collection_id = None
        self.editor_metadata_ready = False
        self.editor_attachments = []
        self.saved_editor_attachments = ()
        self.attachment_photo_refs = []
        self.collection_options = []
        self.collection_id_by_label = {}
        self.note_entry_ids = []
        self._focus_pack_info = {}
        self.letter_mode = False
        self._release_editor_widgets()

    def _release_editor_widgets(self):
        """Remove os ponteiros para widgets e variáveis Tk que exibiam dados do cofre."""
        self._dismiss_attachment_dialog()
        for name in (
            "title_entry", "body_editor", "body_preview", "tags_entry", "title_dates",
            "collection_choice", "collection_selector", "favorite_button", "note_list",
            "editor_panel", "note_list_panel", "title_header", "metadata_panel",
            "body_header", "body_label", "word_count", "body_mode_button", "focus_button",
            "letter_mode_button", "body_frame", "body_surface", "body_content",
            "body_scrollbar", "preview_scrollbar", "editor_actions",
            "delete_entry_button", "attachment_panel", "attachment_canvas",
            "attachment_list", "attachment_window", "attachment_label", "attachment_list_area",
        ):
            setattr(self, name, None)
        self.body_mode = "edit"

    def show_locked(self):
        self.status.configure(text="●  Nenhuma base aberta", fg=THEME.locked_status)
        self.status_detail.configure(text="Escolha ou crie uma base para começar")
        self.title_entry = None
        self.body_editor = None
        self.editor_metadata_ready = False
        _set_button_state(self.new_entry_button, "disabled")
        _set_button_state(self.collection_add_button, "disabled")
        for name in ("backup_button", "restore_backup_button", "change_password_button"):
            button = getattr(self, name, None)
            if button is not None:
                _set_button_state(button, "disabled")
                button.pack_forget()
        self.search_area.pack_forget()
        self.welcome_area.pack(
            fill="x", before=self.state_area, pady=(0, THEME.layout.welcome_bottom_padding),
        )
        self._reset_search_for_locked_view()
        self.close_button.pack_forget()
        self.render_state(
            "Seu caderno começa com uma ideia.",
            "Abra ou crie uma base criptografada para começar.",
            ("Escolher base", self.choose, "primary"),
            ("Criar base", self.create, "primary"),
            note=BASE_FOLDER_NOTE,
        )
        self._render_collection_list()

    def show_unlocked(self, session: VaultSession):
        self.status.configure(text="●  Base aberta", fg=THEME.green)
        self.status_detail.configure(text=session.path.name)
        _set_button_state(self.new_entry_button, "normal")
        _set_button_state(self.collection_add_button, "normal")
        for button, padding in (
            (getattr(self, "backup_button", None), (8, 0)),
            (getattr(self, "restore_backup_button", None), (6, 0)),
            (getattr(self, "change_password_button", None), (6, 0)),
        ):
            if button is not None:
                _set_button_state(button, "normal")
                button.pack(fill="x", padx=8, pady=padding)
        self.welcome_area.pack_forget()
        self.search_area.pack(fill="x", before=self.state_area)
        search_entry = getattr(self, "search_entry", None)
        if search_entry is not None:
            search_entry.configure(state="normal")
        filter_button = getattr(self, "filter_button", None)
        if filter_button is not None:
            _set_button_state(filter_button, "normal")
        calendar_button = getattr(self, "calendar_button", None)
        if calendar_button is not None:
            _set_button_state(calendar_button, "normal")
        sort_button = getattr(self, "sort_button", None)
        if sort_button is not None:
            _set_button_state(sort_button, "normal")
        self.close_button.pack(fill="x", padx=8, pady=(8, 0))
        self._render_collection_list()
        self.refresh_notes()

    @staticmethod
    def _first_entry_id(document):
        entries = sorted(document["entries"], key=lambda entry: entry["updated_at"], reverse=True)
        return entries[0]["id"] if entries else None

    def refresh_notes(self):
        """Renderiza a lista e o editor para o snapshot da sessão ativa."""
        self._dismiss_attachment_dialog()
        was_focused = self.focus_mode
        if was_focused:
            letter_mode = self.letter_mode
            self.exit_note_focus()
        for child in self.state_area.winfo_children():
            child.destroy()
        layout = tk.Frame(self.state_area, bg=THEME.state_panel)
        layout.pack(fill="both", expand=True)
        list_panel = tk.Frame(layout, bg=THEME.state_panel, width=THEME.layout.notes_list_width)
        list_panel.pack(side="left", fill="y", padx=(0, THEME.layout.notes_list_gap))
        list_panel.pack_propagate(False)
        tk.Label(
            list_panel, text="NOTAS", bg=THEME.state_panel,
            fg=THEME.muted, font=THEME.font_mono_small,
        ).pack(anchor="w", pady=(0, 8))
        self._render_note_list(list_panel)
        self.editor_panel = tk.Frame(layout, bg=THEME.state_panel)
        self.editor_panel.pack(side="left", fill="both", expand=True)
        self.note_list_panel = list_panel
        entry = self._active_entry()
        self._render_note_editor(entry)
        if was_focused:
            self.letter_mode = letter_mode
            self.enter_note_focus()

    def _reset_search_for_locked_view(self):
        """Limpa a busca ao fechar a base e desativa o campo bloqueado."""
        self.search_query = ""
        self.collection_filter_id = None
        self.tag_filter = None
        self.favorites_only = False
        self.created_date_filter = None
        self.sort_mode = DEFAULT_SORT_MODE
        filter_button = getattr(self, "filter_button", None)
        if filter_button is not None:
            filter_button.configure(text="Filtrar ▾")
            _set_button_state(filter_button, "disabled")
        sort_button = getattr(self, "sort_button", None)
        if sort_button is not None:
            sort_button.configure(text=self._sort_button_text())
            _set_button_state(sort_button, "disabled")
        calendar_button = getattr(self, "calendar_button", None)
        if calendar_button is not None:
            calendar_button.configure(text="Calendário ▾")
            _set_button_state(calendar_button, "disabled")
        search_entry = getattr(self, "search_entry", None)
        if search_entry is None:
            return
        search_entry.configure(state="normal")
        search_entry.delete(0, "end")
        search_entry.insert(0, self.search_placeholder)
        search_entry.configure(fg=THEME.muted, state="disabled")
        self.search_placeholder_visible = True

    def _search_focus_in(self, _event=None):
        if not getattr(self, "search_placeholder_visible", False):
            return
        self.search_entry.delete(0, "end")
        self.search_entry.configure(fg=THEME.ink)
        self.search_placeholder_visible = False

    def _search_focus_out(self, _event=None):
        if self.search_entry.get().strip():
            return
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, self.search_placeholder)
        self.search_entry.configure(fg=THEME.muted)
        self.search_placeholder_visible = True
        self.set_search_query("")

    def _search_key_release(self, _event=None):
        if not self.search_placeholder_visible:
            self.set_search_query(self.search_entry.get())

    def _search_escape(self, _event=None):
        self.search_entry.delete(0, "end")
        self.set_search_query("")
        return "break"

    def set_search_query(self, query: str):
        """Atualiza o filtro em memória sem recriar o editor nem seus rascunhos."""
        self.search_query = query.strip().casefold()
        if getattr(self, "session", None) is not None and hasattr(self, "note_list"):
            self._populate_note_list()

    def choose_filters(self):
        """Abre filtros temporários de coleção e hashtag para a lista atual."""
        if self.session is None:
            return
        document = self.session.snapshot.document
        collections = [(item["id"], item["name"]) for item in document["collections"]]
        tags = self._available_tags(document)
        selection = ask_filters(
            self.root, collections, tags, self.collection_filter_id, self.tag_filter,
            self.favorites_only,
        )
        if selection is None:
            return
        self.collection_filter_id, self.tag_filter, self.favorites_only = selection
        self._update_filter_button()
        self._populate_note_list()
        self._render_collection_list()

    def filter_by_collection(self, collection_id: str):
        """Alterna o filtro da coleção clicada sem recriar a nota em edição."""
        if self.session is None or not any(
            item["id"] == collection_id
            for item in self.session.snapshot.document["collections"]
        ):
            return "break"
        self.collection_filter_id = (
            None if self.collection_filter_id == collection_id else collection_id
        )
        self._update_filter_button()
        self._populate_note_list()
        self._render_collection_list()
        return "break"

    def choose_sort(self):
        """Escolhe a ordem da lista usando o seletor modal compartilhado."""
        if self.session is None:
            return
        selected = ask_choice(
            self.root, "Ordenar notas", "Escolha como organizar as notas.",
            list(SORT_OPTIONS), self.sort_mode,
        )
        if selected is None:
            return
        self.sort_mode = selected
        self.sort_button.configure(text=self._sort_button_text())
        self._populate_note_list()

    def choose_calendar(self):
        """Escolhe um dia de criação e atualiza só a lista de notas."""
        if self.session is None:
            return
        document = self.session.snapshot.document
        entries = document["entries"]
        initial_date = self._calendar_initial_date(entries)
        counts = {}
        for entry in entries:
            created_date = local_created_date(entry)
            counts[created_date] = counts.get(created_date, 0) + 1
        ask_calendar(
            self.root, initial_date.replace(day=1), counts,
            self.created_date_filter, self._apply_calendar_selection,
        )

    def _apply_calendar_selection(self, selection):
        """Aplica seleção do calendário sem substituir o rascunho ativo."""
        if selection is None:
            return
        action, selected_date = selection
        self.created_date_filter = selected_date if action == "date" else None
        self._update_calendar_button()
        self._update_filter_button()
        self._populate_note_list()

    def _calendar_initial_date(self, entries):
        selected = getattr(self, "created_date_filter", None)
        if selected is not None:
            return selected
        active = self._active_entry()
        if active is not None:
            return local_created_date(active)
        if entries:
            latest = max(
                entries,
                key=lambda entry: datetime.fromisoformat(
                    entry["created_at"].replace("Z", "+00:00"),
                ),
            )
            return local_created_date(latest)
        return date.today()

    def _update_calendar_button(self):
        selected = self.created_date_filter
        label = f"Data: {selected:%d/%m/%Y} ▾" if selected else "Calendário ▾"
        self.calendar_button.configure(text=label)

    def _sort_button_text(self):
        return f"Ordenar: {SORT_BUTTON_LABELS[self.sort_mode]} ▾"

    @staticmethod
    def _available_tags(document):
        tags = {tag.casefold(): tag for entry in document["entries"] for tag in entry["tags"]}
        return sorted(tags.values(), key=str.casefold)

    def _update_filter_button(self):
        active = (
            int(self.collection_filter_id is not None)
            + int(self.tag_filter is not None)
            + int(self.favorites_only)
            + int(getattr(self, "created_date_filter", None) is not None)
        )
        label = f"Filtros ({active}) ▾" if active else "Filtrar ▾"
        self.filter_button.configure(text=label)

    def _matching_entries(self):
        document = self.session.snapshot.document
        collections = {item["id"]: item["name"] for item in document["collections"]}
        entries = self._sort_entries(document["entries"], self.sort_mode)
        return [
            entry for entry in entries
            if self._entry_matches_query(entry, collections, self.search_query)
            and self._entry_matches_filters(entry)
        ]

    @staticmethod
    def _sort_entries(entries, mode: str):
        field, direction = mode.rsplit("_", 1)
        if field == "title":
            key = lambda entry: entry["title"].casefold()
        else:
            key = lambda entry: entry[f"{field}_at"]
        return sorted(entries, key=key, reverse=direction == "desc")

    @staticmethod
    def _entry_matches_query(entry, collections, query: str) -> bool:
        if not query:
            return True
        collection = collections.get(entry["collection_id"], "")
        searchable = " ".join((
            entry["title"], entry["body_markdown"], collection, *entry["tags"],
        )).casefold()
        return all(term in searchable for term in query.split())

    def _entry_matches_filters(self, entry) -> bool:
        selected_date = getattr(self, "created_date_filter", None)
        if selected_date is not None and local_created_date(entry) != selected_date:
            return False
        if self.collection_filter_id and entry["collection_id"] != self.collection_filter_id:
            return False
        if self.favorites_only and not entry["favorite"]:
            return False
        tags = {tag.casefold() for tag in entry["tags"]}
        return self.tag_filter is None or self.tag_filter.casefold() in tags

    def _populate_note_list(self):
        entries = self._matching_entries()
        self.note_list.delete(0, "end")
        self.note_entry_ids = [entry["id"] for entry in entries]
        for entry in entries:
            self.note_list.insert("end", self._note_list_label(entry["title"]))
        has_filters = (
            self.search_query or self.collection_filter_id or self.tag_filter
            or self.favorites_only or getattr(self, "created_date_filter", None)
        )
        if not entries and has_filters:
            self.note_list.insert("end", "Nenhuma nota encontrada")
        if self.active_entry_id in self.note_entry_ids:
            index = self.note_entry_ids.index(self.active_entry_id)
            self.note_list.selection_set(index)
            self.note_list.see(index)

    def _active_entry(self):
        if self.session is None or self.active_entry_id is None:
            return None
        return next(
            (entry for entry in self.session.snapshot.document["entries"]
             if entry["id"] == self.active_entry_id),
            None,
        )

    def add_collection(self):
        """Pede um nome e persiste uma coleção sem alterar notas existentes."""
        if self.session is None or not self._confirm_pending_changes():
            return False
        name = ask_text(self.root, "Nova coleção", "Nome da coleção:")
        if name is None:
            return False
        name = name.strip()
        if not name or len(name) > 4096:
            show_alert(self.root, "Nome inválido", "Informe um nome de até 4096 caracteres.")
            return False
        current_snapshot = self.session.snapshot
        document = current_snapshot.document
        if any(item["name"].casefold() == name.casefold() for item in document["collections"]):
            show_alert(self.root, "Coleção existente", f"Já existe uma coleção chamada “{name}”.")
            return False
        document["collections"].append({"id": str(uuid4()), "name": name})
        try:
            snapshot = VaultSnapshot(document, current_snapshot.attachments)
            self.session.save(snapshot)
        except CapacityExceededError as error:
            self._show_capacity_alert(error)
            return False
        except DurabilityUncertainError:
            self._render_collection_list()
            self.refresh_notes()
            show_alert(self.root, "Gravação incerta", "A coleção está visível na base; confira o arquivo antes de fechar.")
            return False
        except Exception:
            show_alert(self.root, "Não foi possível criar", "A coleção não foi salva. A base pode ter mudado ou estar indisponível.")
            return False
        self._render_collection_list()
        self.refresh_notes()
        return True

    def rename_collection(self, collection_id):
        """Renomeia e persiste uma coleção, preservando seu identificador."""
        if self.session is None or not self._confirm_pending_changes():
            return False
        snapshot = self.session.snapshot
        collection = next(
            (item for item in snapshot.document["collections"] if item["id"] == collection_id), None,
        )
        if collection is None:
            return False
        name = ask_text(
            self.root, "Renomear coleção", "Novo nome da coleção:",
            action_label="Renomear", initial_value=collection["name"],
        )
        if name is None:
            return False
        name = name.strip()
        if not name or len(name) > 4096:
            show_alert(self.root, "Nome inválido", "Informe um nome de até 4096 caracteres.")
            return False
        if any(
            item["id"] != collection_id and item["name"].casefold() == name.casefold()
            for item in snapshot.document["collections"]
        ):
            show_alert(self.root, "Coleção existente", f"Já existe uma coleção chamada “{name}”.")
            return False
        document = snapshot.document
        next(item for item in document["collections"] if item["id"] == collection_id)["name"] = name
        try:
            self.session.save(VaultSnapshot(document, snapshot.attachments))
        except CapacityExceededError as error:
            self._show_capacity_alert(error)
            return False
        except DurabilityUncertainError:
            self._render_collection_list()
            self.refresh_notes()
            show_alert(self.root, "Gravação incerta", "Confira a base antes de fechar.")
            return False
        except Exception:
            show_alert(self.root, "Não foi possível renomear", "A coleção não foi renomeada.")
            return False
        self._render_collection_list()
        self.refresh_notes()
        return True

    def _render_collection_list(self):
        """Mostra as coleções da sessão atual ou o estado vazio da barra lateral."""
        area = getattr(self, "collection_items", None)
        if area is None:
            return
        for child in area.winfo_children():
            child.destroy()
        collections = self.session.snapshot.document["collections"] if self.session else []
        if not collections:
            tk.Label(
                area, text="Suas coleções aparecerão aqui", bg=THEME.sidebar, fg=THEME.muted,
                anchor="w", padx=10, pady=8, font=THEME.font_label,
            ).pack(fill="x")
            return
        for collection in collections:
            collection_id = collection["id"]
            selected = self.collection_filter_id == collection_id
            label = tk.Label(
                area, text=collection["name"],
                bg=THEME.selected_navigation_background if selected else THEME.sidebar,
                fg=THEME.selected_navigation_foreground if selected else THEME.ink,
                anchor="w", padx=10, pady=5, font=THEME.font_label,
                cursor=CLICKABLE_CURSOR, takefocus=True,
            )
            label.pack(fill="x")
            for event in ("<Button-1>", "<Return>", "<space>"):
                label.bind(event, lambda _event, ident=collection_id: self.filter_by_collection(ident))
            for event in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
                label.bind(
                    event,
                    lambda click, ident=collection_id: self._show_collection_context_menu(click, ident),
                )
            label.bind(
                "<Enter>",
                lambda event, ident=collection_id: self._collection_item_hover(event.widget, ident, True),
            )
            label.bind(
                "<Leave>",
                lambda event, ident=collection_id: self._collection_item_hover(event.widget, ident, False),
            )

    def _show_collection_context_menu(self, event, collection_id: str):
        """Abre ações da coleção sob o ponteiro, sem aplicar o filtro lateral."""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(
            label="Renomear",
            command=lambda: self.rename_collection(collection_id),
        )
        menu.add_command(
            label="Nova nota nesta coleção",
            command=lambda: self.new_entry(collection_id),
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def _collection_item_hover(self, label, collection_id: str, hovered: bool):
        """Destaca uma coleção no hover ou enquanto seu filtro está ativo."""
        highlighted = hovered or self.collection_filter_id == collection_id
        label.configure(
            bg=THEME.selected_navigation_background if highlighted else THEME.sidebar,
            fg=THEME.selected_navigation_foreground if highlighted else THEME.ink,
        )

    @staticmethod
    def _parse_tags(value: str) -> list[str]:
        """Converte hashtags separadas por vírgula em nomes únicos sem `#`."""
        tags = []
        for part in value.split(","):
            tag = part.strip().lstrip("#").strip()
            if tag and tag not in tags:
                tags.append(tag)
        return tags

    def _editor_metadata(self):
        if not self.editor_metadata_ready:
            entry = self._active_entry()
            if entry:
                return entry["collection_id"], list(entry["tags"])
            collections = self.session.snapshot.document["collections"] if self.session else []
            return (collections[0]["id"] if collections else None), []
        label = self.collection_choice.get()
        collection_id = self.collection_id_by_label.get(label, label)
        tags = self._parse_tags(self.tags_entry.get())
        collections = self.session.snapshot.document["collections"]
        available_ids = {item["id"] for item in collections}
        if collection_id not in available_ids:
            entry = self._active_entry()
            collection_id = entry["collection_id"] if entry else None
            if collection_id is None and collections:
                collection_id = collections[0]["id"]
        return collection_id, tags

    def choose_collection(self):
        """Atualiza a coleção do rascunho sem persistir antes do salvamento da nota."""
        selected_id = self.collection_id_by_label.get(self.collection_choice.get())
        collection_id = ask_choice(
            self.root, "Coleção da nota", "Escolha uma coleção para esta nota.",
            self.collection_options, selected_id,
        )
        if collection_id is None:
            return
        label = next(
            label for identifier, label in self.collection_options
            if identifier == collection_id
        )
        self.collection_choice.set(label)
        self.collection_selector.configure(text=label)

    def _render_note_list(self, parent):
        listbox = tk.Listbox(
            parent, bg=THEME.panel, fg=THEME.ink, selectbackground=THEME.selected_navigation_background,
            selectforeground=THEME.selected_navigation_foreground, font=THEME.font_body,
            relief="flat", borderwidth=THEME.layout.list_inner_padding,
            highlightbackground=THEME.field_border,
            highlightcolor=THEME.green, highlightthickness=THEME.layout.highlight_thickness,
        )
        scrollbar = tk.Scrollbar(parent, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        listbox.pack(side="left", fill="both", expand=True)
        listbox.bind("<<ListboxSelect>>", self._select_list_entry)
        self.note_list = listbox
        measure = font.Font(root=self.root, font=THEME.font_body).measure
        inner_border = THEME.layout.list_inner_padding + THEME.layout.highlight_thickness
        title_width = (
            THEME.layout.notes_list_width - scrollbar.winfo_reqwidth() - 2 * inner_border - 4
        )
        self._note_list_label = lambda title: ellipsize(title, title_width, measure)
        self._populate_note_list()

    def _render_note_editor(self, entry):
        title = entry["title"] if entry else ""
        body = entry["body_markdown"] if entry else ""
        self.saved_title, self.saved_body = title, body
        self._initialize_editor_metadata(entry)
        self._render_title_field(title, entry)
        self._render_metadata_fields()
        self._initialize_editor_attachments(entry)
        self._render_attachment_panel()
        # O pack reserva espaço por ordem: as ações vêm antes do corpo, que cede altura.
        self._render_editor_actions()
        self._render_body_field(body)

    def _initialize_editor_metadata(self, entry):
        collection_id = entry["collection_id"] if entry else getattr(
            self, "new_entry_collection_id", None,
        )
        self.collection_choice = tk.StringVar(self.editor_panel)
        self.saved_collection_id = self._load_collection_options(collection_id)
        self.saved_tags = list(entry["tags"]) if entry else []
        self.favorite_choice = bool(entry["favorite"]) if entry else False
        self.saved_favorite = self.favorite_choice

    def _load_collection_options(self, collection_id):
        """Recarrega as opções, seleciona a coleção pedida e devolve seu ID."""
        self.collection_options = self._collection_options(self.session.snapshot.document)
        self.collection_id_by_label = {
            label: identifier for identifier, label in self.collection_options
        }
        collection_id = collection_id or self.collection_options[0][0]
        self.collection_choice.set(next(
            (label for ident, label in self.collection_options if ident == collection_id),
            self.collection_options[0][1],
        ))
        return collection_id

    def _render_title_field(self, title, entry):
        header = tk.Frame(self.editor_panel, bg=THEME.state_panel)
        header.pack(fill="x", pady=(0, 5))
        self.title_header = header
        tk.Label(
            header, text="Título", bg=THEME.state_panel,
            fg=THEME.ink, font=THEME.font_label,
        ).pack(side="left")
        self.favorite_button = make_button(
            header, self._favorite_button_text(), "secondary", pady=4,
            command=self.toggle_favorite,
        )
        self.favorite_button.pack(side="right")
        self.export_note_button = make_button(
            header, "Exportar nota", "secondary", pady=4,
            command=self.export_note_markdown,
        )
        self.export_note_button.pack(side="right", padx=(0, 8))
        dates = self._format_note_dates(entry) if entry else UNSAVED_NOTE_DATES_LABEL
        self.title_dates = tk.Label(
            self.editor_panel, text=dates,
            bg=THEME.state_panel, fg=THEME.muted, font=THEME.font_tiny,
        )
        self.title_dates.pack(anchor="w", pady=(0, 8))
        self.title_entry = tk.Entry(
            self.editor_panel, bg=THEME.panel, fg=THEME.ink,
            insertbackground=THEME.green, font=THEME.font_heading,
            relief="flat", borderwidth=THEME.layout.field_inner_padding,
            highlightthickness=THEME.layout.highlight_thickness,
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
        )
        self.title_entry.pack(fill="x", pady=(0, 12))
        self.title_entry.insert(0, title)

    def _favorite_button_text(self):
        return "★ Favorita" if self.favorite_choice else "☆ Favoritar"

    def toggle_favorite(self):
        """Alterna o estado favorito apenas no rascunho até salvar a nota."""
        self.favorite_choice = not self.favorite_choice
        self.favorite_button.configure(text=self._favorite_button_text())

    def export_note_markdown(self):
        """Exporta o conteúdo atual do editor depois de confirmar a saída do cofre."""
        if self.session is None:
            return False
        title, body = self._editor_values()
        title = title.strip()
        if not title:
            show_alert(self.root, "Título necessário", "Dê um título à nota antes de exportar.")
            self._focus_editor_field(self.title_entry)
            return False
        confirmed = ask_confirmation(
            self.root, "Exportar nota",
            "Tem certeza de que deseja exportar a nota para fora do cofre?",
            "Exportar", cancel_by_default=True,
        )
        if not confirmed:
            return False
        try:
            destination = write_markdown_note(self.session.path.parent, title, body)
        except OSError:
            show_alert(
                self.root, "Não foi possível exportar a nota",
                "Nenhum arquivo existente foi alterado. Verifique a pasta do cofre e tente novamente.",
            )
            return False
        show_alert(self.root, "Nota exportada", f"Arquivo criado ao lado da base: {destination.name}")
        return True

    def _render_metadata_fields(self):
        options = self.collection_options
        selected_label = self.collection_choice.get()
        metadata = tk.Frame(self.editor_panel, bg=THEME.state_panel)
        metadata.pack(fill="x", pady=(0, 8))
        self.metadata_panel = metadata
        collection_column = tk.Frame(metadata, bg=THEME.state_panel)
        collection_column.pack(side="left", fill="x", expand=True, padx=(0, 8))
        tags_column = tk.Frame(metadata, bg=THEME.state_panel)
        tags_column.pack(side="left", fill="x", expand=True)
        tk.Label(
            collection_column, text="Coleção", bg=THEME.state_panel,
            fg=THEME.ink, font=THEME.font_label,
        ).pack(anchor="w", pady=(0, 4))
        self.collection_selector = make_button(
            collection_column, selected_label, "secondary", pady=5,
            command=self.choose_collection,
        )
        self.collection_selector.configure(
            wraplength=180, justify="left", anchor="w",
        )
        self.collection_selector.pack(fill="x")
        tk.Label(
            tags_column, text="Hashtags", bg=THEME.state_panel,
            fg=THEME.ink, font=THEME.font_label,
        ).pack(anchor="w", pady=(0, 4))
        self.tags_entry = tk.Entry(
            tags_column, bg=THEME.panel, fg=THEME.ink, insertbackground=THEME.green,
            font=THEME.font_body, relief="flat", borderwidth=THEME.layout.field_inner_padding,
            highlightthickness=THEME.layout.highlight_thickness,
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
        )
        self.tags_entry.pack(fill="x")
        self.tags_entry.insert(0, self._tags_text(self.saved_tags))
        self.editor_metadata_ready = True

    def _render_body_field(self, body):
        self.body_header = tk.Frame(self.editor_panel, bg=THEME.state_panel)
        self.body_header.pack(fill="x", pady=(0, 5))
        self.body_label = tk.Label(
            self.body_header, text="Texto  ⌘J", bg=THEME.state_panel,
            fg=THEME.ink, font=THEME.font_label,
        )
        self.body_label.pack(side="left")
        self.body_mode = "edit"
        self.body_mode_button = make_button(
            self.body_header, "Visualizar", "secondary", pady=5,
            command=self.toggle_body_preview,
        )
        self.body_mode_button.pack(side="right", padx=(8, 0))
        self.focus_button = make_button(
            self.body_header, f"Expandir escrita  {NOTE_FOCUS_SHORTCUT_LABEL}",
            "secondary", pady=5,
            command=self.toggle_note_focus,
        )
        self.focus_button.pack(side="right")
        self.letter_mode_button = make_button(
            self.body_header, self._letter_mode_button_text(), "secondary", pady=5,
            command=self.toggle_letter_mode,
        )
        self._render_body_surface()
        self.body_editor = tk.Text(
            self.body_content, bg=THEME.panel, fg=THEME.ink,
            insertbackground=THEME.green, font=THEME.font_text, height=8,
            wrap="word", undo=True, relief="flat",
            padx=THEME.layout.editor_text_padding[0], pady=THEME.layout.editor_text_padding[1],
            highlightthickness=THEME.layout.highlight_thickness,
            highlightbackground=THEME.field_border, highlightcolor=THEME.green,
        )
        self.body_scrollbar = tk.Scrollbar(
            self.body_content, orient="vertical", command=self.body_editor.yview,
        )
        self.body_editor.pack(side="left", fill="both", expand=True)
        self.body_scrollbar.pack(side="right", fill="y")
        self.body_editor.configure(yscrollcommand=self.body_scrollbar.set)
        self.body_editor.insert("1.0", body)
        # Sem isto, desfazer logo após abrir a nota apagaria o texto carregado.
        self.body_editor.edit_reset()
        self._attach_word_count(body)
        self.body_preview = None
        self.preview_scrollbar = None
        self._bind_editor_shortcuts()

    def _render_body_surface(self):
        """Monta fundo, folha e conteúdo que o Modo Carta redimensiona."""
        body_frame = tk.Frame(self.editor_panel, bg=THEME.state_panel)
        body_frame.pack(fill="both", expand=True)
        self.body_frame = body_frame
        body_surface = tk.Frame(body_frame, bg=THEME.panel)
        body_surface.pack(fill="both", expand=True)
        self.body_surface = body_surface
        body_content = tk.Frame(body_surface, bg=THEME.panel)
        body_content.pack(fill="both", expand=True)
        self.body_content = body_content

    def _bind_editor_shortcuts(self):
        """Liga ênfase, colagem, salvar e Escape aos campos da nota."""
        self.body_editor.bind("<Command-b>", lambda _event: self._toggle_emphasis("**"))
        self.body_editor.bind("<Command-i>", lambda _event: self._toggle_emphasis("*"))
        self.body_editor.bind("<Command-v>", self._paste_clipboard_image)
        self.body_editor.bind("<Control-v>", self._paste_clipboard_image)
        self.body_editor.bind("<KP_Enter>", self._insert_note_newline)
        for widget in (
            self.title_entry, self.tags_entry, self.collection_selector,
            self.favorite_button, self.export_note_button, self.body_editor,
        ):
            widget.bind("<Command-s>", self._save_shortcut)
            widget.bind("<Escape>", self._editor_escape_shortcut)

    def _attach_word_count(self, body):
        """Agrupa edições rápidas e cancela a contagem ao destruir o editor da nota."""
        editor = self.body_editor
        self.word_count = tk.Label(
            self.body_header, text=word_count_label(body), bg=THEME.state_panel,
            fg=THEME.muted, font=THEME.font_label,
        )
        self.word_count.pack(side="left", padx=(8, 0))
        pending = None

        def update_count():
            nonlocal pending
            pending = None
            self.word_count.configure(text=word_count_label(editor.get("1.0", "end-1c")))

        def cancel_count(_event):
            nonlocal pending
            if pending is not None:
                editor.after_cancel(pending)
                pending = None

        def on_edit(_event):
            nonlocal pending
            if editor.edit_modified():
                editor.edit_modified(False)
                if pending is None:
                    pending = editor.after(180, update_count)

        editor.edit_modified(False)
        editor.bind("<<Modified>>", on_edit)
        editor.bind("<Destroy>", cancel_count)

    def _initialize_editor_attachments(self, entry):
        snapshot = self.session.snapshot
        identifiers = set(entry.get("attachments", ())) if entry else set()
        self.editor_attachments = [item for item in snapshot.attachments if item.id in identifiers]
        self.saved_editor_attachments = tuple(self.editor_attachments)

    def _render_attachment_panel(self):
        panel = tk.Frame(self.editor_panel, bg=THEME.state_panel)
        panel.pack(fill="x", pady=(0, 8))
        self.attachment_panel = panel
        header = tk.Frame(panel, bg=THEME.state_panel)
        header.pack(fill="x")
        self.attachment_label = tk.Label(
            header, bg=THEME.state_panel, fg=THEME.ink, font=THEME.font_label,
        )
        self.attachment_label.pack(side="left")
        make_button(
            header, "Adicionar imagem…", "secondary", pady=4,
            command=self.add_image_attachment,
        ).pack(side="right")
        make_button(
            header, "Colar imagem", "secondary", pady=4,
            command=self.add_clipboard_image,
        ).pack(side="right", padx=(0, 8))
        self._render_attachment_list_area(panel)
        self.attachment_photo_refs = []
        self._refresh_attachment_list()

    def _render_attachment_list_area(self, panel):
        """Monta a lista rolável, visível apenas quando a nota tem imagens."""
        list_area = tk.Frame(panel, bg=THEME.state_panel)
        self.attachment_list_area = list_area
        self.attachment_canvas = tk.Canvas(
            list_area, height=THEME.layout.attachment_row_height, bg=THEME.state_panel, relief="flat",
            highlightthickness=0,
        )
        scrollbar = tk.Scrollbar(
            list_area, orient="vertical", command=self.attachment_canvas.yview,
        )
        self.attachment_canvas.configure(yscrollcommand=scrollbar.set)
        self.attachment_list = tk.Frame(self.attachment_canvas, bg=THEME.state_panel)
        self.attachment_window = self.attachment_canvas.create_window(
            (0, 0), window=self.attachment_list, anchor="nw",
        )
        self.attachment_list.bind(
            "<Configure>",
            lambda _event: self._fit_attachment_list(),
        )
        self.attachment_canvas.bind(
            "<Configure>",
            lambda event: self.attachment_canvas.itemconfigure(
                self.attachment_window, width=event.width,
            ),
        )
        self.attachment_canvas.pack(side="left", fill="x", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _on_window_resize(self, event):
        """Reajusta a lista de imagens; ignora eventos dos controles internos."""
        if event.widget is self.root:
            self._fit_attachment_list()

    def _fit_attachment_list(self):
        """Mostra as imagens que cabem na altura da janela, sem espaço vazio; sem editor, não faz nada."""
        canvas = getattr(self, "attachment_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        limit = attachment_list_height(self.root.winfo_height())
        canvas.configure(
            scrollregion=canvas.bbox("all"),
            height=min(self.attachment_list.winfo_reqheight(), limit),
        )

    def _refresh_attachment_list(self):
        for child in self.attachment_list.winfo_children():
            child.destroy()
        self.attachment_photo_refs.clear()
        if not self.editor_attachments:
            self.attachment_label.configure(text="Nenhuma imagem", fg=THEME.muted)
            self.attachment_list_area.pack_forget()
            return
        self.attachment_label.configure(text="Clique para ampliar", fg=THEME.ink)
        self.attachment_list_area.pack(fill="x", pady=(4, 0))
        from PIL import Image, ImageTk
        for attachment in self.editor_attachments:
            row = tk.Frame(self.attachment_list, bg=THEME.state_panel)
            row.pack(fill="x", pady=2)
            try:
                thumbnail = thumbnail_for_bytes(attachment.data)
            except ValueError:
                thumbnail = Image.new("RGBA", (48, 48), THEME.field_border)
            thumbnail.thumbnail((48, 48))
            photo = ImageTk.PhotoImage(thumbnail, master=self.root)
            self.attachment_photo_refs.append(photo)
            self._add_thumbnail(row, photo, attachment)
            make_button(
                row, "Renomear", "secondary", pady=3,
                command=lambda item_id=attachment.id: self.rename_image_attachment(item_id),
            ).pack(side="right", padx=(6, 0))
            make_button(
                row, "Remover", "secondary", pady=3,
                command=lambda item_id=attachment.id: self.remove_image_attachment(item_id),
            ).pack(side="right")
            self._add_attachment_caption(row, attachment)

    def _add_attachment_caption(self, row, attachment):
        """Mostra nome e tamanho; encurta só o nome para o tamanho seguir visível."""
        caption = tk.Frame(row, bg=THEME.state_panel)
        caption.pack(side="left", fill="x", expand=True)
        name = tk.Label(
            caption, text=attachment.name, bg=THEME.state_panel, fg=THEME.ink, font=THEME.font_tiny,
        )
        size = tk.Label(
            caption, text=f"· {format_image_size(len(attachment.data))}",
            bg=THEME.state_panel, fg=THEME.muted, font=THEME.font_tiny,
        )
        name.pack(side="left")
        size.pack(side="left")
        measure = font.Font(root=self.root, font=THEME.font_tiny).measure

        def fit(event):
            """Reparte a largura: o tamanho é fixo e o nome usa o restante."""
            padding = name.winfo_reqwidth() - measure(name.cget("text"))
            available = event.width - size.winfo_reqwidth() - padding
            name.configure(text=ellipsize(attachment.name, available, measure))

        caption.bind("<Configure>", fit)

    def _add_thumbnail(self, row, photo, attachment):
        thumbnail = tk.Label(
            row, image=photo, bg=THEME.state_panel, cursor=CLICKABLE_CURSOR, takefocus=True,
            highlightthickness=THEME.layout.highlight_thickness,
            highlightbackground=THEME.state_panel, highlightcolor=THEME.green,
        )
        thumbnail.pack(side="left", padx=(0, 8))
        for event in ("<Button-1>", "<Return>", "<space>"):
            thumbnail.bind(event, lambda _event: self._preview_attachment(attachment))

    def _preview_attachment(self, attachment):
        """Exibe o anexo da edição atual sem salvar ou trocar a nota."""
        if self._attachment_dialog is not None:
            return "break"
        try:
            dialog = ImagePreviewDialog(self.root, attachment.data)
        except ValueError:
            show_alert(self.root, "Imagem indisponível", "Não foi possível exibir a imagem anexada.")
            return "break"
        self._wait_attachment_dialog(dialog)
        return "break"

    def _wait_attachment_dialog(self, dialog):
        """Mantém um modal por vez e encaminha a saída do macOS ao fluxo de rascunhos."""
        previous_focus = self.root.focus_get()
        self._attachment_dialog = dialog
        dialog.window.bind("<Command-q>", self._close_app_shortcut)
        try:
            self.root.wait_window(dialog.window)
        finally:
            self._attachment_dialog = None
            if self.session is not None and previous_focus and previous_focus.winfo_exists():
                previous_focus.focus_set()

    def _dismiss_attachment_dialog(self):
        if self._attachment_dialog is not None:
            self._attachment_dialog.cancel()
            self._attachment_dialog = None

    def add_image_attachment(self):
        """Valida e inclui uma imagem no rascunho, sem persistir antes de Salvar."""
        profile = os.environ.get("CADERNO_UI_TEST_PROFILE")
        initial = Path(profile) if profile else self.session.path.parent
        selected = ask_path(
            self.root, "open", initial, Path(profile) if profile else None,
            "Escolher imagem", (".png", ".jpg", ".jpeg", ".gif", ".webp"),
        )
        if selected is None:
            return
        try:
            loaded = load_image_attachment(selected)
            self._validate_attachment_capacity(loaded.attachment)
        except Exception:
            show_alert(
                self.root, "Imagem não adicionada",
                "Escolha uma imagem PNG, JPEG, GIF ou WebP válida dentro dos limites do cofre.",
            )
            return
        self.editor_attachments.append(loaded.attachment)
        self._refresh_attachment_list()

    def add_clipboard_image(self):
        """Anexa PNG/TIFF copiado após ação explícita pelo botão do editor."""
        try:
            data = read_clipboard_image_data()
        except Exception:
            data = None
        if data is None:
            show_alert(
                self.root, "Imagem não encontrada",
                "Copie uma imagem PNG ou TIFF e tente colá-la novamente.",
            )
            return
        self._attach_clipboard_image(data)

    def rename_image_attachment(self, attachment_id):
        """Renomeia o anexo no rascunho; a mudança persiste ao salvar a nota."""
        attachment = next(
            (item for item in self.editor_attachments if item.id == attachment_id), None,
        )
        if attachment is None:
            return False
        requested_name = ask_text(
            self.root, "Renomear imagem",
            "Informe o novo nome. A extensão será mantida.",
            action_label="Renomear", initial_value=attachment.name,
        )
        if requested_name is None:
            return False
        try:
            renamed = rename_image_attachment(attachment, requested_name)
        except ValueError:
            show_alert(
                self.root, "Nome de imagem inválido",
                "Informe um nome simples de até 255 caracteres e mantenha a extensão do formato da imagem.",
            )
            return False
        if renamed == attachment:
            return False
        self.editor_attachments = [
            renamed if item.id == attachment_id else item for item in self.editor_attachments
        ]
        self._refresh_attachment_list()
        return True

    def _paste_clipboard_image(self, _event=None):
        """Anexa clipboard de imagem; deixa a colagem padrão de texto seguir no Tk."""
        try:
            data = read_clipboard_image_data()
        except Exception:
            return None
        if data is None:
            return None
        return self._attach_clipboard_image(data)

    def _attach_clipboard_image(self, data: bytes):
        """Valida, limita e anexa a imagem copiada somente ao rascunho atual."""
        try:
            loaded = load_clipboard_image(data)
            self._validate_attachment_capacity(loaded.attachment)
        except Exception:
            show_alert(
                self.root, "Imagem não adicionada",
                "A imagem copiada é inválida ou excede os limites do cofre.",
            )
            return "break"
        self.editor_attachments.append(loaded.attachment)
        self._refresh_attachment_list()
        return "break"

    def _validate_attachment_capacity(self, candidate):
        from .vault.codec import MAX_AGGREGATE, MAX_ATTACHMENT
        if len(candidate.data) > MAX_ATTACHMENT:
            raise ValueError("Anexo excede o limite individual")
        entry = self._active_entry()
        replaced = set(entry["attachments"]) if entry else set()
        current = [item for item in self.session.snapshot.attachments if item.id not in replaced]
        current.extend(self.editor_attachments)
        if sum(len(item.data) for item in current) + len(candidate.data) > MAX_AGGREGATE:
            raise ValueError("Limite total de anexos excedido")

    def remove_image_attachment(self, attachment_id):
        """Retira a imagem do rascunho apenas após confirmação. Salvar efetiva a mudança."""
        if self._attachment_dialog is not None:
            return
        if not any(item.id == attachment_id for item in self.editor_attachments):
            return
        dialog = ConfirmationDialog(
            self.root, "Remover imagem", "Tem certeza de que deseja remover a imagem desta nota?",
            "Remover", cancel_by_default=True,
        )
        self._wait_attachment_dialog(dialog)
        if not dialog.result:
            return
        self.editor_attachments = [
            item for item in self.editor_attachments if item.id != attachment_id
        ]
        self._refresh_attachment_list()

    def toggle_body_preview(self):
        """Alterna entre a fonte Markdown e uma visualização local sem ações externas."""
        if self.body_mode == "preview":
            self.body_preview.pack_forget()
            self.preview_scrollbar.pack_forget()
            self.body_editor.pack(side="left", fill="both", expand=True)
            self.body_scrollbar.pack(side="right", fill="y")
            self.body_mode = "edit"
            self.body_mode_button.configure(text="Visualizar")
            self.body_editor.focus_set()
            return
        self._ensure_body_preview()
        show_markdown(self.body_preview, self.body_editor.get("1.0", "end-1c"))
        self.body_editor.pack_forget()
        self.body_scrollbar.pack_forget()
        self.body_preview.pack(side="left", fill="both", expand=True)
        self.preview_scrollbar.pack(side="right", fill="y")
        self.body_mode = "preview"
        self.body_mode_button.configure(text="Editar")
        self.body_preview.focus_set()

    def _ensure_body_preview(self):
        if self.body_preview is not None:
            return
        self.body_preview = tk.Text(
            self.body_content, bg=THEME.panel, fg=THEME.ink,
            font=THEME.font_text, height=8, wrap="word", relief="flat", state="disabled",
            padx=THEME.layout.editor_text_padding[0], pady=THEME.layout.editor_text_padding[1],
            highlightthickness=THEME.layout.highlight_thickness,
            highlightbackground=THEME.field_border,
        )
        self.preview_scrollbar = tk.Scrollbar(
            self.body_content, orient="vertical", command=self.body_preview.yview,
        )
        self.body_preview.configure(yscrollcommand=self.preview_scrollbar.set)
        configure_markdown_tags(self.body_preview)
        self.body_preview.bind("<Command-s>", self._save_shortcut)
        self.body_preview.bind("<Escape>", self._editor_escape_shortcut)

    def _render_editor_actions(self):
        actions = tk.Frame(self.editor_panel, bg=THEME.state_panel)
        actions.pack(side="bottom", fill="x", pady=(12, 0))
        self.editor_actions = actions
        self.delete_entry_button = make_button(
            actions, "Excluir nota", "secondary", pady=8, command=self.delete_entry,
            state="normal" if self.active_entry_id else "disabled",
        )
        self.delete_entry_button.pack(side="left")
        make_button(
            actions, "Salvar  ⌘S", "primary", pady=8, command=self.save_entry,
        ).pack(side="right")
        make_button(
            actions, "Descartar alterações", "secondary", pady=8,
            command=self.discard_editor_changes,
        ).pack(side="right", padx=(0, 8))

    @staticmethod
    def _format_note_dates(entry):
        created = CadernoApp._format_note_date(entry["created_at"])
        updated = CadernoApp._format_note_date(entry["updated_at"])
        return f"Criada em {created}  ·  Modificada em {updated}"

    @staticmethod
    def _format_note_date(timestamp: str) -> str:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        return parsed.astimezone().strftime("%d/%m/%Y às %H:%M")

    def toggle_note_focus(self):
        """Expande ou restaura o editor sem substituir o widget do rascunho."""
        if self.focus_mode:
            self.exit_note_focus()
        else:
            self.enter_note_focus()

    def _new_entry_shortcut(self, _event=None):
        self.new_entry()
        return "break"

    def _focus_body_shortcut(self, _event=None):
        """Abre a edição Markdown se necessário e move o foco para o corpo."""
        if self.session is not None and getattr(self, "body_editor", None) is not None:
            if self.body_mode == "preview":
                self.toggle_body_preview()
            self.body_editor.focus_set()
        return "break"

    def _focus_search_shortcut(self, _event=None):
        """Abre a navegação normal e seleciona o campo de busca para digitação."""
        if self.session is not None:
            if self.focus_mode:
                self.exit_note_focus()
            if self.search_placeholder_visible:
                self._search_focus_in()
            self.search_entry.focus_set()
            self.search_entry.selection_range(0, "end")
        return "break"

    def _collection_switcher_shortcut(self, _event=None):
        """Abre o seletor pesquisável e aplica somente o filtro de coleção."""
        if self.session is None:
            return "break"
        if self.focus_mode:
            self.exit_note_focus()
        collections = [
            (item["id"], item["name"])
            for item in self.session.snapshot.document["collections"]
        ]
        selected = ask_collection_filter(self.root, collections, self.collection_filter_id)
        if selected is not None:
            self.collection_filter_id = selected[1]
            self._update_filter_button()
            self._populate_note_list()
            self._render_collection_list()
        return "break"

    def _toggle_note_focus_shortcut(self, _event=None):
        if self.session is not None and getattr(self, "body_editor", None) is not None:
            self.toggle_note_focus()
        return "break"

    def _letter_mode_shortcut(self, _event=None):
        """Alterna Carta no modo expandido; fora dele, expande já em Carta."""
        if self.session is not None and getattr(self, "body_editor", None) is not None:
            if self.focus_mode:
                self.toggle_letter_mode()
            else:
                self.letter_mode = True
                self.enter_note_focus()
        return "break"

    def _letter_mode_button_text(self):
        label = "Largura ampla" if self.letter_mode else "Modo Carta"
        return f"{label}  {LETTER_MODE_SHORTCUT_LABEL}"

    def enter_note_focus(self):
        """Oculta a navegação e metadados para ampliar a área de escrita."""
        if self.focus_mode:
            return
        hidden = [
            self.sidebar, self.topbar, self.search_area, self.note_list_panel,
            self.title_header, self.title_dates, self.title_entry,
            self.metadata_panel, self.body_label,
        ]
        self._focus_pack_info = {}
        for widget in hidden:
            self._hide_packed_widget(widget, self._focus_restore_anchor(widget))
        self.content_panel.configure(padx=0, pady=0)
        focus_padx, focus_pady = THEME.layout.focus_padding
        self.state_area.configure(padx=focus_padx, pady=focus_pady)
        self._configure_focus_editor_layout(True)
        self._focus_escape_binding = self.root.bind(
            "<Escape>", self._exit_focus_shortcut, add="+",
        )
        self.focus_mode = True
        self.focus_button.configure(text=f"Voltar ao caderno  {NOTE_FOCUS_SHORTCUT_LABEL}")
        self.letter_mode_button.configure(text=self._letter_mode_button_text())
        self.letter_mode_button.pack(side="right", padx=(0, 8))
        self.body_editor.focus_set()

    def _focus_restore_anchor(self, widget):
        anchors = {
            self.sidebar: self.main_panel,
            self.topbar: self.content_panel,
            self.search_area: self.state_area,
            self.note_list_panel: self.editor_panel,
            self.title_header: self.title_dates,
            self.title_dates: self.title_entry,
            self.title_entry: self.metadata_panel,
            self.metadata_panel: self.attachment_panel,
            self.body_label: self.focus_button,
        }
        return anchors[widget]

    def _hide_packed_widget(self, widget, before=None):
        if widget.winfo_manager() != "pack":
            return
        self._focus_pack_info[widget] = widget.pack_info(), before
        widget.pack_forget()

    def exit_note_focus(self):
        """Restaura os painéis ocultos e mantém intacto o rascunho atual."""
        if not self.focus_mode:
            return
        for widget, (options, before) in reversed(tuple(self._focus_pack_info.items())):
            options = {key: value for key, value in options.items() if key != "in"}
            if before is not None:
                options["before"] = before
            widget.pack(**options)
        self._focus_pack_info.clear()
        self.content_panel.configure(
            padx=THEME.layout.main_horizontal_padding,
            pady=THEME.layout.main_vertical_padding,
        )
        self.state_area.configure(
            padx=THEME.layout.state_horizontal_padding,
            pady=THEME.layout.state_vertical_padding,
        )
        self._configure_focus_editor_layout(False)
        self.letter_mode = False
        self.letter_mode_button.pack_forget()
        binding = getattr(self, "_focus_escape_binding", None)
        if binding:
            self.root.unbind("<Escape>", binding)
        self.focus_mode = False
        self.focus_button.configure(text=f"Expandir escrita  {NOTE_FOCUS_SHORTCUT_LABEL}")

    def _configure_focus_editor_layout(self, expanded):
        """Ajusta layout amplo ou Carta preservando o mesmo widget editável."""
        margin = THEME.layout.focus_editor_horizontal_margin if expanded else 0
        self.body_frame.pack_configure(padx=margin)
        letter_mode = expanded and self.letter_mode
        wide_background = THEME.panel if expanded else THEME.state_panel
        self.body_frame.configure(bg=THEME.paper if letter_mode else wide_background)
        self.body_surface.pack_forget()
        if letter_mode:
            self.body_surface.configure(
                bg=THEME.panel, width=THEME.layout.focus_letter_page_width,
                padx=0,
            )
            self.body_surface.pack_propagate(False)
            self.body_surface.pack(fill="y", expand=True)
            self.body_content.configure(
                padx=THEME.layout.focus_letter_page_padding,
                pady=THEME.layout.focus_letter_page_vertical_padding,
            )
        else:
            self.body_surface.configure(bg=THEME.panel, width=1, padx=0)
            self.body_surface.pack_propagate(True)
            self.body_surface.pack(fill="both", expand=True)
            self.body_content.configure(padx=0, pady=0)
        border = 0 if expanded else THEME.layout.highlight_thickness
        self.body_editor.configure(highlightthickness=border)

    def toggle_letter_mode(self):
        """Alterna a página centralizada sem tocar no conteúdo ou na posição do cursor."""
        if not self.focus_mode:
            return
        self.letter_mode = not self.letter_mode
        self._configure_focus_editor_layout(True)
        self.letter_mode_button.configure(
            text=self._letter_mode_button_text(),
        )

    def _toggle_emphasis(self, marker):
        """Alterna ênfase Markdown em uma única ação de desfazer, mantendo a seleção."""
        editor = self.body_editor
        selection = editor.tag_ranges("sel")
        start = end = editor.index("insert")
        if selection:
            first, last = selection
            text = editor.get(first, last)
            if not text.strip():
                return "break"
            start = editor.index(f"{first} + {len(text) - len(text.lstrip())} chars")
            end = editor.index(f"{last} - {len(text) - len(text.rstrip())} chars")

        # Asteriscos duplos são negrito, triplos combinam os dois estilos.
        left = editor.get(f"{start} - 3 chars", start)
        right = editor.get(end, f"{end} + 3 chars")
        depth = min(len(left) - len(left.rstrip("*")), len(right) - len(right.lstrip("*")))
        remove = depth in (len(marker), 3)
        width = len(marker)
        editor.edit_separator()
        editor.configure(autoseparators=False)
        try:
            editor.tag_remove("sel", "1.0", "end")
            if remove:
                editor.delete(end, f"{end} + {width} chars")
                editor.delete(f"{start} - {width} chars", start)
                offset = -width
            else:
                editor.insert(end, marker)
                editor.insert(start, marker)
                offset = width
            first = editor.index(f"{start} {offset:+d} chars")
            last = editor.index(f"{end} {offset:+d} chars")
            if selection:
                editor.tag_add("sel", first, last)
            editor.mark_set("insert", last)
            editor.see("insert")
        finally:
            editor.configure(autoseparators=True)
            editor.edit_separator()
        return "break"

    def _insert_note_newline(self, _event=None):
        """Insere uma quebra de linha ao receber Enter do teclado numérico."""
        self.body_editor.insert("insert", "\n")
        return "break"

    def _exit_focus_shortcut(self, _event=None):
        self.exit_note_focus()
        return "break"

    @staticmethod
    def _collection_options(document):
        """Monta opções selecionáveis com rótulos únicos para cada coleção."""
        collections = document["collections"]
        if not collections:
            return [(None, "Geral")]
        counts = {}
        for item in collections:
            counts[item["name"]] = counts.get(item["name"], 0) + 1
        options = []
        occurrences = {}
        used_labels = set()
        for item in collections:
            label = item["name"]
            if counts[label] > 1:
                occurrences[label] = occurrences.get(label, 0) + 1
                label = f"{label} · {occurrences[label]}"
            base_label = label
            suffix = 2
            while label in used_labels:
                label = f"{base_label} ({suffix})"
                suffix += 1
            used_labels.add(label)
            options.append((item["id"], label))
        return options

    def _select_list_entry(self, _event=None):
        if self.session is None or self.note_list is None:
            return
        selection = self.note_list.curselection()
        if selection and selection[0] < len(self.note_entry_ids):
            self.select_entry(self.note_entry_ids[selection[0]])

    def _save_shortcut(self, _event=None):
        self.save_entry()
        return "break"

    def _editor_escape_shortcut(self, _event=None):
        """Consome Escape uma vez por evento, inclusive na prévia Markdown."""
        if self.focus_mode:
            return self._exit_focus_shortcut()
        self._confirm_pending_changes()
        return "break"

    def select_entry(self, entry_id):
        """Troca de nota após resolver rascunho; seleção repetida preserva o editor."""
        if self.session is None or entry_id == self.active_entry_id:
            return
        current_id = self.active_entry_id
        if not self._confirm_pending_changes():
            self.note_list.selection_clear(0, "end")
            if current_id in self.note_entry_ids:
                self.note_list.selection_set(self.note_entry_ids.index(current_id))
            return
        self.active_entry_id = entry_id
        self.refresh_notes()

    def new_entry(self, collection_id=None):
        if self.session is None or not self._confirm_pending_changes():
            return
        self.new_entry_collection_id = collection_id or self._editor_metadata()[0]
        self.active_entry_id = None
        self.refresh_notes()
        if not self.focus_mode:
            self.title_entry.focus_set()

    def _editor_values(self):
        return self.title_entry.get(), self.body_editor.get("1.0", "end-1c")

    def _has_pending_changes(self):
        if self.session is None:
            return False
        if any(getattr(self, name, None) is None for name in ("title_entry", "body_editor")):
            return False
        widgets = [self.title_entry, self.body_editor]
        if self.editor_metadata_ready:
            if getattr(self, "tags_entry", None) is None:
                return False
            widgets.append(self.tags_entry)
        for widget in widgets:
            if hasattr(widget, "winfo_exists"):
                try:
                    if not widget.winfo_exists():
                        return False
                except tk.TclError:
                    return False
        content_changed = self._editor_values() != (self.saved_title, self.saved_body)
        metadata_changed = self.editor_metadata_ready and (
            self._editor_metadata() != (self.saved_collection_id, self.saved_tags)
            or self.favorite_choice != self.saved_favorite
        )
        attachments_changed = tuple(getattr(self, "editor_attachments", ())) != tuple(
            getattr(self, "saved_editor_attachments", ()),
        )
        return content_changed or metadata_changed or attachments_changed

    def _confirm_pending_changes(self):
        """Resolve o rascunho uma vez; eventos reentrantes não abrem outro modal."""
        self._dismiss_attachment_dialog()
        if getattr(self, "_pending_confirmation", False):
            return False
        if not self._has_pending_changes():
            return True
        self._pending_confirmation = True
        try:
            choice = ask_unsaved_changes(self.root)
        finally:
            self._pending_confirmation = False
        if choice == "save":
            return self.save_entry()
        if choice == "discard":
            self.discard_editor_changes()
            return True
        return False

    def discard_editor_changes(self):
        """Restaura o último conteúdo persistido ou limpa o rascunho novo."""
        self.refresh_notes()

    def delete_entry(self):
        """Exclui nota e anexos após resolver rascunho e confirmar a ação."""
        entry = self._active_entry()
        if entry is None or not self._confirm_pending_changes():
            return False
        entry = self._active_entry()
        if entry is None or not ask_confirmation(
            self.root, "Excluir nota",
            f'Excluir “{entry["title"]}” e seus anexos desta base? O Caderno não poderá desfazer a ação.',
            "Excluir nota",
        ):
            return False
        snapshot = self.session.snapshot
        document = snapshot.document
        document["entries"] = [item for item in document["entries"] if item["id"] != entry["id"]]
        removed_ids = set(entry["attachments"])
        document["attachments"] = [item for item in document["attachments"] if item["id"] not in removed_ids]
        attachments = tuple(item for item in snapshot.attachments if item.id not in removed_ids)
        try:
            self.session.save(VaultSnapshot(document, attachments))
        except CapacityExceededError as error:
            self._show_capacity_alert(error)
            return False
        except DurabilityUncertainError:
            self._finish_entry_deletion()
            show_alert(self.root, "Gravação incerta", "A exclusão está visível no arquivo, mas a confirmação de durabilidade falhou. Confira a base antes de fechar o aplicativo.")
            return False
        except Exception:
            show_alert(
                self.root, "Não foi possível confirmar a exclusão",
                "A base pode ter mudado ou estar indisponível. Reabra e confira antes de tentar novamente.",
            )
            return False
        self._finish_entry_deletion()
        return True

    def _finish_entry_deletion(self):
        """Limpa o editor excluído e seleciona a próxima nota visível, se houver."""
        entries = self._matching_entries()
        self.active_entry_id = entries[0]["id"] if entries else None
        self.refresh_notes()

    def save_entry(self):
        """Valida e persiste o editor como um novo snapshot, mantendo o rascunho em erro."""
        if self.session is None:
            return False
        if self.active_entry_id is not None and not self._has_pending_changes():
            return True
        title, body = self._editor_values()
        title = title.strip()
        if not title:
            show_alert(self.root, "Título necessário", "Dê um título à nota antes de salvar.")
            self._focus_editor_field(self.title_entry)
            return False
        collection_id, tags = self._editor_metadata()
        if any(len(tag) > 256 for tag in tags):
            show_alert(self.root, "Hashtag inválida", "Cada hashtag pode ter até 256 caracteres.")
            self._focus_editor_field(self.tags_entry)
            return False
        snapshot = self.session.snapshot
        document = snapshot.document
        entry = self._updated_entry(
            document, title, body, collection_id, tags, self.favorite_choice,
        )
        updated_snapshot = self._snapshot_with_editor_attachments(snapshot, document, entry)
        try:
            self.session.save(updated_snapshot)
        except CapacityExceededError as error:
            self._show_capacity_alert(error)
            return False
        except DurabilityUncertainError:
            self._mark_entry_saved(entry, title, body)
            show_alert(
                self.root,
                "Gravação incerta",
                "A alteração está visível no arquivo, mas a confirmação de durabilidade falhou. "
                "Não repita a edição; confira a base antes de fechar o aplicativo.",
            )
            return False
        except Exception:
            show_alert(
                self.root,
                "Não foi possível salvar",
                "O rascunho continua no editor. A base pode ter mudado ou estar indisponível.",
            )
            return False
        self._mark_entry_saved(entry, title, body)
        return True

    def _show_capacity_alert(self, error: CapacityExceededError):
        """Explica o orçamento excedido sem alterar o editor nem oferecer sobrescrita."""
        if error.reason == "content":
            budget = f" de {error.limit_bytes / 1_000_000:g} MB" if error.limit_bytes is not None else ""
            message = f"O caderno ultrapassa o limite{budget} de textos e imagens. "
            message += "Reduza os textos ou remova imagens e tente salvar novamente."
        elif error.reason == "structure":
            message = (
                "A organização interna do caderno excede seu limite adicional. "
                "Esse limite é separado do orçamento de textos e imagens. "
                "Reduza metadados ou simplifique os textos e tente novamente."
            )
        elif error.reason == "attachment":
            message = "As imagens são grandes demais. Remova imagens ou use arquivos menores."
        elif error.reason == "items":
            message = (
                "O caderno atingiu a quantidade máxima de itens internos. "
                "Notas, etiquetas e imagens contam juntas nesse limite, separado dos 100 MB. "
                "Remova etiquetas ou imagens, ou continue em outra base."
            )
        else:
            message = "O tamanho total do caderno excede o limite permitido. Reduza seu conteúdo."
        if error.actual_bytes is not None and error.limit_bytes is not None:
            actual = f"{error.actual_bytes:,}".replace(",", " ")
            limit = f"{error.limit_bytes:,}".replace(",", " ")
            message += f"\n\nTamanho proposto neste limite: {actual} bytes. Limite: {limit} bytes."
        message += "\n\nEsta tentativa não alterou o arquivo. O conteúdo do editor foi mantido."
        show_alert(self.root, "Limite do caderno excedido", message)

    def _snapshot_with_editor_attachments(self, snapshot, document, entry):
        """Substitui os anexos desta nota sem tocar os das demais notas."""
        attachments = tuple(getattr(self, "editor_attachments", ()))
        previous_ids = set(
            next((item["attachments"] for item in snapshot.document["entries"]
                  if item["id"] == entry["id"]), ())
        )
        entry["attachments"] = [item.id for item in attachments]
        document["attachments"] = [
            item for item in document["attachments"] if item["id"] not in previous_ids
        ]
        document["attachments"].extend({
            "id": item.id, "entry_id": entry["id"],
            "filename": item.name, "media_type": item.media_type,
        } for item in attachments)
        retained = tuple(item for item in snapshot.attachments if item.id not in previous_ids)
        return VaultSnapshot(document, (*retained, *attachments))

    def _focus_editor_field(self, widget):
        """Sai do modo expandido antes de mover o foco para um campo oculto."""
        if self.focus_mode:
            self.exit_note_focus()
        widget.focus_set()

    def _updated_entry(self, document, title: str, body: str, collection_id, tags: list[str],
                       favorite: bool):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        if self.active_entry_id is None:
            collection_id = collection_id or self._default_collection(document)
            entry = {
                "id": str(uuid4()), "title": title, "body_markdown": body,
                "collection_id": collection_id, "tags": tags, "created_at": now,
                "updated_at": now, "published_at": None, "favorite": favorite, "attachments": [],
            }
            document["entries"].append(entry)
            return entry
        entry = next(item for item in document["entries"] if item["id"] == self.active_entry_id)
        entry["title"] = title
        entry["body_markdown"] = body
        entry["collection_id"] = collection_id or self._default_collection(document)
        entry["tags"] = tags
        entry["favorite"] = favorite
        entry["attachments"] = [item.id for item in getattr(self, "editor_attachments", ())]
        entry["updated_at"] = now
        return entry

    @staticmethod
    def _default_collection(document):
        if document["collections"]:
            return document["collections"][0]["id"]
        collection_id = str(uuid4())
        document["collections"].append({"id": collection_id, "name": "Geral"})
        return collection_id

    def _mark_entry_saved(self, entry, title: str, body: str):
        self.active_entry_id = entry["id"]
        self.saved_title, self.saved_body = title, body
        self.saved_collection_id = entry["collection_id"]
        self.saved_tags = list(entry["tags"])
        self.saved_favorite = bool(entry["favorite"])
        self.saved_editor_attachments = tuple(getattr(self, "editor_attachments", ()))
        self.favorite_choice = self.saved_favorite
        favorite_button = getattr(self, "favorite_button", None)
        if favorite_button is not None:
            favorite_button.configure(text=self._favorite_button_text())
        self._sync_saved_editor(entry)

    def _sync_saved_editor(self, entry):
        """Reflete a nota salva sem recriar widgets.

        Corpo, cursor, rolagem, desfazer, prévia e modos de escrita ficam intactos.
        """
        self._replace_field_text(self.title_entry, entry["title"])
        self._replace_field_text(self.tags_entry, self._tags_text(entry["tags"]))
        self.title_dates.configure(text=self._format_note_dates(entry))
        _set_button_state(self.delete_entry_button, "normal")
        # Salvar em uma base sem coleções cria "Geral"; as opções precisam acompanhar.
        self._load_collection_options(entry["collection_id"])
        self.collection_selector.configure(text=self.collection_choice.get())
        self._render_collection_list()
        self._populate_note_list()

    @staticmethod
    def _replace_field_text(field, text: str):
        """Troca o texto apenas se a normalização o mudou, preservando o cursor."""
        if field.get() != text:
            field.delete(0, "end")
            field.insert(0, text)

    @staticmethod
    def _tags_text(tags) -> str:
        return ", ".join(f"#{tag}" for tag in tags)

    def render_state(self, title: str, description: str, *actions, note=None):
        """Mostra um estado sem editor: texto, ações lado a lado e nota opcional."""
        for child in self.state_area.winfo_children():
            child.destroy()
        panel = tk.Frame(self.state_area, bg=THEME.state_panel)
        panel.pack(expand=True)
        tk.Label(
            panel, text=title, bg=THEME.state_panel,
            fg=THEME.state_title, font=THEME.font_heading,
        ).pack()
        tk.Label(
            panel, text=description, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_label, wraplength=THEME.layout.state_description_wrap,
        ).pack(pady=THEME.layout.state_description_padding)
        row = tk.Frame(panel, bg=THEME.state_panel)
        row.pack()
        for column, (label, callback, variant) in enumerate(actions):
            row.columnconfigure(column, weight=1, uniform="acoes")
            make_button(
                row, label, variant,
                pady=THEME.layout.button_vertical_padding, command=callback,
            ).grid(row=0, column=column, sticky="ew", padx=THEME.layout.state_action_padding)
        if note is not None:
            self._render_state_note(panel, *note)

    @staticmethod
    def _render_state_note(parent, heading: str, text: str):
        """Explica abaixo das ações, com menos destaque, o que o usuário vai encontrar."""
        tk.Label(
            parent, text=heading, bg=THEME.state_panel, fg=THEME.state_title,
            font=THEME.font_label + ("bold",),
        ).pack(pady=THEME.layout.state_note_padding)
        tk.Label(
            parent, text=text, bg=THEME.state_panel, fg=THEME.muted,
            font=THEME.font_label, justify="center",
            wraplength=THEME.layout.state_description_wrap,
        ).pack()

    def close_vault(self):
        """Fecha a sessão e descarta as referências mantidas pela interface."""
        if not self._confirm_pending_changes():
            return False
        self._release_session_references()
        self.show_locked()
        return True

    def export_backup(self):
        """Exporta backup cifrado após resolver qualquer rascunho em edição."""
        if self.session is None or not self._confirm_pending_changes():
            return False
        source_session = self.session
        destination = self._choose_backup_path(
            "save", "Exportar backup criptografado", source_session.path.parent,
        )
        if destination is None:
            return False
        try:
            source_session.export_backup(destination)
        except DurabilityUncertainError:
            show_alert(
                self.root, "Cópia com gravação incerta",
                f"O arquivo pode estar visível em {destination}. Confira-o abrindo a cópia antes de confiar nela.",
            )
            return False
        except Exception:
            show_alert(
                self.root, "Não foi possível exportar o backup",
                "A base pode ter mudado, o destino pode existir ou o local pode estar indisponível. Nenhum arquivo foi sobrescrito.",
            )
            return False
        show_alert(self.root, "Backup exportado", f"A cópia criptografada foi criada em {destination}.")
        return True

    def restore_backup(self):
        """Restaura backup autenticado para arquivo novo e ativa a cópia resultante."""
        if self.session is None or not self._confirm_pending_changes():
            return False
        backup = self._choose_backup_path("open", "Escolher backup para restaurar")
        if backup is None:
            return False
        destination = self._choose_backup_path(
            "save", "Restaurar como nova base", backup.parent,
        )
        if destination is None or not self._confirm_restore_destination(destination):
            return False
        password = ask_password(
            self.root, "Senha do backup",
            "Digite a senha que protege esta cópia. Ela pode ser diferente da senha da base atual.",
            "Restaurar cópia",
        )
        if password is None:
            return False
        try:
            restored = restore_vault_backup(backup, destination, password)
        except DurabilityUncertainError:
            show_alert(
                self.root, "Restauração com gravação incerta",
                f"O arquivo pode estar visível em {destination}. A base atual continua aberta; tente abrir a cópia para validá-la.",
            )
            return False
        except Exception:
            show_alert(
                self.root, "Não foi possível restaurar o backup",
                "A senha pode estar incorreta ou a cópia pode estar inválida, alterada ou indisponível. A base atual continua aberta.",
            )
            return False
        self._activate(restored)
        self._remember_path(destination)
        return True

    def change_password(self):
        """Troca a senha da base aberta, após resolver o rascunho, sem fechar a nota."""
        if self.session is None or not self._confirm_pending_changes():
            return False
        if not ask_password_change(self.root, self._try_password_change):
            return False
        show_alert(
            self.root, "Senha alterada",
            "Use a nova senha na próxima vez que abrir esta base. Exporte um backup novo: "
            "os anteriores continuam com a senha antiga.",
        )
        return True

    def _try_password_change(self, current: str, new: str) -> str | None:
        """Devolve None se a nova senha já vale ou o motivo da recusa."""
        try:
            self.session.change_password(current, new)
        except AuthenticationError:
            return "A senha atual está incorreta. Nada foi alterado."
        except DurabilityUncertainError:
            show_alert(
                self.root, "Senha alterada com gravação incerta",
                "A nova senha já vale, mas o macOS não confirmou a gravação no disco. "
                "Mantenha a base aberta e exporte um backup agora.",
            )
        except ValueError:
            return "A nova senha é longa demais ou inválida. Nada foi alterado."
        except Exception:
            return ("Não foi possível concluir a troca. A senha anterior continua valendo; "
                    "se ela não abrir a base, use a nova.")
        return None

    def _choose_backup_path(self, mode, purpose, reference_path=None):
        profile = os.environ.get("CADERNO_UI_TEST_PROFILE")
        initialdir = Path(profile) if profile else Path(reference_path or self.session.path).parent
        selected = ask_path(
            self.root, mode, initialdir, Path(profile) if profile else None, purpose=purpose,
        )
        if selected is not None and not self._path_allowed_in_test_profile(selected):
            show_alert(self.root, "Arquivo fora da pasta de teste", "Use somente arquivos dentro do perfil sintético indicado no Terminal.")
            return None
        return selected

    def _confirm_restore_destination(self, destination):
        return ask_confirmation(
            self.root, "Restaurar como nova base",
            f"A base atual continuará no arquivo original. Será criada uma cópia em {destination}, e o Caderno passará a usar essa cópia. Nenhum arquivo será sobrescrito.",
            "Restaurar cópia",
        )

    def close_app(self):
        """Fecha somente após resolver o rascunho, sem duplicar pedidos reentrantes."""
        if getattr(self, "_closing", False):
            return False
        self._closing = True
        try:
            if not self.close_vault():
                return False
            self.root.destroy()
            return True
        finally:
            self._closing = False

    def restore_last_vault(self):
        path = load_last_vault()
        if path is None:
            return
        home = container_home()
        if home is not None:
            if not sandbox_allowed_path(path, home):
                return
            if not path.is_relative_to(default_vault_directory(home)):
                profile = os.environ.get("CADERNO_UI_TEST_PROFILE")
                if not self._path_allowed_in_test_profile(path):
                    return
                folder = _authorize_sandbox_folder(self.root, path.parent, home, Path(profile) if profile else None)
                if folder != path.parent:
                    return
        try:
            located = path.is_file()
        except OSError:
            located = False
        if not located:
            show_alert(
                self.root,
                "Base não localizada", "A última base usada não foi encontrada. Escolha uma base ou crie outra.",
            )
            return
        self.unlock(path)


def build_app(root: tk.Tk) -> None:
    CadernoApp(root)


def configure_fonts() -> None:
    for name, specification in (
        ("TkDefaultFont", THEME.font_body),
        ("TkTextFont", THEME.font_text),
        ("TkFixedFont", THEME.font_fixed),
    ):
        font.nametofont(name).configure(family=specification[0], size=specification[1])


def build_sidebar(parent: tk.Widget, app: CadernoApp) -> None:
    sidebar = tk.Frame(
        parent, bg=THEME.sidebar, width=THEME.layout.sidebar_width,
        padx=THEME.layout.sidebar_padding_x, pady=THEME.layout.sidebar_padding_y,
    )
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)
    app.sidebar = sidebar

    build_brand(sidebar)
    app.new_entry_button = make_button(
        sidebar, NEW_ENTRY_LABEL, "primary", pady=11, command=app.new_entry, state="disabled",
    )
    app.new_entry_button.pack(fill="x", pady=(0, 20))
    # Os controles da base reservam espaço antes: muitas coleções não podem escondê-los.
    build_sidebar_status(sidebar, app)
    build_collections(sidebar, app)


def build_brand(parent: tk.Widget) -> None:
    """Exibe o mesmo ícone usado no bundle macOS e conserva a imagem no widget."""
    from PIL import Image, ImageTk

    brand = tk.Frame(parent, bg=THEME.sidebar)
    brand.pack(fill="x", pady=(0, 26))
    size = THEME.layout.brand_icon_size
    with Image.open(APP_ICON_PATH) as source:
        photo = ImageTk.PhotoImage(source.resize((size, size), Image.Resampling.LANCZOS), master=brand)
    logo = tk.Label(brand, image=photo, bg=THEME.sidebar, borderwidth=0, highlightthickness=0)
    logo.image = photo
    logo.pack(side="left")
    text = tk.Frame(brand, bg=THEME.sidebar)
    text.pack(side="left", padx=10)
    tk.Label(
        text, text="Caderno", bg=THEME.sidebar, fg=THEME.ink, font=THEME.font_brand_name
    ).pack(anchor="w")
    tk.Label(
        text,
        text="de pensamentos",
        bg=THEME.sidebar,
        fg=THEME.muted,
        font=THEME.font_brand_subtitle,
    ).pack(anchor="w")


def build_collections(parent: tk.Widget, app: CadernoApp) -> None:
    heading = tk.Frame(parent, bg=THEME.sidebar)
    heading.pack(fill="x", pady=(4, 8))
    tk.Label(
        heading, text="Coleções", bg=THEME.sidebar, fg=THEME.ink, font=THEME.font_section,
    ).pack(side="left", padx=10)
    tk.Label(
        heading, text="⌘K", bg=THEME.sidebar, fg=THEME.muted, font=THEME.font_tiny,
    ).pack(side="left")
    app.collection_add_button = make_button(
        heading, "+", "secondary", pady=0, command=app.add_collection, state="disabled",
    )
    app.collection_add_button.configure(font=THEME.font_collection_add, width=1, padx=4)
    app.collection_add_button.pack(side="right", padx=10)
    app.collection_items = tk.Frame(parent, bg=THEME.sidebar)
    app.collection_items.pack(fill="x")


def build_sidebar_status(parent: tk.Widget, app: CadernoApp) -> None:
    status = tk.Frame(parent, bg=THEME.sidebar)
    status.pack(side="bottom", fill="x")
    tk.Frame(status, bg=THEME.line, height=1).pack(fill="x", pady=(0, 12))
    app.status = tk.Label(
        status,
        text="●  Nenhuma base aberta",
        bg=THEME.sidebar,
        anchor="w",
        font=THEME.font_label + ("bold",),
    )
    app.status.pack(fill="x", padx=9)
    app.status_detail = tk.Label(
        status,
        text="Escolha ou crie uma base para começar",
        bg=THEME.sidebar,
        fg=THEME.muted,
        anchor="w",
        font=THEME.font_tiny,
        wraplength=200,
    )
    app.status_detail.pack(fill="x", padx=9, pady=(5, 10))
    app.backup_button = make_button(
        status, "Exportar backup…", "secondary", pady=7,
        command=app.export_backup, state="disabled",
    )
    app.restore_backup_button = make_button(
        status, "Restaurar backup…", "secondary", pady=7,
        command=app.restore_backup, state="disabled",
    )
    app.change_password_button = make_button(
        status, "Alterar senha…", "secondary", pady=7,
        command=app.change_password, state="disabled",
    )
    app.close_button = make_button(
        status, "Fechar base", "secondary", pady=7, command=app.close_vault,
    )


def build_main_panel(parent: tk.Widget, app: CadernoApp) -> None:
    main = tk.Frame(parent, bg=THEME.paper)
    main.pack(side="left", fill="both", expand=True)
    app.main_panel = main
    app.topbar = build_topbar(main, app)
    build_library(main, app)


def build_topbar(parent: tk.Widget, app: CadernoApp) -> tk.Frame:
    topbar = tk.Frame(
        parent,
        bg=THEME.paper,
        padx=THEME.layout.main_horizontal_padding,
        pady=THEME.layout.topbar_vertical_padding,
        highlightbackground=THEME.line,
        highlightthickness=THEME.layout.highlight_thickness,
    )
    topbar.pack(fill="x")
    app.version_link = make_text_link(topbar, f"Versão {APP_VERSION}", app.show_release_notes)
    app.version_link.pack(side="right")
    return topbar


def make_text_link(parent: tk.Widget, label: str, command) -> tk.Label:
    """Cria um texto discreto clicável, também alcançável por Tab e acionado por Enter ou Espaço."""
    link = tk.Label(
        parent, text=label, bg=THEME.paper, fg=THEME.sage, font=THEME.font_label,
        cursor=CLICKABLE_CURSOR, takefocus=True, padx=4, pady=0,
        highlightthickness=THEME.layout.highlight_thickness,
        highlightbackground=THEME.paper, highlightcolor=THEME.green,
    )

    def activate(_event):
        command()
        return "break"

    for sequence in ("<Button-1>", "<Return>", "<space>"):
        link.bind(sequence, activate)
    link.bind("<Enter>", lambda _event: link.configure(
        fg=THEME.green, font=(*THEME.font_label, "underline")))
    link.bind("<Leave>", lambda _event: link.configure(fg=THEME.sage, font=THEME.font_label))
    return link


def build_library(parent: tk.Widget, app: CadernoApp) -> None:
    content = tk.Frame(
        parent, bg=THEME.paper, padx=THEME.layout.main_horizontal_padding,
        pady=THEME.layout.main_vertical_padding,
    )
    content.pack(fill="both", expand=True)
    app.content_panel = content
    app.welcome_area = tk.Frame(content, bg=THEME.paper)
    app.welcome_area.pack(fill="x")
    build_welcome(app.welcome_area)
    app.search_area = tk.Frame(content, bg=THEME.paper)
    app.search_area.pack(fill="x")
    build_search(app.search_area, app)
    build_empty_state(content, app)


def build_welcome(parent: tk.Widget) -> None:
    tk.Label(
        parent, text="Seu arquivo pessoal", bg=THEME.paper, fg=THEME.green, font=THEME.font_section,
    ).pack(anchor="w")
    tk.Label(
        parent,
        text="Um lugar para suas ideias.",
        bg=THEME.paper,
        fg=THEME.welcome_title,
        font=THEME.font_title,
    ).pack(anchor="w", pady=THEME.layout.welcome_title_padding)
    tk.Label(
        parent,
        text="Registre o que você aprende. Encontre conexões com o tempo.",
        bg=THEME.paper,
        fg=THEME.muted,
        font=THEME.font_body,
    ).pack(anchor="w")


def build_search(parent: tk.Widget, app: CadernoApp) -> None:
    row = tk.Frame(parent, bg=THEME.paper)
    row.pack(fill="x", pady=(0, THEME.layout.search_bottom_padding))
    app.search_placeholder = "⌕   Buscar notas…  ⌘F"
    app.search_placeholder_visible = True
    app.search_query = ""
    app.search_entry = tk.Entry(
        row,
        relief="flat",
        bg=THEME.panel,
        fg=THEME.muted,
        insertbackground=THEME.green,
        highlightbackground=THEME.field_border,
        highlightcolor=THEME.green,
        highlightthickness=THEME.layout.highlight_thickness,
        font=THEME.font_body,
    )
    app.search_entry.insert(0, app.search_placeholder)
    app.search_entry.bind("<FocusIn>", app._search_focus_in)
    app.search_entry.bind("<FocusOut>", app._search_focus_out)
    app.search_entry.bind("<KeyRelease>", app._search_key_release)
    app.search_entry.bind("<Escape>", app._search_escape)
    app.search_entry.pack(
        side="left", fill="x", expand=True, ipady=THEME.layout.search_vertical_padding,
        padx=(0, THEME.layout.search_gap),
    )
    app.filter_button = make_button(
        row, "Filtrar ▾", "secondary", pady=9,
        command=app.choose_filters, state="disabled",
    )
    app.sort_button = make_button(
        row, app._sort_button_text(), "secondary", pady=9,
        command=app.choose_sort, state="disabled",
    )
    app.calendar_button = make_button(
        row, "Calendário ▾", "secondary", pady=9,
        command=app.choose_calendar, state="disabled",
    )
    app.sort_button.pack(side="right", padx=(8, 0))
    app.calendar_button.pack(side="right", padx=(8, 0))
    app.filter_button.pack(side="right", padx=(8, 0))


def build_empty_state(parent: tk.Widget, app: CadernoApp) -> None:
    box = tk.Frame(
        parent,
        bg=THEME.state_panel,
        highlightbackground=THEME.empty_state_border,
        highlightthickness=THEME.layout.highlight_thickness,
        padx=THEME.layout.state_horizontal_padding,
        pady=THEME.layout.state_vertical_padding,
    )
    box.pack(fill="both", expand=True)
    app.state_area = box


def configure_markdown_tags(widget: tk.Text) -> None:
    """Define a aparência dos estilos produzidos por `render_markdown`."""
    styles = {
        "bold": {"font": (*THEME.font_text[:2], "bold")},
        "italic": {"font": (*THEME.font_text[:2], "italic")},
        "bold_italic": {"font": (*THEME.font_text[:2], "bold italic")},
        "strike": {"overstrike": True},
        "code": {"font": THEME.font_fixed, "background": "#e9ece7"},
        "link": {"foreground": THEME.green, "underline": True},
        "quote": {"foreground": THEME.muted, "lmargin1": 16, "lmargin2": 16},
        "list": {"foreground": THEME.green},
        "rule": {"foreground": THEME.muted},
        "notice": {"foreground": THEME.muted, "font": THEME.font_label},
    }
    for level in range(1, 7):
        styles[f"heading{level}"] = {"font": (*THEME.font_heading[:2], "bold")}
    for name, options in styles.items():
        widget.tag_configure(name, **options)


def show_markdown(widget: tk.Text, source: str) -> None:
    """Substitui o conteúdo por Markdown formatado e deixa o campo somente leitura."""
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    for segment in render_markdown(source):
        start = widget.index("end-1c")
        widget.insert("end", segment.text)
        end = widget.index("end-1c")
        for style in segment.styles:
            widget.tag_add(style, start, end)
        if "bold" in segment.styles and "italic" in segment.styles:
            widget.tag_add("bold_italic", start, end)
    widget.configure(state="disabled")


def make_button(
    parent: tk.Widget, label: str, variant: ButtonVariant, pady: int,
    command=None, state="normal",
) -> tk.Button:
    styles = {
        "primary": THEME.primary_button,
        "secondary": THEME.secondary_button,
    }
    try:
        enabled_style = styles[variant]
    except KeyError as error:
        raise ValueError(f"Variante de botão desconhecida: {variant}") from error
    style = THEME.disabled_button if state == "disabled" else enabled_style
    button = tk.Button(
        parent,
        text=label,
        bg=style.background,
        fg=style.foreground,
        activebackground=style.active_background,
        activeforeground=style.active_foreground,
        disabledforeground=style.foreground,
        highlightbackground=style.background,
        highlightcolor=style.focus,
        highlightthickness=THEME.layout.highlight_thickness,
        relief="flat",
        borderwidth=0,
        padx=THEME.layout.button_horizontal_padding,
        pady=pady,
        font=THEME.font_button,
        cursor=CLICKABLE_CURSOR if state != "disabled" else "arrow",
        command=command,
        state=state,
    )
    _bind_button_hover(button, style.background, enabled_style.active_background)
    return button


def _set_button_state(button: tk.Button, state: str) -> None:
    """Mantém cursor e estado visual sincronizados ao habilitar um botão."""
    button.configure(
        state=state,
        cursor=CLICKABLE_CURSOR if state == "normal" else "arrow",
        fg=THEME.ink if state == "normal" else THEME.muted,
    )


def _bind_button_hover(button, background, hover):
    """Realça o botão e os rótulos do calendário juntos, inclusive no Tk Aqua."""
    def paint(color):
        button.configure(bg=color, highlightbackground=color)
        for line in button.winfo_children():
            line.configure(bg=color)
            for label in line.winfo_children():
                label.configure(bg=color)

    def enter(_event):
        if button.cget("state") != "disabled":
            paint(hover)

    def leave(event):
        # O Tk envia Leave também ao entrar nos rótulos internos do dia.
        inside = 0 <= event.x < button.winfo_width() and 0 <= event.y < button.winfo_height()
        if inside and button.winfo_children():
            return
        paint(background)

    button.bind("<Enter>", enter)
    button.bind("<Leave>", leave)
