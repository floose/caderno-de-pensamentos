"""Exercita o fluxo da UI Tk real no runtime PyInstaller."""

from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import traceback

from caderno import ui
from caderno.vault import VaultSnapshot, create_vault, open_vault


def _run_ui_flow(profile: Path) -> None:
    """Cria, salva, fecha e reabre um cofre sintético pelos callbacks da UI."""
    os.environ["CADERNO_CONFIG_DIR"] = str(profile / "config")
    os.environ["CADERNO_UI_TEST_PROFILE"] = str(profile)
    vault_path = profile / "synthetic-ui.cpv"
    ui.ask_path = _path_dialog_choice(profile)
    ui.ask_password = lambda *_args: "synthetic-package-ui-password"
    _mark_smoke_progress("criando janela Tk")
    root = tk.Tk()
    _mark_smoke_progress("janela Tk criada")
    root.withdraw()
    app = ui.CadernoApp(root)
    root.deiconify()
    root.update()
    assert root.minsize()[0] >= 1000
    try:
        section = app.welcome_area.winfo_children()[0]
        assert section.cget("text") == "Seu arquivo pessoal"
        assert section.cget("fg") == ui.THEME.green
        assert root.tk.splitlist(section.cget("font")) == tuple(map(str, ui.THEME.font_section))
        _exercise_locked_entry(app)
        _run_smoke_stage("ícone e barra lateral", lambda: _exercise_sidebar_brand(app))
        _run_smoke_stage("novidades da versão", lambda: _exercise_release_notes(app))
        _run_smoke_stage("cancelar seletor", lambda: _exercise_path_dialog_cancel(root, profile))
        _run_smoke_stage("criar cofre", lambda: _create_empty_vault(app, vault_path))
        _run_smoke_stage("salvar nota", lambda: _save_synthetic_note(app))
        _run_smoke_stage("anexar imagem", lambda: _exercise_image_attachments(app, profile))
        _run_smoke_stage("visualizar Markdown", lambda: _exercise_markdown_preview(app))
        _run_smoke_stage("modo de foco", lambda: _exercise_note_focus(app))
        _run_smoke_stage("busca e filtros", lambda: _exercise_search_and_filters(app))
        _run_smoke_stage("calendário", lambda: _exercise_calendar(app))
        _run_smoke_stage("coleção duplicada", lambda: _reject_duplicate_collection(app))
        _run_smoke_stage("fechar com rascunho", lambda: _exercise_focus_close(app))
        app.unlock(vault_path)
        _run_smoke_stage("alterar senha", lambda: _exercise_password_change(app, vault_path))
        _exercise_backup_buttons(app, vault_path)
        _close_and_reopen_vault(app, vault_path)
        _run_smoke_stage("marca visível após reabertura", lambda: _exercise_sidebar_brand(app))
        _exercise_close_button_with_new_draft(app, profile)
    finally:
        if app.session is not None:
            app.session.close()
        _mark_smoke_progress("fluxo concluído; destruindo root")
        root.destroy()
        _mark_smoke_progress("root destruído")


def _exercise_locked_entry(app):
    """Confere a entrada na menor janela: ações iguais, explicação inteira e sem busca."""
    root = app.root
    geometry = root.geometry()
    root.geometry("{}x{}".format(*ui.THEME.layout.minimum_window_size))
    root.update()
    panel = app.state_area.winfo_children()[0]
    title, _description, row, heading, note = panel.winfo_children()
    assert title.cget("text") == "Seu caderno começa com uma ideia."
    assert (heading.cget("text"), note.cget("text")) == ui.BASE_FOLDER_NOTE
    choose, create = row.winfo_children()
    assert (choose.cget("text"), create.cget("text")) == ("Escolher base", "Criar base")
    assert choose.winfo_width() == create.winfo_width() and choose.winfo_y() == create.winfo_y()
    assert panel.winfo_height() >= panel.winfo_reqheight()
    assert not app.search_area.winfo_ismapped()
    root.geometry(geometry)
    root.update()


