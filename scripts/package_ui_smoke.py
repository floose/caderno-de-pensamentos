"""Exercita o fluxo da UI Tk real no runtime PyInstaller."""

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
    root = tk.Tk()
    root.withdraw()
    app = ui.CadernoApp(root)
    assert root.minsize()[0] >= 1000
    try:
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
        _exercise_backup_buttons(app, vault_path)
        _close_and_reopen_vault(app, vault_path)
        _exercise_close_button_with_new_draft(app, profile)
    finally:
        if app.session is not None:
            app.session.close()
        _mark_smoke_progress("fluxo concluído; destruindo root")
        root.destroy()
        _mark_smoke_progress("root destruído")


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
    assert app.title_dates is None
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
    from PIL import Image

    image_path = profile / "synthetic-image.png"
    Image.new("RGB", (3, 2), "#55aa77").save(image_path, format="PNG")
    app.add_image_attachment()
    assert len(app.editor_attachments) == 1
    attachment = app.editor_attachments[0]
    assert attachment.name == "synthetic-image.png"
    assert attachment.media_type == "image/png"
    assert app.save_entry()
    entry = app.session.snapshot.document["entries"][0]
    assert entry["attachments"] == [attachment.id]
    assert app.session.snapshot.attachments[0].data.startswith(b"\x89PNG\r\n\x1a\n")


def _exercise_calendar(app) -> None:
    """Navega mês, filtra e limpa a data sem substituir rascunho no Tk real."""
    entry = app._active_entry()
    created_date = ui.local_created_date(entry)
    original_body = app.body_editor.get("1.0", "end-1c")
    app.body_editor.insert("end", "\nrascunho de calendário")
    draft = app.body_editor.get("1.0", "end-1c")
    original_dialog = ui.ask_calendar

    dialogs = []

    def completion(parent, label, callback):
        def finish(result):
            _trace_calendar_result(label, callback)(result)
            _mark_smoke_progress(f"calendário: quit {label} agendado")

            def quit_loop():
                _mark_smoke_progress(f"calendário: timer quit {label} iniciou")
                parent.quit()
                _mark_smoke_progress(f"calendário: timer quit {label} retornou")

            parent.after(1, quit_loop)

        return finish

    def select_day(parent, month, counts, selected, on_result):
        dialog = ui.CalendarDialog(
            parent, month, counts, selected,
            completion(parent, "seleção", on_result),
        )
        dialogs.append(dialog)
        assert counts[created_date] >= 1

        def navigate_and_select():
            _mark_smoke_progress("calendário: navegando mês anterior")
            dialog.previous_button.invoke()
            _mark_smoke_progress("calendário: voltando ao mês inicial")
            dialog.next_button.invoke()
            _mark_smoke_progress("calendário: selecionando dia")
            dialog.day_buttons[created_date.day].invoke()
            _mark_smoke_progress("calendário: botão de dia retornou")

        dialog.window.after(50, navigate_and_select)
        _mark_smoke_progress("calendário: modal criado")

    def clear_day(parent, month, counts, selected, on_result):
        dialog = ui.CalendarDialog(
            parent, month, counts, selected,
            completion(parent, "limpeza", on_result),
        )
        dialogs.append(dialog)
        dialog.window.after(50, dialog.clear_button.invoke)

    def cancel_day(parent, month, counts, selected, on_result):
        dialog = ui.CalendarDialog(
            parent, month, counts, selected,
            completion(parent, "cancelamento", on_result),
        )
        dialogs.append(dialog)
        dialog.window.after(50, dialog.cancel)

    def run_action(parent, label, predicate):
        timed_out = []
        timeout_id = parent.after(5000, lambda: (timed_out.append(True), parent.quit()))
        _mark_smoke_progress(f"calendário: mainloop {label} iniciou")
        parent.mainloop()
        _mark_smoke_progress(f"calendário: mainloop {label} retornou")
        if parent.winfo_exists():
            parent.after_cancel(timeout_id)
        assert not timed_out, f"timeout no callback do calendário: {label}"
        assert predicate(), f"callback do calendário não atualizou: {label}"
        _mark_smoke_progress(f"calendário: callback {label} confirmado")
        dialog = dialogs[-1]
        exists = dialog.window.winfo_exists()
        _mark_smoke_progress(f"calendário: janela {label} existe={exists}")
        assert not exists
        current_grab = parent.grab_current()
        current_path = getattr(current_grab, "_w", None)
        _mark_smoke_progress(f"calendário: grab {label}={current_path}")
        assert current_grab is None or current_grab._w != dialog.window._w
        _mark_smoke_progress(f"calendário: {label} retornou")

    try:
        ui.ask_calendar = select_day
        app.choose_calendar()
        run_action(app.root, "seleção", lambda: app.created_date_filter == created_date)
        assert app.created_date_filter == created_date
        assert app.active_entry_id == entry["id"]
        expected_ids = {
            item["id"] for item in app.session.snapshot.document["entries"]
            if ui.local_created_date(item) == created_date
        }
        assert set(app.note_entry_ids) == expected_ids
        assert app.body_editor.get("1.0", "end-1c") == draft
        ui.ask_calendar = cancel_day
        app.choose_calendar()
        run_action(app.root, "cancelamento", lambda: dialogs[-1].completed)
        assert app.created_date_filter == created_date
        assert app.body_editor.get("1.0", "end-1c") == draft
        ui.ask_calendar = clear_day
        app.choose_calendar()
        run_action(app.root, "limpeza", lambda: app.created_date_filter is None)
        assert app.created_date_filter is None
        assert app.body_editor.get("1.0", "end-1c") == draft
    finally:
        ui.ask_calendar = original_dialog
    app.body_editor.delete("1.0", "end")
    app.body_editor.insert("1.0", original_body)


