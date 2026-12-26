"""Exercita fechamento/troca e Markdown numa janela Tk real, com cofres sintéticos."""

import argparse
import gc
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import weakref

from PIL import Image

from caderno import ui
from caderno.vault import VaultAttachment, VaultSnapshot, create_vault, open_vault

PASSWORD = "synthetic-session-password"
SOURCE = "**Nota sintética**\n\n" + r"$\genfrac{}{}{100000}{}{a}{b}$" + "\n\n$$\nx_i*x_j\n$$"


def _snapshot(label):
    image = BytesIO()
    Image.new("RGB", (8, 8), "green").save(image, format="PNG")
    return VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": f"collection-{label}", "name": f"Coleção sintética {label}"}],
        "attachments": [{"id": f"attachment-{label}", "entry_id": f"entry-{label}", "filename": "synthetic.png",
                         "media_type": "image/png"}],
        "entries": [{"id": f"entry-{label}", "title": f"Nota {label}", "body_markdown": SOURCE,
                     "collection_id": f"collection-{label}", "tags": [f"sintetica-{label}"],
                     "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z",
                     "published_at": None, "favorite": False, "attachments": [f"attachment-{label}"]}],
    }, [VaultAttachment(f"attachment-{label}", "synthetic.png", "image/png", image.getvalue())])


def _old_view(app):
    return (
        weakref.ref(app.attachment_photo_refs[0]),
        weakref.ref(app.collection_choice),
        (app.body_editor, app.body_preview, app.tags_entry, app.note_list, app.attachment_list),
    )


def _assert_old_view_released(record):
    photo, choice, widgets = record
    gc.collect()
    assert photo() is None, "miniatura anterior ainda referenciada"
    assert choice() is None, "rótulo anterior ainda referenciado"
    assert all(widget is None or not widget.winfo_exists() for widget in widgets)


def _assert_cancel_keeps_draft(app, other_path):
    app.body_editor.insert("end-1c", " rascunho sintético")
    session, body = app.session, app.body_editor.get("1.0", "end-1c")
    attachments, photos = app.editor_attachments, app.attachment_photo_refs
    labels, choice = app.collection_options, app.collection_choice
    ui.ask_unsaved_changes = lambda *_args: "cancel"
    assert not app.close_vault()
    app.unlock(other_path)
    assert app.session is session and not session._closed
    assert app.body_editor.get("1.0", "end-1c") == body
    assert app.editor_attachments is attachments and app.attachment_photo_refs is photos
    assert app.collection_options is labels and app.collection_choice is choice
    ui.ask_unsaved_changes = lambda *_args: "discard"


def _preview_and_reopen(app, path):
    assert app.body_editor.get("1.0", "end-1c") == SOURCE
    app.toggle_body_preview()
    app.root.update_idletasks()
    visible = app.body_preview.get("1.0", "end-1c")
    assert r"$\genfrac{}{}{100000}{}{a}{b}$" in visible
    assert "$$\nx_i*x_j\n$$" in visible
    assert not app.body_preview.image_names()
    assert app.body_preview.tag_ranges("bold")
    app.toggle_body_preview()
    assert app.body_editor.get("1.0", "end-1c") == SOURCE
    assert app.save_entry()
    reopened = open_vault(path, PASSWORD)
    try:
        assert reopened.snapshot.document["entries"][0]["body_markdown"] == SOURCE
    finally:
        reopened.close()


def _wait_for_count(app, expected):
    """Espera a atualização adiada do rascunho na fila de eventos Tk."""
    ready = tk.BooleanVar(app.root)
    app.root.after(300, ready.set, True)
    app.root.wait_variable(ready)
    assert app.word_count.winfo_ismapped()
    assert app.word_count.cget("text") == expected


def _check_writing_tools(app):
    """Testa a contagem do rascunho e os atalhos com eventos Tk no editor real."""
    editor = app.body_editor
    editor.delete("1.0", "end")
    _wait_for_count(app, "0 palavras")
    editor.insert("1.0", "A")
    _wait_for_count(app, "1 palavra")
    editor.insert("end-1c", " noite caiu")
    app.enter_note_focus()
    app.root.update()
    editor.focus_force()
    app.root.update()
    assert app.root.focus_get() is editor
    editor.tag_add("sel", "1.1", "1.8")
    editor.event_generate("<Command-b>")
    assert editor.get("1.0", "end-1c") == "A **noite** caiu"
    editor.event_generate("<Command-i>")
    assert editor.get("1.0", "end-1c") == "A ***noite*** caiu"
    app.toggle_body_preview()
    _wait_for_count(app, "3 palavras")
    assert app.body_preview.tag_ranges("bold_italic")
    app.toggle_body_preview()
    editor.focus_force()
    app.root.update()
    editor.event_generate("<Command-b>")
    assert editor.get("1.0", "end-1c") == "A *noite* caiu"
    editor.event_generate("<Command-i>")
    assert editor.get("1.0", "end-1c") == "A noite caiu"
    editor.tag_remove("sel", "1.0", "end")
    editor.mark_set("insert", "end-1c")
    editor.event_generate("<Command-b>")
    editor.insert("insert", "!")
    assert editor.get("1.0", "end-1c") == "A noite caiu**!**"
    editor.edit_undo()
    editor.edit_undo()
    assert editor.get("1.0", "end-1c") == "A noite caiu"
    app.exit_note_focus()
    editor.delete("1.0", "end")
    editor.insert("1.0", SOURCE)