def _exercise_release_notes(app):
    """Abre as novidades pelo link e confere versão atual, filtro técnico e fechamento."""
    app.version_link.event_generate("<Button-1>")
    app.root.update()
    window = next(child for child in app.root.winfo_children() if isinstance(child, tk.Toplevel))
    assert window.title() == f"Novidades da versão {ui.APP_VERSION}"
    text = next(child for child in window.winfo_children() if isinstance(child, tk.Text))
    content = text.get("1.0", "end")
    assert content.strip().startswith(ui.APP_VERSION) and "1.0" in content
    assert "SHA-256" not in content and "Detalhes técnicos" not in content
    assert text.cget("state") == "disabled"
    window.event_generate("<Escape>")
    app.root.update()
    assert not window.winfo_exists()


def _exercise_sidebar_brand(app):
    """Confere o ícone carregado e os controles oferecidos na barra lateral real."""
    widgets = list(app.sidebar.winfo_children())
    for widget in widgets:
        widgets.extend(widget.winfo_children())
    labels = [widget for widget in widgets if isinstance(widget, tk.Label)]
    logos = [label for label in labels if label.cget("image")]
    assert len(logos) == 1
    photo = logos[0].image
    assert str(photo) in app.root.image_names()
    assert photo.width() == photo.height() == ui.THEME.layout.brand_icon_size
    if app.root.winfo_viewable():
        assert logos[0].winfo_viewable()
        assert logos[0].winfo_width() >= photo.width() and logos[0].winfo_height() >= photo.height()
    texts = [widget.cget("text") for widget in widgets if isinstance(widget, (tk.Label, tk.Button))]
    assert "Caderno" in texts and ui.NEW_ENTRY_LABEL in texts
    assert "Coleções" in texts and "⌘N" in app.new_entry_button.cget("text")
    assert app.topbar.winfo_children()[-1].cget("text") == f"Versão {ui.APP_VERSION}"
    assert not any(name in text for text in texts for name in ("Recentes", "Favoritos", "Configurações", "c."))


def _run_smoke_stage(label: str, operation) -> None:
    """Registra a etapa atual ao lado do resultado para localizar falhas Tk."""
    _mark_smoke_progress(label)
    operation()


def _mark_smoke_progress(label: str) -> None:
    """Atualiza marcador temporário opcional ao diagnosticar o bundle Tk."""
    result = Path(os.environ["CADERNO_PACKAGE_UI_SMOKE_RESULT"])
    progress_path = result.with_name(f"{result.stem}-progress.txt")
    with progress_path.open("a", encoding="utf-8") as progress_file:
        progress_file.write(f"{label}\n")


def _path_dialog_choice(profile: Path):
    """Submete um caminho sintético pelo PathDialog real no smoke empacotado."""
    def choose(parent, mode, initialdir, allowed_root, purpose=None, allowed_suffixes=None):
        target = _path_for_dialog(profile, purpose)
        assert Path(initialdir).resolve() == profile.resolve()
        dialog = ui.PathDialog(parent, mode, initialdir, allowed_root, purpose, allowed_suffixes)
        dialog.name_entry.insert(0, target.name)
        dialog.window.after_idle(lambda: _submit_path_dialog(dialog))
        parent.wait_window(dialog.window)
        assert dialog.result == target
        return dialog.result

    return choose


def _path_for_dialog(profile: Path, purpose: str | None) -> Path:
    names = {
        "Exportar backup criptografado": "synthetic-backup.cpv",
        "Escolher backup para restaurar": "synthetic-backup.cpv",
        "Restaurar como nova base": "synthetic-restored.cpv",
        "Escolher imagem": "synthetic-image.png",
    }
    return profile / names.get(purpose, "synthetic-ui.cpv")


