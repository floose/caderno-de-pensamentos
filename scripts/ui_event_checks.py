"""Regressões reproduzíveis com widgets e eventos Tk reais, somente dados sintéticos."""

from datetime import date
from pathlib import Path
import tkinter as tk

from caderno import ui
from caderno.vault import create_vault, open_vault
from session_ui_smoke import PASSWORD, _snapshot


def _abort_dialogs(root, timed_out):
    timed_out.append(True)
    for window in root.winfo_children():
        if isinstance(window, tk.Toplevel):
            window.destroy()


def _exercise_attachment_modal(app, trigger, answer):
    """Dirige o modal real com timeout e devolve falhas de callbacks ao ensaio."""
    root = app.root
    root.update()
    answers = []

    def respond():
        dialog = app._attachment_dialog
        if dialog is None:
            return
        try:
            assert root.grab_current() is dialog.window
            dialog.window.focus_force()
            dialog.window.update()
            answer(dialog)
            answers.append(True)
        except Exception as error:
            answers.append(error)
            if dialog.window.winfo_exists():
                dialog.cancel()

    timer = root.after(100, respond)
    timeout = root.after(4000, app._dismiss_attachment_dialog)
    try:
        trigger()
    finally:
        root.after_cancel(timer)
        root.after_cancel(timeout)
    if answers and isinstance(answers[0], Exception):
        raise answers[0]
    assert answers == [True] and root.grab_current() is None
    assert app._attachment_dialog is None


def check_attachment_preview(app, route):
    """Clica na miniatura, testa resolução e garante que o Tk libere a foto ao sair."""
    row = app.attachment_list.winfo_children()[0]
    thumbnail = row.winfo_children()[0]
    images = set(app.root.image_names())
    draft = app.body_editor.get("1.0", "end-1c")
    pending = app._has_pending_changes()

    def answer(dialog):
        assert isinstance(dialog, ui.ImagePreviewDialog)
        assert dialog.photo.width() == 480 and dialog.photo.height() == 240
        if route == "escape":
            dialog.window.event_generate("<Escape>", when="now")
        elif route == "window":
            dialog.window.tk.call(dialog.window.protocol("WM_DELETE_WINDOW"))
        elif route == "quit":
            dialog.window.event_generate("<Command-q>", when="now")
        else:
            dialog.close_button.invoke()
        assert dialog.photo is None

    _exercise_attachment_modal(app, lambda: thumbnail.event_generate("<Button-1>"), answer)
    assert app.body_editor.get("1.0", "end-1c") == draft
    assert app._has_pending_changes() == pending
    assert set(app.root.image_names()) == images


def exercise_stored_attachment(app):
    """Testa anexos reabertos, cancelamento da remoção e descarte do rascunho."""
    saved = tuple(app.editor_attachments)
    _assert_packaged_attachment_names(saved)
    for route in ("window", "button"):
        check_attachment_preview(app, route)
    row = app.attachment_list.winfo_children()[0]
    remove = next(widget for widget in row.winfo_children() if isinstance(widget, tk.Button) and widget.cget("text") == "Remover")
    for key in ("<Escape>", "<Return>"):
        _exercise_attachment_modal(app, remove.invoke, lambda dialog: dialog.window.event_generate(key))
        assert tuple(app.editor_attachments) == saved and not app._has_pending_changes()
    _exercise_attachment_modal(app, remove.invoke, lambda dialog: dialog.cancel_button.invoke())
    assert tuple(app.editor_attachments) == saved
    _exercise_attachment_modal(
        app, remove.invoke, lambda dialog: dialog.window.tk.call(dialog.window.protocol("WM_DELETE_WINDOW")),
    )
    assert tuple(app.editor_attachments) == saved and not app._has_pending_changes()
    _exercise_attachment_modal(app, remove.invoke, lambda dialog: dialog.confirm_button.invoke())
    assert tuple(app.editor_attachments) == saved[1:] and app._has_pending_changes()
    assert app.session.snapshot.attachments == saved
    app.discard_editor_changes()
    assert tuple(app.editor_attachments) == saved and not app._has_pending_changes()
    app.body_editor.insert("end-1c", " rascunho sintético")
    original, prompts = ui.ask_unsaved_changes, []

    def cancel(_parent):
        assert app.root.grab_current() is None
        prompts.append(True)
        return "cancel"

    ui.ask_unsaved_changes = cancel
    try:
        check_attachment_preview(app, "quit")
        assert prompts == [True] and app.session is not None
    finally:
        ui.ask_unsaved_changes = original
        app.discard_editor_changes()


