"""Regressões do ciclo de sessão; somente cofres e dados sintéticos."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from caderno import ui
from caderno.vault import create_vault
from test_ui_notes import app_for_saved_note, vault_with_attached_note


def _app_with_retained_data(tmp_path):
    session, _image = vault_with_attached_note(tmp_path / "first.cpv")
    app = app_for_saved_note(session)
    app.attachment_photo_refs = [object()]
    app.collection_options = [("general", "Geral")]
    app.note_entry_ids = ["entry-note"]
    app.body_preview = object()
    return app, session


def _assert_released(app):
    assert app.editor_attachments == []
    assert app.saved_editor_attachments == ()
    assert app.attachment_photo_refs == []
    assert app.collection_options == []
    assert app.collection_id_by_label == {}
    assert app.note_entry_ids == []
    assert app.saved_title == app.saved_body == ""
    assert app.saved_tags == []
    assert app.saved_collection_id is None
    assert not app.editor_metadata_ready
    assert app.title_entry is app.body_editor is app.body_preview is None
    assert app.tags_entry is app.collection_choice is None


def test_close_releases_ui_data_and_real_session_secrets(tmp_path):
    app, session = _app_with_retained_data(tmp_path)

    assert app.close_vault()

    _assert_released(app)
    assert app.session is None
    assert session._closed
    assert session._key is session._salt is session._snapshot is None
    app.show_locked.assert_called_once_with()


def test_switch_releases_old_data_before_rendering_new_session(tmp_path):
    app, previous = _app_with_retained_data(tmp_path)
    candidate = create_vault(tmp_path / "second.cpv", "synthetic-password", previous.snapshot)

    def render_new(session):
        _assert_released(app)
        assert session is candidate and app.session is candidate
        assert previous._closed
        app._initialize_editor_attachments(None)
        app.saved_title = "Nova sessão sintética"

    app.show_unlocked = Mock(side_effect=render_new)
    try:
        app._activate(candidate)
        assert app.saved_title == "Nova sessão sintética"
        assert not candidate._closed
    finally:
        candidate.close()


@pytest.mark.parametrize("action", ["close", "switch", "wrong-password"])
def test_cancel_or_authentication_failure_preserves_active_references(tmp_path, monkeypatch, action):
    app, session = _app_with_retained_data(tmp_path)
    app.body_editor.value += " rascunho sintético"
    retained = dict(vars(app))
    candidate = Mock()
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda *_args: "cancel")
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "synthetic-password")
    monkeypatch.setattr(ui, "show_alert", Mock())
    opener = Mock(return_value=candidate)
    if action == "wrong-password":
        opener.side_effect = ValueError("falha sintética")
    monkeypatch.setattr(ui, "open_vault", opener)
    try:
        if action == "close":
            assert not app.close_vault()
        else:
            app.unlock(Path(tmp_path / "second.cpv"))
        for name, value in retained.items():
            assert getattr(app, name) is value
        assert not session._closed
        if action == "switch":
            candidate.close.assert_called_once_with()
    finally:
        session.close()