def _exercise_path_dialog_cancel(root, profile: Path) -> None:
    """Confirma que Cancelar fecha o modal de caminhos Tk real."""
    dialog = ui.PathDialog(root, "open", profile, profile)
    dialog.window.after_idle(dialog.cancel)
    root.wait_window(dialog.window)
    assert dialog.result is None


def _submit_path_dialog(dialog: ui.PathDialog) -> None:
    """Submete o caminho e encerra o smoke se uma validação inesperada bloquear."""
    dialog.submit()
    if dialog.result is None:
        dialog.cancel()


def _create_empty_vault(app, vault_path: Path) -> None:
    app.create()
    assert app.session is not None and app.session.path == vault_path
    assert app.session.snapshot.document["collections"] == [{"id": "default", "name": "Geral"}]


def _save_synthetic_note(app) -> None:
    app.new_entry()
    assert app.title_dates.cget("text") == ui.UNSAVED_NOTE_DATES_LABEL
    app.title_entry.insert(0, "Nota do teste empacotado")
    markdown_source = (
        "Conteúdo sintético do smoke test.\n\n"
        "```python\nprint('sintético')\n```\n\n"
        "Equação: $x^2$\n\n<script>código perigoso()</script>"
    )
    app.body_editor.insert("1.0", markdown_source)
    app.tags_entry.insert(0, "#teste, #empacotamento")
    app.toggle_favorite()
    assert app.save_entry()
    entry = app.session.snapshot.document["entries"][0]
    assert entry["title"] == "Nota do teste empacotado"
    assert entry["body_markdown"] == markdown_source
    assert entry["tags"] == ["teste", "empacotamento"]
    assert entry["favorite"] is True
    assert "Criada em " in app.title_dates.cget("text")
    assert "Modificada em " in app.title_dates.cget("text")
    assert app.title_dates.cget("text").count(" às ") == 2


def _exercise_image_attachments(app, profile: Path) -> None:
    """Adiciona uma imagem gerada no perfil e confirma persistência CPV1."""
    from ui_event_checks import check_attachment_preview

    from PIL import Image

    image_path = profile / "synthetic-image.png"
    Image.new("RGB", (480, 240), "#55aa77").save(image_path, format="PNG")
    app.add_image_attachment()
    assert len(app.editor_attachments) == 1
    attachment = app.editor_attachments[0]
    assert attachment.name == "synthetic-image.png"
    assert attachment.media_type == "image/png"
    image_path.unlink()
    pasted_data = BytesIO()
    Image.new("RGB", (320, 160), "#aa7755").save(pasted_data, format="PNG")
    original_reader = ui.read_clipboard_image_data
    ui.read_clipboard_image_data = lambda: pasted_data.getvalue()
    try:
        assert app._paste_clipboard_image() == "break"
    finally:
        ui.read_clipboard_image_data = original_reader
    pasted = app.editor_attachments[-1]
    assert pasted.name == "imagem-colada.png" and pasted.media_type == "image/png"
    check_attachment_preview(app, "escape")
    assert app.save_entry()
    entry = app.session.snapshot.document["entries"][0]
    assert entry["attachments"] == [attachment.id, pasted.id]
    assert app.session.snapshot.attachments[0].data.startswith(b"\x89PNG\r\n\x1a\n")
    assert app.session.snapshot.attachments[1].data.startswith(b"\x89PNG\r\n\x1a\n")


def _exercise_calendar(app) -> None:
    from ui_event_checks import exercise_calendar

    exercise_calendar(app)


def _exercise_markdown_preview(app) -> None:
    """Confirma Markdown, fórmulas literais e fonte intacta no editor real."""
    source = app.body_editor.get("1.0", "end-1c")
    app.toggle_body_preview()
    app.root.update()
    visible = app.body_preview.get("1.0", "end-1c")
    assert "print('sintético')" in visible
    assert "código perigoso" not in visible
    assert "$x^2$" in visible
    assert not app.body_preview.image_names()
    app.enter_note_focus()
    assert app.focus_mode
    assert app._exit_focus_shortcut() == "break"
    app.toggle_body_preview()
    assert app.body_editor.get("1.0", "end-1c") == source