def _assert_packaged_attachment_names(attachments):
    """Confirma os anexos sintéticos adicionados pelo smoke test empacotado."""
    names = tuple(item.name for item in attachments)
    assert names == ("synthetic-image.png", "imagem-colada.png")


def _check_button_hover(button, *parts):
    """Simula a passagem da seta e verifica o fundo de todo o botão na janela real."""
    original = button.cget("bg")
    assert button.cget("cursor") == ui.CLICKABLE_CURSOR
    assert all(
        not part.cget("cursor") or part.cget("cursor") == ui.CLICKABLE_CURSOR
        for part in parts
    )
    button.event_generate("<Enter>", x=1, y=1)
    active = button.cget("activebackground")
    assert active != original
    assert all(widget.cget("bg") == active for widget in (button, *parts))
    if parts:
        button.event_generate("<Leave>", x=button.winfo_width() // 2, y=button.winfo_height() // 2)
        assert all(widget.cget("bg") == active for widget in (button, *parts))
    button.event_generate("<Leave>", x=-1, y=-1)
    assert all(widget.cget("bg") == original for widget in (button, *parts))


def _check_calendar_counts(app):
    """Confere a grade compacta de seis semanas e o clique no total ao lado do dia."""
    first = date(2026, 3, 1)
    last = first.replace(day=31)
    counts = {first.replace(day=day): day * 10 for day in range(1, 32)}
    results = []
    dialog = ui.CalendarDialog(app.root, first, counts, last, results.append)
    try:
        dialog.window.update()
        assert dialog.clear_button.winfo_height() >= dialog.clear_button.winfo_reqheight()
        button = dialog.day_buttons[31]
        assert button.cget("text") == "✓ 31"
        assert dialog.window.winfo_height() == ui.THEME.layout.calendar_dialog_size[1]
        line, = button.winfo_children()
        day, counter = line.winfo_children()
        assert day.cget("text") == "✓ 31 · "
        assert day.winfo_x() + day.winfo_width() == counter.winfo_x()
        assert day.winfo_y() == counter.winfo_y()
        assert line.winfo_width() <= button.winfo_width()
        assert button.winfo_y() + button.winfo_height() <= dialog.days_panel.winfo_height()
        assert counter.cget("text") == "310"
        assert counter.cget("fg") == ui.THEME.calendar_count
        assert counter.winfo_height() >= counter.winfo_reqheight()
        _check_button_hover(button, line, day, counter)
        clear = dialog.clear_button
        clear.configure(state="disabled")
        clear.event_generate("<Enter>")
        assert clear.cget("bg") == ui.THEME.secondary_button.background
        clear.event_generate("<Leave>", x=-1, y=-1)
        clear.configure(state="normal")
        _check_button_hover(clear)
        counter.event_generate("<Button-1>")
        assert results == [("date", last)]
    finally:
        if dialog.window.winfo_exists():
            dialog.cancel()


def _calendar_action(app, action, selected_date):
    complete = tk.BooleanVar(app.root, value=False)
    dialogs = []
    original = ui.ask_calendar

    def show(parent, month, counts, selected, callback):
        def finish(result):
            try:
                callback(result)
            finally:
                complete.set(True)

        dialog = ui.CalendarDialog(parent, month, counts, selected, finish)
        dialogs.append(dialog)
        if action == "select":
            dialog.previous_button.invoke()
            dialog.next_button.invoke()
            command = dialog.day_buttons[selected_date.day].invoke
        else:
            command = dialog.clear_button.invoke if action == "clear" else dialog.cancel
        dialog.window.after(30, command)

    timed_out = []
    timer = app.root.after(5000, lambda: (_abort_dialogs(app.root, timed_out), complete.set(True)))
    try:
        ui.ask_calendar = show
        app.choose_calendar()
        app.root.wait_variable(complete)
        app.root.update()
        assert not timed_out, f"timeout no calendário: {action}"
        assert dialogs and not dialogs[-1].window.winfo_exists()
        assert app.root.grab_current() is None
    finally:
        ui.ask_calendar = original
        app.root.after_cancel(timer)


def exercise_calendar(app):
    """Aplica, cancela e limpa data; eventos pendentes não podem apagar o rascunho."""
    _check_calendar_counts(app)
    entry = app._active_entry()
    selected_date = ui.local_created_date(entry)
    original_body = app.body_editor.get("1.0", "end-1c")
    app.body_editor.insert("end-1c", "\nrascunho de calendário")
    draft = app.body_editor.get("1.0", "end-1c")
    editor = app.body_editor
    prompts = []
    original = ui.ask_unsaved_changes
    ui.ask_unsaved_changes = lambda *_args: (prompts.append(True), "cancel")[1]
    try:
        for action in ("select", "cancel", "clear"):
            _calendar_action(app, action, selected_date)
            expected_date = None if action == "clear" else selected_date
            assert app.created_date_filter == expected_date
            assert app.active_entry_id == entry["id"]
            assert app.body_editor is editor
            assert editor.get("1.0", "end-1c") == draft
            assert not prompts, "filtrar a lista abriu confirmação de rascunho"
        app.note_list.event_generate("<<ListboxSelect>>", when="tail")
        app.set_search_query("sintético")
        app.sort_mode = "title_asc"
        app._populate_note_list()
        app.root.update()
        assert editor.get("1.0", "end-1c") == draft and app.body_editor is editor
        assert not prompts
    finally:
        ui.ask_unsaved_changes = original
        app.set_search_query("")
        app.sort_mode = ui.DEFAULT_SORT_MODE
        app._populate_note_list()
    editor.delete("1.0", "end")
    editor.insert("1.0", original_body)


def _answer_close_dialog(app, choice):
    dialog = ui.UnsavedChangesDialog(app.root)
    assert app.close_app() is False, "fechamento reentrante deve ser recusado"
    keys = {"save": "<Return>", "discard": "<Command-BackSpace>", "cancel": "<Escape>"}
    timer = dialog.window.after(3000, lambda: dialog.choose("timeout"))
    dialog.window.after(30, lambda: dialog.window.event_generate(keys[choice], when="now"))
    app.root.wait_window(dialog.window)
    assert dialog.result == choice, f"modal não respondeu: {choice}"
    app.root.after_cancel(timer)
    return dialog.result


def _invoke_close_route(app, route):
    if route == "window":
        app.root.tk.call(app.root.protocol("WM_DELETE_WINDOW"))
    elif route == "menu":
        app.root.tk.call("::tk::mac::Quit")
    else:
        app.root.focus_force()
        app.root.update()
        app.root.event_generate("<Command-q>", when="now")


def _close_case(path, route, choice):
    root = tk.Tk()
    callback_errors = []
    root.report_callback_exception = lambda _kind, error, _trace: callback_errors.append(str(error))
    app = ui.CadernoApp(root)
    app.restore_last_vault = lambda: None
    app._activate(open_vault(path, PASSWORD))
    root.update()
    original_body = app.body_editor.get("1.0", "end-1c")
    app.body_editor.insert("end-1c", " synthetic-close-draft")
    draft = app.body_editor.get("1.0", "end-1c")
    original = ui.ask_unsaved_changes
    calls = []

    def answer(_parent):
        calls.append(True)
        return _answer_close_dialog(app, choice)

    ui.ask_unsaved_changes = answer
    try:
        _invoke_close_route(app, route)
        assert not callback_errors, callback_errors
        assert len(calls) == 1
        if choice == "cancel":
            assert app.session is not None and root.winfo_exists()
            assert app.body_editor.get("1.0", "end-1c") == draft
        else:
            assert app.session is None
        reopened = open_vault(path, PASSWORD)
        try:
            expected = draft if choice == "save" else original_body
            assert reopened.snapshot.document["entries"][0]["body_markdown"] == expected
        finally:
            reopened.close()
    finally:
        ui.ask_unsaved_changes = original
        if app.session is not None:
            app.session.close()
            root.destroy()


def exercise_close_routes(profile):
    """Testa callbacks de janela/menu e evento Tk de ⌘Q; não simula teclado físico."""
    folder = Path(profile) / "close-routes"
    folder.mkdir(mode=0o700)
    baseline = folder / "baseline.cpv"
    create_vault(baseline, PASSWORD, _snapshot("close")).close()
    ciphertext = baseline.read_bytes()
    for route in ("window", "menu", "shortcut"):
        for choice in ("save", "discard", "cancel"):
            path = folder / f"{route}-{choice}.cpv"
            path.write_bytes(ciphertext)
            path.chmod(0o600)
            _close_case(path, route, choice)