def _trace_calendar_result(label, callback):
    """Registra entrada e saída do callback no smoke empacotado."""
    def traced(result):
        _mark_smoke_progress(f"calendário: callback {label} iniciou: {result!r}")
        callback(result)
        _mark_smoke_progress(f"calendário: callback {label} terminou")

    return traced


def _exercise_markdown_preview(app) -> None:
    """Confirma preview, MathText e preservação exata da fonte no editor real."""
    source = app.body_editor.get("1.0", "end-1c")
    app.toggle_body_preview()
    app.root.update()
    visible = app.body_preview.get("1.0", "end-1c")
    assert "print('sintético')" in visible
    assert "código perigoso" not in visible
    assert app.body_preview.image_names()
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
    assert app.editor_panel.cget("bg") == ui.THEME.panel
    assert app.body_editor.cget("highlightthickness") == 0
    assert app.focus_button.cget("text") == "Voltar ao caderno  ⌃⌘E"
    assert app.note_list_panel.winfo_manager() == ""
    assert app.body_editor.get("1.0", "end-1c").endswith("modo expandido.")
    assert app._exit_focus_shortcut() == "break"
    assert not app.focus_mode and app.sidebar.winfo_manager() == "pack"
    assert app.body_frame.pack_info()["padx"] == 0
    assert app.editor_panel.cget("bg") == ui.THEME.state_panel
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
    entry = app._active_entry()
    assert entry["collection_id"] != "default"
    assert entry["favorite"] is True
    assert app._new_entry_shortcut() == "break"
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
    assert app.close_vault()
    alerts = []
    ask_password, show_alert = ui.ask_password, ui.show_alert
    try:
        restore_binding = getattr(app, "_restore_binding", None)
        if restore_binding:
            app.root.unbind("<Map>", restore_binding)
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
    result_path = Path(os.environ["CADERNO_PACKAGE_UI_SMOKE_RESULT"])
    result_path.with_name(f"{result_path.stem}-progress.txt").write_text(
        "", encoding="utf-8",
    )
    try:
        with TemporaryDirectory(prefix="caderno-package-ui-smoke-", dir="/private/tmp") as directory:
            _run_ui_flow(Path(directory))
    except Exception:
        result_path.write_text(f"FAIL\n{traceback.format_exc()}", encoding="utf-8")
        raise
    result_path.write_text("PASS: fluxo UI Tk + CPV1 empacotado.\n", encoding="utf-8")


if __name__ == "__main__":
    main()