def _exercise_note_focus(app) -> None:
    assert app.focus_button.cget("text") == "Expandir escrita  ⌃⌘E"
    assert app.body_frame.pack_info()["padx"] == 0
    _exercise_numeric_keypad_enter(app)
    assert app._has_pending_changes()
    assert app.save_entry()
    assert not app._has_pending_changes()
    ask_text = ui.ask_text
    try:
        ui.ask_text = lambda *_args: "Projetos"
        assert app.add_collection()
    finally:
        ui.ask_text = ask_text
    app.collection_choice.set("Projetos")
    app.tags_entry.delete(0, "end")
    app.tags_entry.insert(0, "#modo-foco")
    assert app._has_pending_changes()

    app.body_editor.insert("end", " Texto escrito no modo expandido.")
    assert app._toggle_note_focus_shortcut() == "break"
    assert app.focus_mode and app.sidebar.winfo_manager() == ""
    assert app.body_frame.pack_info()["padx"] == ui.THEME.layout.focus_editor_horizontal_margin
    assert app.body_frame.cget("bg") == ui.THEME.panel
    assert app.body_editor.cget("highlightthickness") == 0
    assert app.focus_button.cget("text") == "Voltar ao caderno  ⌃⌘E"
    assert app.note_list_panel.winfo_manager() == ""
    assert app.body_editor.get("1.0", "end-1c").endswith("modo expandido.")
    assert app._exit_focus_shortcut() == "break"
    assert not app.focus_mode and app.sidebar.winfo_manager() == "pack"
    assert app.body_frame.pack_info()["padx"] == 0
    assert app.body_frame.cget("bg") == ui.THEME.state_panel
    assert app.body_editor.cget("highlightthickness") == ui.THEME.layout.highlight_thickness
    assert app.focus_button.cget("text") == "Expandir escrita  ⌃⌘E"
    assert app.body_editor.get("1.0", "end-1c").endswith("modo expandido.")
    assert app.collection_choice.get() == "Projetos"
    assert app.tags_entry.get() == "#modo-foco"
    assert app.favorite_choice and app._has_pending_changes()

    assert app._toggle_note_focus_shortcut() == "break"
    assert app.body_frame.pack_info()["padx"] == ui.THEME.layout.focus_editor_horizontal_margin
    assert app.save_entry()
    assert app.focus_mode and app.sidebar.winfo_manager() == ""
    _exercise_letter_mode_save(app)
    entry = app._active_entry()
    assert entry["collection_id"] != "default"
    assert entry["favorite"] is True
    assert app._new_entry_shortcut() == "break"
    assert app.focus_mode and app.letter_mode
    assert app.collection_choice.get() == "Projetos"
    assert app.active_entry_id is None
    app.title_entry.insert(0, "Nota não favorita")
    app.body_editor.insert("1.0", "Conteúdo de uma nota sem favorito.")
    assert app.save_entry()
    assert app._active_entry()["favorite"] is False
    app.select_entry(entry["id"])
    assert app._active_entry()["tags"] == ["modo-foco"]
    assert app._active_entry()["favorite"] is True
    app.exit_note_focus()
    _assert_actions_visible_at_minimum_size(app)


def _exercise_letter_mode_save(app) -> None:
    """Aciona ⌃⌘L e confirma que salvar não muda modo, cursor, rolagem nem desfazer."""
    editor = app.body_editor
    editor.focus_force()
    app.root.update()
    editor.event_generate("<Control-Command-l>")
    app.root.update()
    assert app.letter_mode and app.letter_mode_button.cget("text") == "Largura ampla  ⌃⌘L"
    before = editor.get("1.0", "end-1c")
    editor.edit_separator()
    editor.insert("end-1c", "\nlinha sintética" * 60)
    editor.mark_set("insert", "2.0")
    editor.yview_moveto(0.4)
    app.root.update()
    position = editor.index("insert"), editor.yview(), app.body_surface.winfo_width()
    assert app._save_shortcut() == "break"
    app.root.update()
    assert app.body_editor is editor and app.focus_mode and app.letter_mode
    assert position == (editor.index("insert"), editor.yview(), app.body_surface.winfo_width())
    assert not app._has_pending_changes()
    editor.edit_undo()
    assert editor.get("1.0", "end-1c") == before
    assert app.save_entry()


