from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import Mock

from caderno import ui
from caderno.vault import VaultSnapshot
from test_ui import FakeTextField
from test_ui_notes import FakeNoteList


def note(identifier, created_at, *, collection="collection-a", tag="idea", favorite=False):
    return {
        "id": identifier, "title": identifier, "body_markdown": "synthetic",
        "collection_id": collection, "tags": [tag], "created_at": created_at,
        "updated_at": created_at, "published_at": None, "favorite": favorite,
        "attachments": [],
    }


def test_calendar_date_uses_local_day_for_utc_timestamp():
    entry = note("cross-midnight", "2026-12-31T23:30:00Z")

    expected = datetime.fromisoformat("2026-12-31T23:30:00+00:00").astimezone().date()

    assert ui.local_created_date(entry) == expected


def test_calendar_date_filter_combines_with_existing_note_filters():
    target = date(2026, 10, 30)
    document = {
        "collections": [{"id": "collection-a", "name": "A"}],
        "entries": [
            note("wanted", "2026-10-30T10:00:00Z", favorite=True),
            note("wrong-day", "2026-10-29T10:00:00Z", favorite=True),
            note("not-favorite", "2026-10-30T11:00:00Z"),
        ],
    }
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.session = SimpleNamespace(snapshot=VaultSnapshot(document))
    app.created_date_filter = target
    app.collection_filter_id = "collection-a"
    app.tag_filter = "idea"
    app.favorites_only = True
    app.search_query = "synthetic"
    app.sort_mode = ui.DEFAULT_SORT_MODE

    assert [entry["id"] for entry in app._matching_entries()] == ["wanted"]


def test_calendar_filter_updates_list_without_replacing_active_draft(monkeypatch):
    chosen = date(2026, 10, 30)
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = object()
    app.session = SimpleNamespace(snapshot=SimpleNamespace(document={
        "entries": [note("synthetic", "2026-10-30T10:00:00Z")],
    }))
    app.active_entry_id = "synthetic"
    app.created_date_filter = None
    app.collection_filter_id = None
    app.tag_filter = None
    app.favorites_only = False
    app.body_editor = FakeTextField()
    app.body_editor.insert("1.0", "draft unchanged")
    app.calendar_button = Mock()
    app.filter_button = Mock()
    app.sort_mode = ui.DEFAULT_SORT_MODE
    app.search_query = ""
    app.note_list = FakeNoteList()
    app.note_entry_ids = []
    app.session.snapshot.document["collections"] = [{"id": "collection-a", "name": "A"}]
    monkeypatch.setattr(
        ui, "ask_calendar",
        lambda _parent, _month, _counts, _selected, callback: callback(("date", chosen)),
    )

    app.choose_calendar()

    assert app.created_date_filter == chosen
    assert app.body_editor.get() == "draft unchanged"
    assert app.note_entry_ids == ["synthetic"]
    assert app.note_list.items == ["synthetic"]


def test_calendar_month_navigation_handles_year_boundaries():
    dialog = ui.CalendarDialog.__new__(ui.CalendarDialog)
    dialog.month = date(2026, 12, 1)
    dialog._render_days = Mock()

    dialog._shift_month(1)
    assert dialog.month == date(2027, 1, 1)
    dialog._shift_month(-1)
    assert dialog.month == date(2026, 12, 1)


def test_calendar_uses_latest_note_or_today_for_empty_vault():
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.active_entry_id = None
    app.session = SimpleNamespace(snapshot=SimpleNamespace(document={"entries": []}))
    assert app._calendar_initial_date([]) == date.today()

    latest = note("latest", "2026-10-31T23:30:00Z")
    assert app._calendar_initial_date([latest]) == ui.local_created_date(latest)


def test_calendar_reopens_on_active_date_filter_month():
    selected = date(2026, 3, 12)
    active = note("active", "2026-10-30T10:00:00Z")
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.active_entry_id = "active"
    app.created_date_filter = selected
    app.session = SimpleNamespace(snapshot=SimpleNamespace(document={"entries": [active]}))

    assert app._calendar_initial_date([active]) == selected


def test_calendar_selection_completes_once_and_releases_grab_before_destroy():
    dialog = ui.CalendarDialog.__new__(ui.CalendarDialog)
    dialog.completed = False
    callback = Mock()
    dialog.on_result = callback
    dialog.window = Mock()
    dialog.window.winfo_exists.return_value = True
    dialog.window.destroy.side_effect = lambda: dialog.window.grab_release.assert_called_once_with()

    chosen = date(2026, 10, 30)
    dialog.choose(chosen)
    dialog.choose(chosen)

    dialog.window.grab_release.assert_called_once_with()
    dialog.window.destroy.assert_called_once_with()
    callback.assert_called_once_with(("date", chosen))
    assert dialog.completed


def test_calendar_cancel_completes_with_none_and_releases_grab():
    dialog = ui.CalendarDialog.__new__(ui.CalendarDialog)
    dialog.completed = False
    callback = Mock()
    dialog.on_result = callback
    dialog.window = Mock()
    dialog.window.winfo_exists.return_value = True
    dialog.window.destroy.side_effect = lambda: dialog.window.grab_release.assert_called_once_with()

    dialog.cancel()

    assert dialog.result is None
    dialog.window.grab_release.assert_called_once_with()
    dialog.window.destroy.assert_called_once_with()
    callback.assert_called_once_with(None)


def test_calendar_clear_returns_explicit_clear_action():
    dialog = ui.CalendarDialog.__new__(ui.CalendarDialog)
    dialog.completed = False
    callback = Mock()
    dialog.on_result = callback
    dialog.window = Mock()
    dialog.window.winfo_exists.return_value = True

    dialog.clear()

    callback.assert_called_once_with(("clear", None))
    dialog.window.destroy.assert_called_once_with()
