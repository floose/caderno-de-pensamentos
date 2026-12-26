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


def _check_button_hover(button, *parts):
    """Simula a passagem da seta e verifica o fundo de todo o botão na janela real."""
    original = button.cget("bg")
    assert button.cget("cursor") == "arrow"
    assert all(not part.cget("cursor") or part.cget("cursor") == "arrow" for part in parts)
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