def _assert_actions_visible_at_minimum_size(app) -> None:
    """Confere Salvar, Descartar e Excluir na menor janela, no editor e na prévia."""
    root = app.root
    geometry = root.geometry()
    root.geometry("{}x{}".format(*ui.THEME.layout.minimum_window_size))
    for _ in range(2):
        root.update()
        bottom = root.winfo_rooty() + root.winfo_height()
        for button in app.editor_actions.winfo_children():
            assert button.winfo_viewable() and button.winfo_width() >= button.winfo_reqwidth()
            assert button.winfo_rooty() + button.winfo_height() <= bottom
        assert app.body_frame.winfo_height() >= 80
        app.toggle_body_preview()
    root.geometry(geometry)
    root.update()


def _exercise_password_change(app, vault_path: Path) -> None:
    """Recusa a senha errada na própria janela, troca e volta à senha usada no restante do fluxo."""
    original, changed = "synthetic-package-ui-password", "synthetic-changed-ui-password"
    entry_id, alerts, old_alert = app.active_entry_id, [], ui.show_alert
    ui.show_alert = lambda *args: alerts.append(args[1])

    def submit(current, new, rejected_first=False):
        dialog = next(child for child in app.root.winfo_children()
                      if isinstance(child, tk.Toplevel) and child.title() == "Alterar senha")
        fields = [child for child in dialog.winfo_children()[0].winfo_children()
                  if isinstance(child, tk.Entry)]
        before = vault_path.read_bytes()
        attempts = [("senha errada", new)] if rejected_first else []
        for values in (*attempts, (current, new)):
            assert dialog.winfo_exists() and vault_path.read_bytes() == before
            for field, value in zip(fields, (*values, values[1])):
                assert field.cget("show") == "•"
                field.delete(0, "end")
                field.insert(0, value)
            fields[-1].event_generate("<Return>", when="now")
        assert not dialog.winfo_exists()

    try:
        app.root.after(200, lambda: submit(original, changed, rejected_first=True))
        app.change_password_button.invoke()
        assert alerts == ["Senha alterada"] and app.active_entry_id == entry_id
        open_vault(vault_path, changed).close()
        app.root.after(200, lambda: submit(changed, original))
        app.change_password_button.invoke()
        assert len(alerts) == 2
    finally:
        ui.show_alert = old_alert
    open_vault(vault_path, original).close()


def _exercise_backup_buttons(app, vault_path: Path) -> None:
    """Exercita exportação/restauração pelos botões e modais Tk reais."""
    backup = vault_path.parent / "synthetic-backup.cpv"
    restored_path = vault_path.parent / "synthetic-restored.cpv"
    source_bytes = vault_path.read_bytes()
    alerts = []
    old_alert, old_confirmation = ui.show_alert, ui.ask_confirmation
    ui.show_alert = lambda *args: alerts.append(args)
    ui.ask_confirmation = _confirm_in_real_dialog
    try:
        assert app.backup_button.cget("state") == "normal"
        app.backup_button.invoke()
        assert alerts[-1][1] == "Backup exportado"
        assert backup.read_bytes() == source_bytes
        assert app.restore_backup()
        assert app.session.path == restored_path
        assert restored_path.read_bytes() == backup.read_bytes()
        assert vault_path.read_bytes() == source_bytes
    finally:
        ui.show_alert, ui.ask_confirmation = old_alert, old_confirmation