def _check_focus_escape(app):
    """Repete o foco no mesmo editor e confere Escape com rascunho na prévia."""
    editor = app.body_editor
    editor.insert("end-1c", " rascunho sintético")
    draft = editor.get("1.0", "end-1c")
    _wait_for_count(app, ui.word_count_label(draft))
    initial = len(app.root.tk.call("info", "commands"))
    for _ in range(100):
        app.enter_note_focus()
        app.exit_note_focus()
    app.root.update()
    delta = len(app.root.tk.call("info", "commands")) - initial
    print(f"Comandos Tcl adicionais após 100 ciclos de foco: {delta}")
    assert delta == 0 and app.body_editor is editor

    original = ui.ask_unsaved_changes
    prompts = []
    ui.ask_unsaved_changes = lambda _parent: (prompts.append(True), "cancel")[1]
    try:
        app.enter_note_focus()
        app.toggle_body_preview()
        app.body_preview.focus_force()
        app.root.update()
        app.body_preview.event_generate("<Escape>")
        assert not app.focus_mode and not prompts
        app.body_preview.event_generate("<Escape>")
        assert len(prompts) == 1
        app.toggle_body_preview()
        assert editor.get("1.0", "end-1c") == draft
        editor.delete("1.0", "end")
        editor.insert("1.0", SOURCE)
    finally:
        ui.ask_unsaved_changes = original


def _check_new_entry_shortcut(app):
    """Compara o alinhamento da barra lateral e cria um texto pelo teclado."""
    app.root.update()
    button = app.collection_add_button
    title = button.master.winfo_children()[0]
    assert title.cget("text") == "Coleções"
    assert title.winfo_width() >= title.winfo_reqwidth()
    assert button.winfo_width() >= button.winfo_reqwidth()
    assert button.winfo_x() >= title.winfo_x() + title.winfo_width()
    assert abs(title.winfo_y() * 2 + title.winfo_height()
               - button.winfo_y() * 2 - button.winfo_height()) <= 2
    assert "⌘N" in app.new_entry_button.cget("text")
    previous_id = app.active_entry_id
    assert previous_id is not None
    app.body_editor.focus_force()
    app.root.update()
    app.body_editor.event_generate("<Command-n>")
    app.root.update()
    assert app.active_entry_id is None and app.title_entry.get() == ""
    assert app.root.focus_get() is app.title_entry
    app.select_entry(previous_id)
    app.root.update()
    assert app.active_entry_id == previous_id


def _exercise(app, first_path, second_path):
    ui.ask_password = lambda *_args, **_kwargs: PASSWORD
    app.unlock(first_path)
    _check_new_entry_shortcut(app)
    _preview_and_reopen(app, first_path)
    _check_writing_tools(app)
    _check_focus_escape(app)
    _assert_cancel_keeps_draft(app, second_path)
    app.toggle_body_preview()
    old_session, record = app.session, _old_view(app)
    app.enter_note_focus()
    assert app.close_vault()
    _assert_old_view_released(record)
    assert old_session._closed and old_session._snapshot is old_session._key is None
    assert app.session is app.body_editor is app.body_preview is None
    assert not app.editor_attachments and not app.saved_editor_attachments
    assert not app.attachment_photo_refs and not app.collection_id_by_label
    assert not app.collection_options and not app.saved_tags and not app.note_entry_ids
    app.unlock(first_path)
    _preview_and_reopen(app, first_path)
    app.toggle_body_preview()
    old_session, record = app.session, _old_view(app)
    app.enter_note_focus()
    app.unlock(second_path)
    _assert_old_view_released(record)
    assert old_session._closed and not app.session._closed
    assert app.session.path == second_path
    assert app.saved_title == "Nota second" and app.saved_tags == ["sintetica-second"]
    assert [item.id for item in app.editor_attachments] == ["attachment-second"]
    assert list(app.collection_id_by_label) == ["Coleção sintética second"]
    assert app.attachment_photo_refs[0].width() == 8
    assert app.close_vault()


def _run_window(first_path, second_path):
    result = {}
    root = tk.Tk()
    app = ui.CadernoApp(root)
    app.restore_last_vault = lambda: None

    def complete():
        try:
            _exercise(app, first_path, second_path)
            result.update(status="PASS", closed=True, switched=True, cancelled_draft_preserved=True,
                          word_count=True, emphasis_shortcuts=True,
                          old_widgets_destroyed=True, thumbnails_released=True, labels_released=True,
                          formulas_literal=True, markdown_reopened=True)
        except Exception as error:
            import traceback
            traceback.print_exc()
            result.update(status="FAIL", error=repr(error))
        finally:
            root.quit()

    root.after(700, complete)
    root.after(45_000, lambda: (result.update(status="FAIL", error="timeout"), root.quit()))
    try:
        root.mainloop()
    finally:
        if app.session is not None:
            app.session.close()
        root.destroy()
    return result


def main():
    """Cria perfil temporário, executa o fluxo real e grava somente o resultado do ensaio."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="caderno-session-ui-") as temporary:
        profile = Path(temporary).resolve()
        os.environ["CADERNO_CONFIG_DIR"] = str(profile)
        os.environ["CADERNO_UI_TEST_PROFILE"] = str(profile)
        first_path, second_path = profile / "first.cpv", profile / "second.cpv"
        for path, label in ((first_path, "first"), (second_path, "second")):
            create_vault(path, PASSWORD, _snapshot(label)).close()
        result = _run_window(first_path, second_path)
    args.result.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    raise SystemExit(0 if result.get("status") == "PASS" else 1)


if __name__ == "__main__":
    main()