def _confirm_in_real_dialog(parent, title, message, confirm_label):
    dialog = ui.ConfirmationDialog(parent, title, message, confirm_label)
    dialog.window.after_idle(lambda: dialog.window.event_generate("<Return>", when="now"))
    parent.wait_window(dialog.window)
    assert dialog.result
    return dialog.result


def _exercise_numeric_keypad_enter(app) -> None:
    """Executa no Text real o callback que o evento KP_Enter chama."""
    app.body_editor.mark_set("insert", "end-1c")
    app._insert_note_newline()
    assert app.body_editor.get("1.0", "end-1c").endswith("\n")


def _exercise_focus_close(app) -> None:
    app.body_editor.insert("end", " Rascunho para testar fechamento.")
    app.enter_note_focus()
    ask_unsaved = ui.ask_unsaved_changes
    try:
        ui.ask_unsaved_changes = lambda *_args: "cancel"
        assert not app.close_vault()
        assert app.focus_mode and app.body_editor.get("1.0", "end-1c").endswith(
            "fechamento."
        )
        ui.ask_unsaved_changes = lambda *_args: "discard"
        assert app.close_vault()
        assert not app.focus_mode and app.session is None
    finally:
        ui.ask_unsaved_changes = ask_unsaved


def _reject_duplicate_collection(app) -> None:
    alerts = []
    ask_text, show_alert = ui.ask_text, ui.show_alert
    try:
        ui.ask_text = lambda *_args: "geral"
        ui.show_alert = lambda *args: alerts.append(args)
        assert not app.add_collection()
        assert [item["name"] for item in app.session.snapshot.document["collections"]] == [
            "Geral", "Projetos",
        ]
        assert alerts == [(app.root, "Coleção existente", "Já existe uma coleção chamada “geral”.")]
    finally:
        ui.ask_text, ui.show_alert = ask_text, show_alert


def _exercise_search_and_filters(app) -> None:
    app.set_search_query("modo-foco")
    assert app.note_entry_ids == [app.active_entry_id]
    ask_filters = ui.ask_filters
    try:
        collection_id = app._active_entry()["collection_id"]
        ui.ask_filters = lambda *_args: (collection_id, "modo-foco", False)
        app.choose_filters()
        assert app.collection_filter_id == collection_id
        assert app.tag_filter == "modo-foco"
        app.set_search_query("sem resultado")
        assert app.note_list.get(0) == "Nenhuma nota encontrada"
        app.set_search_query("")
        assert app.note_entry_ids == [app.active_entry_id]
        ui.ask_filters = _apply_favorites_filter_dialog
        app.choose_filters()
        favorite_id = next(
            entry["id"] for entry in app.session.snapshot.document["entries"]
            if entry["favorite"]
        )
        assert app.favorites_only and app.note_entry_ids == [favorite_id]
        app.choose_filters()
        assert not app.favorites_only
        assert set(app.note_entry_ids) == {
            entry["id"] for entry in app.session.snapshot.document["entries"]
        }
    finally:
        ui.ask_filters = ask_filters
    ask_choice = ui.ask_choice
    try:
        ui.ask_choice = lambda *_args: "title_asc"
        app.choose_sort()
        assert app.sort_mode == "title_asc"
        assert app.sort_button.cget("text") == "Ordenar: título A–Z ▾"
    finally:
        ui.ask_choice = ask_choice


def _apply_favorites_filter_dialog(parent, collections, tags, selected_collection,
                                   selected_tag, favorites_only):
    """Usa o modal real e aciona o botão de favoritas antes de aplicar."""
    dialog = ui.FilterDialog(
        parent, collections, tags, selected_collection, selected_tag, favorites_only,
    )
    for picker in (dialog.collection_list, dialog.tag_list):
        picker.selection_clear(0, "end")
        picker.selection_set(0)
    dialog.favorites_button.invoke()
    dialog.apply()
    return dialog.result


def _close_and_reopen_vault(app, vault_path: Path) -> None:
    from ui_event_checks import exercise_stored_attachment

    assert app.close_vault()
    alerts = []
    ask_password, show_alert = ui.ask_password, ui.show_alert
    try:
        ui.ask_password = _password_answer_with_enter(
            "synthetic-wrong-package-ui-password",
        )
        ui.show_alert = lambda *args: alerts.append(args)
        app.root.deiconify()
        app.root.update()
        app.choose()
        assert app.session is None
        assert alerts == [(
            app.root, "Não foi possível abrir a base",
            "A senha pode estar incorreta ou o arquivo pode estar inválido ou indisponível.",
        )]
        ui.ask_password = _password_answer_with_enter("synthetic-package-ui-password")
        app.choose()
    finally:
        ui.ask_password, ui.show_alert = ask_password, show_alert
    favorite_entry = next(
        entry for entry in app.session.snapshot.document["entries"]
        if entry["favorite"]
    )
    app.select_entry(favorite_entry["id"])
    entry = app._active_entry()
    assert entry is not None
    assert entry["title"] == "Nota do teste empacotado"
    assert entry["tags"] == ["modo-foco"]
    assert entry["favorite"] is True
    assert entry["collection_id"] != "default"
    exercise_stored_attachment(app)
    assert app.close_vault()
    persisted = open_vault(vault_path, "synthetic-package-ui-password")
    persisted_favorite = next(
        entry for entry in persisted.snapshot.document["entries"] if entry["favorite"]
    )
    assert len(persisted.snapshot.document["entries"]) == 2
    assert persisted_favorite["body_markdown"] == (
        "Conteúdo sintético do smoke test.\n\n"
        "```python\nprint('sintético')\n```\n\n"
        "Equação: $x^2$\n\n<script>código perigoso()</script>"
        "\n Texto escrito no modo expandido."
    )
    assert persisted_favorite["tags"] == ["modo-foco"]
    persisted.close()
    _exercise_packaged_note_deletion(app, vault_path)


def _exercise_packaged_note_deletion(app, vault_path: Path) -> None:
    """Deletes a synthetic note through the real confirmation modal in the bundle."""
    session = open_vault(vault_path, "synthetic-package-ui-password")
    app._activate(session)
    favorite = next(entry for entry in session.snapshot.document["entries"] if entry["favorite"])
    app.select_entry(favorite["id"])
    _invoke_note_deletion_with_confirmation(app)
    assert len(session.snapshot.document["entries"]) == 1
    assert not session.snapshot.document["attachments"]
    assert app.close_vault()
    reopened = open_vault(vault_path, "synthetic-package-ui-password")
    assert len(reopened.snapshot.document["entries"]) == 1
    assert reopened.snapshot.document["entries"][0]["title"] == "Nota não favorita"
    reopened.close()


def _invoke_note_deletion_with_confirmation(app) -> None:
    """Confirma a exclusão acionando Enter no modal real do app empacotado."""
    original_confirmation = ui.ask_confirmation

    def confirm(parent, title, message, confirm_label):
        dialog = ui.ConfirmationDialog(parent, title, message, confirm_label)
        dialog.window.after_idle(lambda: dialog.window.event_generate("<Return>", when="now"))
        parent.wait_window(dialog.window)
        assert dialog.result
        return dialog.result

    ui.ask_confirmation = confirm
    try:
        assert app.delete_entry()
    finally:
        ui.ask_confirmation = original_confirmation


def _exercise_close_button_with_new_draft(app, profile: Path) -> None:
    """Drives the real close button and unsaved dialog for a new note draft."""
    password = "synthetic-close-button-password"
    vault_path = profile / "synthetic-close-button.cpv"
    session = create_vault(vault_path, password, VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "default", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app._activate(session)
    assert app.active_entry_id is None
    assert not app._has_pending_changes(), (
        app.title_entry.get(), app.saved_title, app.body_editor.get("1.0", "end-1c"),
        app.saved_body, app.tags_entry.get(), app.saved_tags, app._editor_metadata(),
        app.saved_collection_id, app.favorite_choice, app.saved_favorite,
        app.editor_metadata_ready,
    )
    app.title_entry.insert(0, "Rascunho da sequência")
    app.body_editor.insert("1.0", "Texto pendente")
    _invoke_close_button_with_unsaved_choice(app, "<Escape>", "cancel")
    assert app.session is not None
    assert app.title_entry.get() == "Rascunho da sequência"
    assert app.body_editor.get("1.0", "end-1c") == "Texto pendente"

    _invoke_close_button_with_unsaved_choice(app, "<Command-BackSpace>", "discard")
    assert app.session is None
    discarded = open_vault(vault_path, password)
    assert discarded.snapshot.document["entries"] == []
    discarded.close()

    app._activate(open_vault(vault_path, password))
    assert app.active_entry_id is None and not app._has_pending_changes()
    app.title_entry.insert(0, "Rascunho salvo")
    app.body_editor.insert("1.0", "Texto persistido")
    _invoke_close_button_with_unsaved_choice(app, "<Command-s>", "save")
    assert app.session is None

    persisted = open_vault(vault_path, password)
    entries = persisted.snapshot.document["entries"]
    assert [entry["title"] for entry in entries] == ["Rascunho salvo"]
    assert entries[0]["body_markdown"] == "Texto persistido"
    persisted.close()


def _invoke_close_button_with_unsaved_choice(app, key: str, expected: str) -> None:
    """Invokes the actual sidebar button and resolves its real modal via key."""
    original_prompt = ui.ask_unsaved_changes

    def answer(parent):
        dialog = ui.UnsavedChangesDialog(parent)
        dialog.window.after_idle(
            lambda: dialog.window.event_generate(key, when="now"),
        )

        def close_if_stalled():
            if dialog.window.winfo_exists():
                dialog.choose("timeout")

        dialog.window.after(1500, close_if_stalled)
        parent.wait_window(dialog.window)
        assert dialog.result == expected, f"modal de alterações não respondeu a {key}"
        return dialog.result

    ui.ask_unsaved_changes = answer
    try:
        app.close_button.invoke()
        app.root.update()
    finally:
        ui.ask_unsaved_changes = original_prompt


def _password_answer_with_enter(password: str):
    """Submete o diálogo de senha real pelo evento Enter no widget empacotado."""
    def answer(parent, title, prompt, submit_label):
        dialog = ui.PasswordDialog(parent, title, prompt, submit_label)
        dialog.password_entry.insert(0, password)
        dialog.window.after_idle(
            lambda: dialog.password_entry.event_generate("<Return>", when="now"),
        )
        parent.wait_window(dialog.window)
        return dialog.result

    return answer


def main() -> None:
    """Executa o fluxo sintético e grava o resultado para o build windowed."""
    result_path = Path(os.environ["CADERNO_PACKAGE_UI_SMOKE_RESULT"]).resolve()
    result_path.with_name(f"{result_path.stem}-progress.txt").write_text(
        "", encoding="utf-8",
    )
    try:
        with TemporaryDirectory(prefix="caderno-package-ui-smoke-", dir="/private/tmp") as directory:
            profile = Path(directory)
            from ui_write_audit import isolated_write_profile, write_report
            progress = result_path.with_name(f"{result_path.stem}-progress.txt")
            with isolated_write_profile(profile, (result_path, progress)) as audit:
                try:
                    _run_ui_flow(profile)
                    from ui_event_checks import exercise_close_routes
                    _run_smoke_stage("fechamento janela/menu/atalho", lambda: exercise_close_routes(profile))
                finally:
                    write_report(audit, result_path.with_suffix(".writes.json"))
    except Exception:
        result_path.write_text(f"FAIL\n{traceback.format_exc()}", encoding="utf-8")
        raise
    result_path.write_text("PASS: fluxo UI Tk + CPV1 empacotado.\n", encoding="utf-8")


if __name__ == "__main__":
    main()
