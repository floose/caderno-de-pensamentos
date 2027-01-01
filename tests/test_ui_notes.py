from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from caderno import ui
from caderno.markdown_export import export_markdown_note
from caderno.vault import (
    CapacityExceededError, DurabilityUncertainError, VaultAttachment, VaultSnapshot, create_vault, open_vault,
)
from caderno.vault import api as vault_api


class FakeEntry:
    def __init__(self, value=""):
        self.value = value

    def get(self, *_args):
        return self.value

    def focus_set(self):
        pass


class FakeBody(FakeEntry):
    pass


class FakeNoteList:
    def __init__(self):
        self.items = []
        self.selection = ()

    def delete(self, *_args):
        self.items.clear()
        self.selection = ()

    def insert(self, _index, value):
        self.items.append(value)

    def selection_set(self, index):
        self.selection = (index,)

    def see(self, *_args):
        pass

    def curselection(self):
        return self.selection


def search_app():
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.session = SimpleNamespace(snapshot=SimpleNamespace(document={
        "collections": [{"id": "collection-ideas", "name": "Ideias"}],
        "entries": [
            {
                "id": "entry-art", "title": "Aquarela", "body_markdown": "Planejar canal",
                "collection_id": "collection-ideas", "tags": ["desenho", "tela"],
                "favorite": True,
                "created_at": "2026-10-28T10:00:00Z",
                "updated_at": "2026-10-30T10:00:00Z",
            },
            {
                "id": "entry-archive", "title": "Arquivo antigo", "body_markdown": "Lembranças",
                "collection_id": "collection-ideas", "tags": ["memória"],
                "favorite": False,
                "created_at": "2026-10-29T10:00:00Z",
                "updated_at": "2026-10-29T10:00:00Z",
            },
        ],
    }))
    app.search_query = ""
    app.collection_filter_id = None
    app.tag_filter = None
    app.sort_mode = ui.DEFAULT_SORT_MODE
    app.favorites_only = False
    app.active_entry_id = "entry-art"
    app.note_entry_ids = []
    app.note_list = FakeNoteList()
    app.title_entry = FakeEntry("rascunho não salvo")
    app.body_editor = FakeBody("corpo em edição")
    return app


def test_clicking_sidebar_collection_filters_and_reclick_clears_without_losing_draft(
    monkeypatch,
):
    app = search_app()
    document = app.session.snapshot.document
    document["collections"].append({"id": "collection-archive", "name": "Arquivo"})
    document["entries"][1]["collection_id"] = "collection-archive"
    app.collection_items = Mock()
    app.collection_items.winfo_children.return_value = []
    app.filter_button = Mock()
    app.root = Mock()
    labels = []
    menus = []

    def menu_factory(*_args, **_options):
        menu = Mock()
        menu.commands = []
        menu.add_command = lambda **options: menu.commands.append(options)
        menus.append(menu)
        return menu

    def label_factory(*_args, **options):
        label = FakeEntry()
        label.options = options
        label.bindings = {}
        label.pack = Mock()
        label.bind = lambda event, callback: label.bindings.update({event: callback})
        label.configure = Mock()
        labels.append(label)
        return label

    monkeypatch.setattr(ui.tk, "Label", label_factory)
    monkeypatch.setattr(ui.tk, "Menu", menu_factory)
    app.rename_collection = Mock(return_value=True)
    app.new_entry = Mock()
    app._render_collection_list()

    archive = labels[1]
    assert archive.options["cursor"] == ui.CLICKABLE_CURSOR
    assert archive.bindings["<Button-1>"](None) == "break"
    assert app.collection_filter_id == "collection-archive"
    assert app.note_entry_ids == ["entry-archive"]
    assert app.title_entry.value == "rascunho não salvo"
    assert app.body_editor.value == "corpo em edição"
    assert labels[-1].options["bg"] == ui.THEME.selected_navigation_background

    assert labels[-1].bindings["<Button-1>"](None) == "break"
    assert app.collection_filter_id is None
    assert app.note_entry_ids == ["entry-art", "entry-archive"]
    assert app.filter_button.configure.call_args.kwargs == {"text": "Filtrar ▾"}
    event = Mock(x_root=120, y_root=240)
    assert archive.bindings["<Button-3>"](event) == "break"
    assert menus[0].tk_popup.call_args.args == (120, 240)
    assert [command["label"] for command in menus[0].commands] == [
        "Renomear", "Nova nota nesta coleção",
    ]
    menus[0].commands[0]["command"]()
    app.rename_collection.assert_called_once_with("collection-archive")
    menus[0].commands[1]["command"]()
    app.new_entry.assert_called_once_with("collection-archive")


def test_sidebar_collection_rename_persists_name_and_preserves_id(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-rename-collection.cpv"
    snapshot = VaultSnapshot({
        "schema_version": 1,
        "collections": [
            {"id": "collection-general", "name": "Geral"},
            {"id": "collection-project", "name": "Projetos"},
        ],
        "attachments": [],
        "entries": [{
            "id": "entry-synthetic", "title": "Nota", "body_markdown": "Texto.",
            "collection_id": "collection-project", "tags": [],
            "created_at": "2026-10-24T09:00:00Z", "updated_at": "2026-10-24T09:00:00Z",
            "published_at": None, "favorite": False, "attachments": [],
        }],
    })
    session = create_vault(path, "synthetic-password", snapshot)
    app = app_with_editor(session)
    app.collection_items = Mock()
    app.collection_items.winfo_children.return_value = []
    app.collection_filter_id = None
    app._render_collection_list = Mock()
    monkeypatch.setattr(ui, "ask_text", Mock(return_value=" Trabalho "))
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app.rename_collection("collection-project")

    collection = next(
        item for item in session.snapshot.document["collections"]
        if item["id"] == "collection-project"
    )
    assert collection["name"] == "Trabalho"
    assert session.snapshot.document["entries"][0]["collection_id"] == "collection-project"
    reopened = open_vault(path, "synthetic-password")
    assert reopened.snapshot.document["collections"][1]["name"] == "Trabalho"
    assert reopened.snapshot.document["entries"][0]["collection_id"] == "collection-project"
    reopened.close()
    session.close()


def test_rename_collection_rejects_duplicate_and_cancel_preserves_name(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-duplicate-collection.cpv"
    snapshot = VaultSnapshot({
        "schema_version": 1,
        "collections": [
            {"id": "collection-general", "name": "Geral"},
            {"id": "collection-project", "name": "Projetos"},
        ],
        "attachments": [], "entries": [],
    })
    session = create_vault(path, "synthetic-password", snapshot)
    app = app_with_editor(session)
    ask_name = Mock(side_effect=(" geral ", None))
    alert = Mock()
    monkeypatch.setattr(ui, "ask_text", ask_name)
    monkeypatch.setattr(ui, "show_alert", alert)

    assert not app.rename_collection("collection-project")
    alert.assert_called_once_with(
        app.root, "Coleção existente", "Já existe uma coleção chamada “geral”.",
    )
    assert not app.rename_collection("collection-project")
    assert session.snapshot.document["collections"][1]["name"] == "Projetos"
    session.close()


def test_new_entry_from_collection_context_menu_uses_requested_collection(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.session = Mock()
    app._confirm_pending_changes = Mock(return_value=True)
    app._editor_metadata = Mock(return_value=("collection-current", []))
    app.refresh_notes = Mock()
    app.title_entry = Mock()
    app.focus_mode = False

    app.new_entry("collection-target")

    assert app.new_entry_collection_id == "collection-target"
    assert app.active_entry_id is None
    app._editor_metadata.assert_not_called()
    app.refresh_notes.assert_called_once_with()
    app.title_entry.focus_set.assert_called_once_with()


def test_image_thumbnail_uses_clickable_cursor_and_opens_preview(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app._preview_attachment = Mock(return_value="break")
    row, photo = object(), object()
    attachment = VaultAttachment("one", "synthetic.png", "image/png", b"synthetic")
    thumbnail = FakeEntry()
    thumbnail.options = {}
    thumbnail.bindings = {}
    thumbnail.pack = Mock()
    thumbnail.bind = lambda event, callback: thumbnail.bindings.update({event: callback})

    def label_factory(_parent, **options):
        thumbnail.options = options
        return thumbnail

    monkeypatch.setattr(ui.tk, "Label", label_factory)

    ui.CadernoApp._add_thumbnail(app, row, photo, attachment)

    assert thumbnail.options["cursor"] == ui.CLICKABLE_CURSOR
    assert thumbnail.bindings["<Button-1>"](None) == "break"
    app._preview_attachment.assert_called_once_with(attachment)


def app_with_editor(session):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = object()
    app.session = session
    app.active_entry_id = None
    app.saved_title = ""
    app.saved_body = ""
    initial_collection = session.snapshot.document["collections"][0]["id"]
    app.collection_choice = FakeEntry(initial_collection)
    app.collection_id_by_label = {initial_collection: initial_collection}
    app.tags_entry = FakeEntry()
    app.saved_collection_id = initial_collection
    app.saved_tags = []
    app.favorite_choice = False
    app.saved_favorite = False
    app.favorite_button = Mock()
    app.focus_mode = False
    app._focus_pack_info = {}
    app.editor_metadata_ready = True
    app.title_entry = FakeEntry()
    app.body_editor = FakeBody()
    app.editor_attachments = []
    app.saved_editor_attachments = ()
    app._sync_saved_editor = Mock()
    app.refresh_notes = Mock()
    app.show_locked = Mock()
    app._activate = ui.CadernoApp._activate.__get__(app)

    def display_unlocked(_session):
        entry = app._active_entry()
        app.title_entry = FakeEntry(entry["title"] if entry else "")
        app.body_editor = FakeBody(entry["body_markdown"] if entry else "")
        app.saved_title, app.saved_body = app.title_entry.value, app.body_editor.value

    app.show_unlocked = Mock(side_effect=display_unlocked)
    app._remember_path = Mock()
    return app


def vault_with_attached_note(path):
    image_bytes = (Path(__file__).parent / "fixtures" / "pixel.png").read_bytes()
    snapshot = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "general", "name": "Geral"}],
        "attachments": [{
            "id": "attachment-note", "entry_id": "entry-note",
            "filename": "pixel.png", "media_type": "image/png",
        }],
        "entries": [{
            "id": "entry-note", "title": "Nota sintética", "body_markdown": "Conteúdo",
            "collection_id": "general", "tags": [],
            "created_at": "2026-10-24T09:00:00Z", "updated_at": "2026-10-24T09:00:00Z",
            "published_at": None, "favorite": False, "attachments": ["attachment-note"],
        }],
    }, [VaultAttachment(
        "attachment-note", "pixel.png", "image/png", image_bytes,
    )])
    return create_vault(path, "synthetic-password", snapshot), image_bytes


def app_for_saved_note(session):
    app = app_with_editor(session)
    app.sort_mode = ui.DEFAULT_SORT_MODE
    app.search_query = ""
    app.collection_filter_id = None
    app.tag_filter = None
    app.favorites_only = False
    entry = session.snapshot.document["entries"][0]
    app.active_entry_id = entry["id"]
    app.title_entry.value = app.saved_title = entry["title"]
    app.body_editor.value = app.saved_body = entry["body_markdown"]
    app.saved_collection_id = entry["collection_id"]
    app.saved_tags = list(entry["tags"])
    app.saved_favorite = app.favorite_choice = entry["favorite"]
    app.editor_attachments = [
        item for item in session.snapshot.attachments
        if item.id in set(entry["attachments"])
    ]
    app.saved_editor_attachments = tuple(app.editor_attachments)
    return app


def test_save_note_adds_image_and_keeps_attachment_bytes_encrypted(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-attachment-edit.cpv"
    session, image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    second = VaultAttachment("attachment-second", "pixel-copia.png", "image/png", image_bytes)
    app.editor_attachments.append(second)
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app._has_pending_changes()
    assert app.save_entry()

    reopened = open_vault(path, "synthetic-password")
    persisted = reopened.snapshot
    entry = persisted.document["entries"][0]
    assert entry["attachments"] == ["attachment-note", "attachment-second"]
    assert {item.id for item in persisted.attachments} == set(entry["attachments"])
    assert persisted.attachments[1].data == image_bytes
    reopened.close()


def test_attachment_save_failure_preserves_pending_draft(tmp_path, monkeypatch):
    session, image_bytes = vault_with_attached_note(tmp_path / "synthetic-attachment-failure.cpv")
    app = app_for_saved_note(session)
    second = VaultAttachment("attachment-pending", "pending.png", "image/png", image_bytes)
    app.editor_attachments.append(second)
    monkeypatch.setattr(ui, "show_alert", Mock())
    monkeypatch.setattr(session, "save", Mock(side_effect=OSError("synthetic failure")))

    assert not app.save_entry()
    assert app.editor_attachments[-1] == second
    assert app._has_pending_changes()


def test_removal_requires_confirmation_and_only_updates_the_selected_draft(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = Mock()
    app._wait_attachment_dialog = Mock()
    app._refresh_attachment_list = Mock()
    original = VaultAttachment("one", "image.png", "image/png", b"first")
    other = VaultAttachment("two", "image.png", "image/png", b"second")
    app.editor_attachments = [original, other]
    app.saved_editor_attachments = (original, other)
    dialog = Mock(result=False)
    prompt = Mock(return_value=dialog)
    monkeypatch.setattr(ui, "ConfirmationDialog", prompt)

    app.remove_image_attachment("two")
    assert prompt.call_args.args[3] == "Remover"
    assert prompt.call_args.kwargs["cancel_by_default"]
    assert app.editor_attachments == [original, other]
    app._refresh_attachment_list.assert_not_called()

    dialog.result = True
    app.remove_image_attachment("two")
    assert app.editor_attachments == [original]
    assert app.saved_editor_attachments == (original, other)
    app._refresh_attachment_list.assert_called_once_with()
    app.remove_image_attachment("two")
    assert prompt.call_count == 2


def test_rename_image_changes_only_the_draft_and_cancel_keeps_original(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = Mock()
    app._refresh_attachment_list = Mock()
    original = VaultAttachment("one", "foto.png", "image/png", b"png-data")
    app.editor_attachments = [original]
    app.saved_editor_attachments = (original,)
    ask = Mock(return_value="campo.png")
    monkeypatch.setattr(ui, "ask_text", ask)

    assert app.rename_image_attachment("one")
    assert app.editor_attachments == [VaultAttachment("one", "campo.png", "image/png", b"png-data")]
    assert app.saved_editor_attachments == (original,)
    assert app._refresh_attachment_list.call_count == 1
    assert ask.call_args.kwargs["action_label"] == "Renomear"
    assert ask.call_args.args[2] == "Informe o novo nome. A extensão será mantida."

    ask.return_value = None
    assert not app.rename_image_attachment("one")
    assert app.editor_attachments[0].name == "campo.png"
    assert app._refresh_attachment_list.call_count == 1


def test_rename_rejects_extension_mismatch_without_changing_draft(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = Mock()
    app._refresh_attachment_list = Mock()
    original = VaultAttachment("one", "foto.png", "image/png", b"png-data")
    app.editor_attachments = [original]
    monkeypatch.setattr(ui, "ask_text", Mock(return_value="campo.jpg"))
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    assert not app.rename_image_attachment("one")
    assert app.editor_attachments == [original]
    app._refresh_attachment_list.assert_not_called()
    alert.assert_called_once()


def test_renamed_attachment_name_is_encrypted_and_persists_after_reopen(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-renamed-attachment.cpv"
    session, image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    monkeypatch.setattr(ui, "ask_text", Mock(return_value="campo.png"))
    monkeypatch.setattr(ui, "show_alert", Mock())
    app._refresh_attachment_list = Mock()

    assert app.rename_image_attachment("attachment-note")
    assert app._has_pending_changes()
    assert app.save_entry()

    reopened = open_vault(path, "synthetic-password")
    persisted = reopened.snapshot
    descriptor = persisted.document["attachments"][0]
    attachment = persisted.attachments[0]
    assert descriptor["filename"] == "campo.png"
    assert descriptor["media_type"] == "image/png"
    assert attachment.name == "campo.png"
    assert attachment.data == image_bytes
    reopened.close()


def test_invalid_preview_keeps_the_draft_and_reports_a_generic_error(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = Mock()
    attachment = VaultAttachment("one", "synthetic.png", "image/png", b"invalid")
    app.editor_attachments = [attachment]
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)
    monkeypatch.setattr(ui, "ImagePreviewDialog", Mock(side_effect=ValueError("decoder")))

    assert app._preview_attachment(attachment) == "break"
    assert app.editor_attachments == [attachment]
    assert app._attachment_dialog is None
    alert.assert_called_once_with(
        app.root, "Imagem indisponível", "Não foi possível exibir a imagem anexada.",
    )


def test_removing_one_notes_attachment_preserves_another_notes_attachment(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-two-note-attachments.cpv"
    image_bytes = (Path(__file__).parent / "fixtures" / "pixel.png").read_bytes()
    second_attachment = VaultAttachment(
        "attachment-other", "other-pixel.png", "image/png", image_bytes,
    )
    snapshot = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "general", "name": "Geral"}],
        "attachments": [
            {"id": "attachment-note", "entry_id": "entry-note",
             "filename": "pixel.png", "media_type": "image/png"},
            {"id": "attachment-other", "entry_id": "entry-other",
             "filename": "other-pixel.png", "media_type": "image/png"},
        ],
        "entries": [
            {"id": "entry-note", "title": "Nota sintética", "body_markdown": "Conteúdo",
             "collection_id": "general", "tags": [], "created_at": "2026-10-24T09:00:00Z",
             "updated_at": "2026-10-24T09:00:00Z", "published_at": None,
             "favorite": False, "attachments": ["attachment-note"]},
            {"id": "entry-other", "title": "Outra nota sintética", "body_markdown": "Outro",
             "collection_id": "general", "tags": [], "created_at": "2026-10-24T09:00:00Z",
             "updated_at": "2026-10-24T09:00:00Z", "published_at": None,
             "favorite": False, "attachments": ["attachment-other"]},
        ],
    }, [
        VaultAttachment("attachment-note", "pixel.png", "image/png", image_bytes),
        second_attachment,
    ])
    session = create_vault(path, "synthetic-password", snapshot)
    app = app_for_saved_note(session)
    app._refresh_attachment_list = Mock()
    monkeypatch.setattr(ui, "ConfirmationDialog", Mock(return_value=Mock(result=True)))
    app._wait_attachment_dialog = Mock()
    app.remove_image_attachment("attachment-note")
    app._refresh_attachment_list.assert_called_once_with()
    assert app.editor_attachments == []
    assert session.snapshot.attachments[0].data == image_bytes
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app.save_entry()

    reopened = open_vault(path, "synthetic-password")
    entries = {item["id"]: item for item in reopened.snapshot.document["entries"]}
    assert entries["entry-note"]["attachments"] == []
    assert entries["entry-other"]["attachments"] == ["attachment-other"]
    assert reopened.snapshot.attachments == (second_attachment,)
    reopened.close()


def bind_real_locked_view(app):
    app.status = Mock()
    app.status_detail = Mock()
    app.new_entry_button = Mock()
    app.collection_add_button = Mock()
    app.welcome_area = Mock()
    app.search_area = Mock()
    app.state_area = Mock()
    app.close_button = Mock()
    app.search_placeholder = "⌕   Buscar notas…"
    app.search_entry = Mock()
    app.filter_button = Mock()
    app.sort_button = Mock()
    app.sort_mode = ui.DEFAULT_SORT_MODE
    app.render_state = Mock()
    app.show_locked = ui.CadernoApp.show_locked.__get__(app)


def test_note_create_edit_close_and_reopen_persist_in_real_vault(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-notes.cpv"
    image_bytes = (Path(__file__).parent / "fixtures" / "pixel.png").read_bytes()
    initial = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-synthetic", "name": "Geral"}],
        "attachments": [{
            "id": "attachment-synthetic", "entry_id": "entry-synthetic",
            "filename": "pixel.png", "media_type": "image/png",
        }],
        "entries": [{
            "id": "entry-synthetic", "title": "Nota com anexo", "body_markdown": "Exemplo.",
            "collection_id": "collection-synthetic", "tags": [],
            "created_at": "2026-10-24T09:00:00Z", "updated_at": "2026-10-24T09:00:00Z",
            "published_at": None, "favorite": False, "attachments": ["attachment-synthetic"],
        }],
    }, (VaultAttachment(
        id="attachment-synthetic", name="pixel.png", media_type="image/png", data=image_bytes,
    ),))
    session = create_vault(path, "synthetic-password", initial)
    app = app_with_editor(session)
    monkeypatch.setattr(ui, "show_alert", Mock())
    monkeypatch.setattr(ui, "show_alert", Mock())

    app.title_entry.value = "Nota sintética"
    app.body_editor.value = "Primeira versão"
    app.tags_entry.value = "#ensaio, #macOS"
    assert app.save_entry()
    entry_id = app.active_entry_id

    app.title_entry.value = "Nota editada"
    app.body_editor.value = "Conteúdo atualizado"
    assert app.active_entry_id == entry_id
    unsaved_prompt = Mock(return_value="save")
    monkeypatch.setattr(ui, "ask_unsaved_changes", unsaved_prompt)
    assert app.close_vault()
    unsaved_prompt.assert_called_once_with(app.root)

    reopened = open_vault(path, "synthetic-password")
    persisted = reopened.snapshot
    entries = {entry["id"]: entry for entry in persisted.document["entries"]}
    entry = entries[entry_id]
    assert entry["id"] == entry_id
    assert entry["title"] == "Nota editada"
    assert entry["body_markdown"] == "Conteúdo atualizado"
    assert entry["tags"] == ["ensaio", "macOS"]
    assert entries["entry-synthetic"]["attachments"] == ["attachment-synthetic"]
    assert persisted.attachments[0].data == image_bytes
    reopened.close()

    monkeypatch.setenv("CADERNO_UI_TEST_PROFILE", str(tmp_path))
    errors = Mock()
    monkeypatch.setattr(ui, "show_alert", errors)
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "wrong-synthetic-password")
    app.unlock(path)
    assert app.session is None
    assert "wrong-synthetic-password" not in errors.call_args.args[2]

    monkeypatch.setattr(ui, "ask_password", lambda *_args: "synthetic-password")
    app.unlock(path)
    assert app.session.snapshot.document["entries"]
    app._remember_path.assert_called_once_with(path)
    assert app.close_vault()


def test_delete_note_removes_linked_attachment_and_persists(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-delete.cpv"
    session, image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.refresh_notes = Mock()
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: True)

    assert app.delete_entry()

    assert app.active_entry_id is None
    assert session.snapshot.document["entries"] == []
    assert session.snapshot.document["attachments"] == []
    assert session.snapshot.attachments == ()
    reopened = open_vault(path, "synthetic-password")
    assert reopened.snapshot.document["entries"] == []
    assert reopened.snapshot.attachments == ()
    assert image_bytes not in path.read_bytes()
    reopened.close()


def test_delete_note_resolves_pending_draft_and_cancel_preserves_it(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-delete-pending.cpv"
    session, _image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.refresh_notes = Mock()
    app.title_entry.value = "Título alterado"
    prompt = Mock(return_value="cancel")
    confirmation = Mock(return_value=True)
    monkeypatch.setattr(ui, "ask_unsaved_changes", prompt)
    monkeypatch.setattr(ui, "ask_confirmation", confirmation)

    assert not app.delete_entry()

    prompt.assert_called_once_with(app.root)
    confirmation.assert_not_called()
    assert app._active_entry()["title"] == "Nota sintética"
    assert app.title_entry.value == "Título alterado"


def test_delete_note_can_save_pending_draft_before_confirmed_deletion(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-delete-save-draft.cpv"
    session, _image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.refresh_notes = Mock()
    app.title_entry.value = "Título alterado"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "save")
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: True)

    assert app.delete_entry()

    reopened = open_vault(path, "synthetic-password")
    assert reopened.snapshot.document["entries"] == []
    assert reopened.snapshot.attachments == ()
    reopened.close()


def test_delete_note_can_discard_pending_draft_before_confirmed_deletion(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-delete-discard-draft.cpv"
    session, _image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.refresh_notes = Mock()
    app.title_entry.value = "Título temporário"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "discard")
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: True)

    assert app.delete_entry()

    reopened = open_vault(path, "synthetic-password")
    assert reopened.snapshot.document["entries"] == []
    assert reopened.snapshot.attachments == ()
    reopened.close()


def test_delete_note_cancellation_leaves_saved_entry_and_attachment(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-delete-confirm-cancel.cpv"
    session, image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.refresh_notes = Mock()
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: False)

    assert not app.delete_entry()

    assert app.active_entry_id == "entry-note"
    assert session.snapshot.document["entries"][0]["id"] == "entry-note"
    assert session.snapshot.attachments[0].data == image_bytes
    assert not app._has_pending_changes()


def test_delete_note_requires_confirmation_and_save_failure_preserves_note(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-delete-failure.cpv"
    session, _image_bytes = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.refresh_notes = Mock()
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: True)
    alerts = Mock()
    monkeypatch.setattr(ui, "show_alert", alerts)
    original_snapshot = session.snapshot
    monkeypatch.setattr(session, "save", Mock(side_effect=OSError("synthetic failure")))

    assert not app.delete_entry()

    assert app.active_entry_id == "entry-note"
    assert session.snapshot == original_snapshot
    reopened = open_vault(path, "synthetic-password")
    assert reopened.snapshot.document["entries"][0]["id"] == "entry-note"
    reopened.close()
    alerts.assert_called_once()

def test_close_base_resolves_new_unsaved_note_without_orphaning_state(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-close-new-note.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    bind_real_locked_view(app)
    app.title_entry.value = "Rascunho novo"
    app.body_editor.value = "Texto ainda não salvo"
    decisions = Mock(return_value="save")
    monkeypatch.setattr(ui, "ask_unsaved_changes", decisions)

    assert app.close_vault()

    decisions.assert_called_once_with(app.root)
    assert app.session is None
    assert app.title_entry is None and app.body_editor is None
    assert app.active_entry_id is None
    reopened = open_vault(path, "synthetic-password")
    entries = reopened.snapshot.document["entries"]
    assert len(entries) == 1
    assert entries[0]["title"] == "Rascunho novo"
    assert entries[0]["body_markdown"] == "Texto ainda não salvo"
    reopened.close()


def test_close_after_saving_new_note_does_not_repeat_unsaved_prompt(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-close-saved-note.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    app.title_entry.value = "Nota já salva"
    app.body_editor.value = "Sem alterações pendentes"
    assert app.save_entry()
    assert not app._has_pending_changes()
    prompt = Mock(side_effect=AssertionError("não deve haver alterações pendentes"))
    monkeypatch.setattr(ui, "ask_unsaved_changes", prompt)

    assert app.close_vault()

    prompt.assert_not_called()
    assert app.session is None
    reopened = open_vault(path, "synthetic-password")
    assert len(reopened.snapshot.document["entries"]) == 1
    assert reopened.snapshot.document["entries"][0]["title"] == "Nota já salva"
    reopened.close()


def test_discarding_new_note_before_close_leaves_no_persisted_entry(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-discard-new-note.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    bind_real_locked_view(app)
    app.title_entry.value = "Rascunho descartado"
    app.body_editor.value = "Não persistir"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "discard")

    assert app.close_vault()

    assert app.session is None
    assert app.title_entry is None and app.body_editor is None
    reopened = open_vault(path, "synthetic-password")
    assert reopened.snapshot.document["entries"] == []
    reopened.close()


def test_cancelling_close_of_new_note_keeps_session_and_draft(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-cancel-new-note.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    bind_real_locked_view(app)
    app.title_entry.value = "Continuar depois"
    app.body_editor.value = "Rascunho preservado"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")

    assert not app.close_vault()

    assert app.session is session
    assert app.title_entry.value == "Continuar depois"
    assert app.body_editor.value == "Rascunho preservado"
    assert app._has_pending_changes()
    assert session.snapshot.document["entries"] == []
    session.close()


def test_collection_and_tags_edits_are_confirmed_and_persisted(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-organization.cpv"
    initial = VaultSnapshot({
        "schema_version": 1,
        "collections": [
            {"id": "collection-general", "name": "Geral"},
            {"id": "collection-project", "name": "Projetos"},
        ],
        "attachments": [], "entries": [],
    })
    session = create_vault(path, "synthetic-password", initial)
    app = app_with_editor(session)
    app.title_entry.value = "Nota organizada"
    app.body_editor.value = "Texto sintético"
    app.collection_choice.value = "collection-project"
    app.tags_entry.value = "#ideia, #pesquisa, #ideia"
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app.save_entry()
    saved_entry = session.snapshot.document["entries"][0]
    assert saved_entry["collection_id"] == "collection-project"
    assert saved_entry["tags"] == ["ideia", "pesquisa"]
    assert not app._has_pending_changes()
    app.collection_choice.value = "collection-general"
    app.tags_entry.value = "#rascunho"
    assert app._has_pending_changes()
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")
    assert not app.close_vault()
    assert app.session is session

    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "save")
    assert app.close_vault()
    reopened = open_vault(path, "synthetic-password")
    entry = reopened.snapshot.document["entries"][0]
    assert entry["collection_id"] == "collection-general"
    assert entry["tags"] == ["rascunho"]
    reopened.close()


def test_collection_choice_updates_draft_label_without_saving(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-choice-test.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1,
        "collections": [
            {"id": "collection-general", "name": "Geral"},
            {"id": "collection-projects", "name": "Projetos"},
        ],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    app.collection_options = [("collection-general", "Geral"), ("collection-projects", "Projetos")]
    app.collection_id_by_label = {
        label: identifier for identifier, label in app.collection_options
    }
    app.collection_choice = FakeEntry("Geral")
    app.collection_choice.set = lambda value: setattr(app.collection_choice, "value", value)
    app.collection_selector = Mock()
    choose = Mock(return_value="collection-projects")
    monkeypatch.setattr(ui, "ask_choice", choose)

    ui.CadernoApp.choose_collection(app)

    assert app.collection_choice.value == "Projetos"
    app.collection_selector.configure.assert_called_once_with(text="Projetos")
    choose.assert_called_once_with(
        app.root, "Coleção da nota", "Escolha uma coleção para esta nota.",
        app.collection_options, "collection-general",
    )
    assert ui.CadernoApp._editor_metadata(app) == ("collection-projects", [])
    assert session.snapshot.document["entries"] == []
    session.close()


def test_favorite_toggle_is_pending_and_persists_with_save_or_close(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-favorite-test.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    app.title_entry.value = "Nota favorita"
    app.body_editor.value = "Texto sintético"

    ui.CadernoApp.toggle_favorite(app)
    assert app.favorite_choice and app._has_pending_changes()
    assert app.save_entry()
    entry_id = app.active_entry_id
    assert session.snapshot.document["entries"][0]["favorite"] is True
    assert not app._has_pending_changes()

    ui.CadernoApp.toggle_favorite(app)
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")
    assert not app.close_vault()
    assert app.session is session and app.favorite_choice is False

    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "save")
    assert app.close_vault()
    reopened = open_vault(path, "synthetic-password")
    entry = next(item for item in reopened.snapshot.document["entries"] if item["id"] == entry_id)
    assert entry["favorite"] is False
    reopened.close()


def test_search_matches_all_words_across_content_and_tags_case_insensitively():
    app = search_app()
    app.set_search_query("DESENHO planejar")

    assert [entry["id"] for entry in app._matching_entries()] == ["entry-art"]

    app.set_search_query("IDEIAS")
    assert {entry["id"] for entry in app._matching_entries()} == {"entry-art", "entry-archive"}
    app.set_search_query("AQUARELA")
    assert [entry["id"] for entry in app._matching_entries()] == ["entry-art"]


def test_search_updates_only_note_list_and_keeps_current_draft():
    app = search_app()
    app.set_search_query("desenho")

    assert app.note_entry_ids == ["entry-art"]
    assert app.note_list.items == ["Aquarela"]
    assert app.note_list.selection == (0,)
    assert app.title_entry.value == "rascunho não salvo"
    assert app.body_editor.value == "corpo em edição"


def test_search_empty_result_shows_empty_state_and_ignores_selection():
    app = search_app()
    app.select_entry = Mock()
    app.set_search_query("sem correspondência")

    assert app.note_entry_ids == []
    assert app.note_list.items == ["Nenhuma nota encontrada"]
    app.note_list.selection_set(0)
    ui.CadernoApp._select_list_entry(app)
    app.select_entry.assert_not_called()


def test_collection_and_tag_filters_combine_with_search_without_resetting_draft(monkeypatch):
    app = search_app()
    app.root = object()
    app.filter_button = Mock()
    app.set_search_query("planejar")
    choose = Mock(return_value=("collection-ideas", "desenho", False))
    monkeypatch.setattr(ui, "ask_filters", choose)

    ui.CadernoApp.choose_filters(app)

    assert app.collection_filter_id == "collection-ideas"
    assert app.tag_filter == "desenho"
    assert not app.favorites_only
    assert app.note_entry_ids == ["entry-art"]
    assert app.title_entry.value == "rascunho não salvo"
    app.filter_button.configure.assert_called_once_with(text="Filtros (2) ▾")
    choose.assert_called_once_with(
        app.root,
        [("collection-ideas", "Ideias")],
        ["desenho", "memória", "tela"],
        None,
        None,
        False,
    )


def test_cancelled_filter_dialog_preserves_existing_filter_state(monkeypatch):
    app = search_app()
    app.root = object()
    app.collection_filter_id = "collection-ideas"
    app.tag_filter = "desenho"
    app.filter_button = Mock()
    choose = Mock(return_value=None)
    monkeypatch.setattr(ui, "ask_filters", choose)

    ui.CadernoApp.choose_filters(app)

    assert app.collection_filter_id == "collection-ideas"
    assert app.tag_filter == "desenho"
    app.filter_button.configure.assert_not_called()


def test_favorites_only_filter_shows_only_starred_notes(monkeypatch):
    app = search_app()
    app.root = object()
    app.filter_button = Mock()
    monkeypatch.setattr(ui, "ask_filters", Mock(return_value=(None, None, True)))

    ui.CadernoApp.choose_filters(app)

    assert app.favorites_only
    assert app.note_entry_ids == ["entry-art"]
    app.filter_button.configure.assert_called_once_with(text="Filtros (1) ▾")
    for entry in app.session.snapshot.document["entries"]:
        entry["favorite"] = False
    app._populate_note_list()
    assert app.note_entry_ids == []
    assert app.note_list.items == ["Nenhuma nota encontrada"]


def test_sort_modes_order_notes_by_edit_creation_and_title():
    app = search_app()
    expected_orders = {
        "updated_desc": ["entry-art", "entry-archive"],
        "updated_asc": ["entry-archive", "entry-art"],
        "created_desc": ["entry-archive", "entry-art"],
        "created_asc": ["entry-art", "entry-archive"],
        "title_asc": ["entry-art", "entry-archive"],
        "title_desc": ["entry-archive", "entry-art"],
    }

    for mode, expected in expected_orders.items():
        app.sort_mode = mode
        assert [entry["id"] for entry in app._matching_entries()] == expected


def test_sort_choice_updates_list_and_cancel_preserves_current_mode(monkeypatch):
    app = search_app()
    app.root = object()
    app.sort_button = Mock()
    choose = Mock(side_effect=("title_asc", None))
    monkeypatch.setattr(ui, "ask_choice", choose)

    ui.CadernoApp.choose_sort(app)
    assert app.sort_mode == "title_asc"
    assert app.note_entry_ids == ["entry-art", "entry-archive"]
    app.sort_button.configure.assert_called_once_with(text="Ordenar: título A–Z ▾")

    ui.CadernoApp.choose_sort(app)
    assert app.sort_mode == "title_asc"
    assert choose.call_args.args[-1] == "title_asc"


def test_add_collection_persists_real_vault_and_rejects_duplicate_name(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-collection-test.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    show_alert = Mock()
    monkeypatch.setattr(ui, "show_alert", show_alert)
    ask_name = Mock(side_effect=("Projetos", " geral "))
    monkeypatch.setattr(ui, "ask_text", ask_name)
    save = Mock(wraps=session.save)
    session.save = save

    assert app.add_collection()
    assert not app.add_collection()
    assert [item["name"] for item in session.snapshot.document["collections"]] == ["Geral", "Projetos"]
    assert save.call_count == 1
    show_alert.assert_called_once_with(
        app.root, "Coleção existente", "Já existe uma coleção chamada “geral”.",
    )
    app.refresh_notes.assert_called_once_with()
    session.close()


def test_add_collection_cancel_and_blank_name_do_not_persist(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-cancel-collection.cpv"
    session = create_vault(path, "synthetic-password", VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-general", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app = app_with_editor(session)
    prompt = Mock(side_effect=(None, "   "))
    alert = Mock()
    monkeypatch.setattr(ui, "ask_text", prompt)
    monkeypatch.setattr(ui, "show_alert", alert)
    save = Mock(wraps=session.save)
    session.save = save

    assert not app.add_collection()
    assert not app.add_collection()

    assert save.call_count == 0
    assert [item["name"] for item in session.snapshot.document["collections"]] == ["Geral"]
    alert.assert_called_once_with(app.root, "Nome inválido", "Informe um nome de até 4096 caracteres.")
    session.close()


def test_tag_over_schema_limit_keeps_draft_and_skips_persistence(monkeypatch):
    snapshot = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-synthetic", "name": "Geral"}],
        "attachments": [], "entries": [],
    })
    session = Mock(snapshot=snapshot)
    app = app_with_editor(session)
    app.title_entry.value = "Nota válida"
    app.tags_entry.value = "#" + "x" * 257
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    assert not app.save_entry()

    session.save.assert_not_called()
    assert app.tags_entry.value == "#" + "x" * 257
    showerror.assert_called_once_with(
        app.root, "Hashtag inválida", "Cada hashtag pode ter até 256 caracteres.",
    )


def test_stale_ui_session_keeps_draft_without_overwriting_external_save(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-conflict.cpv"
    initial = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-synthetic", "name": "Geral"}],
        "attachments": [],
        "entries": [],
    })
    session = create_vault(path, "synthetic-password", initial)
    external_session = open_vault(path, "synthetic-password")
    app = app_with_editor(session)
    app.title_entry.value = "Rascunho local"
    app.body_editor.value = "Não deve sobrescrever o cofre"
    external_document = external_session.snapshot.document
    external_document["entries"].append({
        "id": "entry-external", "title": "Alteração externa", "body_markdown": "Preservar",
        "collection_id": "collection-synthetic", "tags": [],
        "created_at": "2026-10-24T09:00:00Z", "updated_at": "2026-10-24T09:00:00Z",
        "published_at": None, "favorite": False, "attachments": [],
    })
    external_session.save(VaultSnapshot(external_document))
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    assert not app.save_entry()

    assert app.title_entry.value == "Rascunho local"
    assert app.body_editor.value == "Não deve sobrescrever o cofre"
    assert app.saved_title == "" and app.active_entry_id is None
    reader = open_vault(path, "synthetic-password")
    assert [entry["title"] for entry in reader.snapshot.document["entries"]] == ["Alteração externa"]
    assert "Rascunho local" not in showerror.call_args.args[2]
    reader.close()
    external_session.close()
    session.close()


def test_ui_treats_post_replace_durability_error_as_visible_save(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-durability.cpv"
    initial = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-synthetic", "name": "Geral"}],
        "attachments": [],
        "entries": [],
    })
    session = create_vault(path, "synthetic-password", initial)
    app = app_with_editor(session)
    app.title_entry.value = "Nota visível"
    app.body_editor.value = "O novo conteúdo deve permanecer"
    monkeypatch.setattr(
        vault_api, "_sync_parent", Mock(side_effect=DurabilityUncertainError("synthetic")),
    )
    warning = Mock()
    monkeypatch.setattr(ui, "show_alert", warning)

    assert not app.save_entry()

    assert app.saved_title == "Nota visível"
    assert not app._has_pending_changes()
    warning.assert_called_once()
    session.close()
    reader = open_vault(path, "synthetic-password")
    assert reader.snapshot.document["entries"][0]["title"] == "Nota visível"
    reader.close()


def test_ui_export_backup_saves_pending_note_before_copy(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-current.cpv"
    backup = tmp_path / "synthetic-backup.cpv"
    session, _image = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.body_editor.value += " revisão sintética"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "save")
    monkeypatch.setattr(ui, "ask_path", lambda *_args, **_kwargs: backup)
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app.export_backup()

    reader = open_vault(backup, "synthetic-password")
    assert reader.snapshot.document["entries"][0]["body_markdown"].endswith(
        "revisão sintética"
    )
    reader.close()
    session.close()


def test_markdown_export_uses_safe_unique_names_and_private_permissions(tmp_path):
    existing = tmp_path / "Ideias - café.md"
    existing.write_text("arquivo anterior", encoding="utf-8")

    destination = export_markdown_note(tmp_path, "Ideias / café", "**Texto**\n")

    assert destination.name == "Ideias - café (1).md"
    assert destination.read_text(encoding="utf-8") == "# Ideias / café\n\n**Texto**\n"
    assert existing.read_text(encoding="utf-8") == "arquivo anterior"
    assert destination.stat().st_mode & 0o777 == 0o600


def test_export_note_confirms_and_exports_current_unsaved_editor(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-current.cpv"
    session, _image = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.title_entry.value = "Título atualizado / de teste"
    app.body_editor.value = "Rascunho **ainda não salvo**"
    confirmation = Mock(return_value=True)
    alert = Mock()
    monkeypatch.setattr(ui, "ask_confirmation", confirmation)
    monkeypatch.setattr(ui, "show_alert", alert)

    assert app.export_note_markdown()

    confirmation.assert_called_once_with(
        app.root, "Exportar nota",
        "Tem certeza de que deseja exportar a nota para fora do cofre?",
        "Exportar", cancel_by_default=True,
    )
    exported = tmp_path / "Título atualizado - de teste.md"
    assert exported.read_text(encoding="utf-8") == (
        "# Título atualizado / de teste\n\nRascunho **ainda não salvo**\n"
    )
    assert app.session is session
    assert app._has_pending_changes()
    alert.assert_called_once()
    session.close()


def test_export_note_cancellation_and_empty_title_do_not_write(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-current.cpv"
    session, _image = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.title_entry.value = "Título de teste"
    confirmation = Mock(return_value=False)
    alert = Mock()
    monkeypatch.setattr(ui, "ask_confirmation", confirmation)
    monkeypatch.setattr(ui, "show_alert", alert)

    assert not app.export_note_markdown()
    assert list(tmp_path.glob("*.md")) == []

    app.title_entry.value = "  "
    assert not app.export_note_markdown()
    confirmation.assert_called_once()
    alert.assert_called_once()
    assert list(tmp_path.glob("*.md")) == []
    session.close()


def test_pasting_clipboard_image_adds_draft_attachment_without_replacing_note(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-current.cpv"
    session, _image = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    pasted_image = (Path(__file__).parent / "fixtures" / "pixel.png").read_bytes()
    app._refresh_attachment_list = Mock()
    monkeypatch.setattr(ui, "read_clipboard_image_data", lambda: pasted_image)

    result = app._paste_clipboard_image()

    assert result == "break"
    assert len(app.editor_attachments) == 2
    pasted = app.editor_attachments[-1]
    assert pasted.name == "imagem-colada.png" and pasted.media_type == "image/png"
    assert pasted.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert app.saved_editor_attachments == (app.editor_attachments[0],)
    assert len(session.snapshot.attachments) == 1
    assert app._has_pending_changes()
    app._refresh_attachment_list.assert_called_once_with()
    session.close()


def test_pasting_non_image_clipboard_leaves_default_text_paste_available(monkeypatch):
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.editor_attachments = []
    monkeypatch.setattr(ui, "read_clipboard_image_data", lambda: None)

    assert app._paste_clipboard_image() is None
    assert app.editor_attachments == []


def test_ui_export_cancel_and_save_failure_stop_before_selecting_destination(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-current.cpv"
    session, _image = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.body_editor.value += " edição pendente"
    choose_path = Mock()
    monkeypatch.setattr(ui, "ask_path", choose_path)
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "save")
    monkeypatch.setattr(session, "save", Mock(side_effect=OSError("synthetic save failure")))
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert not app.export_backup()
    choose_path.assert_not_called()
    assert app.session is session
    assert "edição pendente" in app.body_editor.value
    session.close()


def test_ui_restore_cancels_before_any_path_when_pending_changes_are_cancelled(tmp_path, monkeypatch):
    path = tmp_path / "synthetic-current.cpv"
    session, _image = vault_with_attached_note(path)
    app = app_for_saved_note(session)
    app.body_editor.value += " rascunho"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")
    choose_path = Mock()
    monkeypatch.setattr(ui, "ask_path", choose_path)

    assert not app.restore_backup()

    choose_path.assert_not_called()
    assert app.session is session
    assert "rascunho" in app.body_editor.value
    session.close()


def test_ui_restore_success_activates_copy_and_remembers_new_path(tmp_path, monkeypatch):
    source_path = tmp_path / "synthetic-current.cpv"
    backup = tmp_path / "synthetic-backup.cpv"
    target = tmp_path / "synthetic-restored.cpv"
    session, _image = vault_with_attached_note(source_path)
    source_bytes = source_path.read_bytes()
    session.export_backup(backup)
    app = app_for_saved_note(session)
    monkeypatch.setattr(ui, "ask_path", lambda _parent, mode, *_args, **_kwargs:
                        backup if mode == "open" else target)
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: True)
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "synthetic-password")

    assert app.restore_backup()

    assert app.session.path == target
    assert app._remember_path.call_args.args == (target,)
    assert source_path.read_bytes() == source_bytes
    assert target.read_bytes() == backup.read_bytes()
    app.session.close()


@pytest.mark.parametrize("cancel_stage", ["source", "destination", "confirmation", "password"])
def test_ui_restore_cancellation_keeps_current_session(tmp_path, monkeypatch, cancel_stage):
    current_path = tmp_path / "synthetic-current.cpv"
    source = tmp_path / "synthetic-backup.cpv"
    target = tmp_path / "synthetic-restored.cpv"
    session = Mock(path=current_path, snapshot=Mock(document={
        "collections": [{"id": "synthetic-collection", "name": "Geral"}],
        "entries": [], "attachments": [],
    }))
    app = app_with_editor(session)
    selected_paths = []

    def choose_path(_parent, mode, _initial, _root, purpose=None):
        selected_paths.append((mode, purpose))
        if cancel_stage == "source":
            return None
        if mode == "open":
            return source
        if cancel_stage == "destination":
            return None
        return target

    monkeypatch.setattr(ui, "ask_path", choose_path)
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: cancel_stage != "confirmation")
    monkeypatch.setattr(ui, "ask_password", lambda *_args: None if cancel_stage == "password" else "secret")

    assert not app.restore_backup()
    assert app.session is session
    assert selected_paths
    assert not target.exists()


def test_ui_restore_failure_and_uncertain_durability_keep_current_session(tmp_path, monkeypatch):
    source_path = tmp_path / "synthetic-current.cpv"
    backup = tmp_path / "synthetic-backup.cpv"
    target = tmp_path / "synthetic-restored.cpv"
    session, _image = vault_with_attached_note(source_path)
    session.export_backup(backup)
    app = app_for_saved_note(session)
    monkeypatch.setattr(ui, "ask_path", lambda _parent, mode, *_args, **_kwargs:
                        backup if mode == "open" else target)
    monkeypatch.setattr(ui, "ask_confirmation", lambda *_args: True)
    alerts = Mock()
    monkeypatch.setattr(ui, "show_alert", alerts)
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "wrong synthetic password")

    assert not app.restore_backup()
    assert app.session is session
    assert not target.exists()
    assert "Não foi possível restaurar" in alerts.call_args.args[1]

    monkeypatch.setattr(ui, "ask_password", lambda *_args: "synthetic-password")
    target.write_bytes(b"synthetic destination sentinel")
    assert not app.restore_backup()
    assert target.read_bytes() == b"synthetic destination sentinel"
    target.unlink()
    monkeypatch.setattr(vault_api, "_sync_parent", Mock(side_effect=DurabilityUncertainError("synthetic")))
    assert not app.restore_backup()
    assert app.session is session
    assert target.read_bytes() == backup.read_bytes()
    assert app._remember_path.call_count == 0
    session.close()


def test_capacity_alert_preserves_draft_and_file_before_any_write(tmp_path, monkeypatch):
    from caderno.vault import codec

    original = VaultSnapshot({"schema_version": 1, "collections": [
        {"id": "capacity-collection", "name": "Geral"},
    ], "entries": [], "attachments": []})
    path = tmp_path / "capacity.cpv"
    session = create_vault(path, "synthetic-password", original)
    app = app_with_editor(session)
    app.title_entry.value = "Nota"
    app.body_editor.value = "😀" * 100
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)
    before = path.read_bytes()
    state = session._fingerprint, session._salt, session._key

    def forbidden_temporary(*_args, **_kwargs):
        pytest.fail("recusa deveria acontecer antes de qualquer temporário")

    try:
        with monkeypatch.context() as guard:
            guard.setattr(codec, "MAX_CONTENT_BYTES", 400)
            guard.setattr(vault_api.tempfile, "mkstemp", forbidden_temporary)
            assert not app.save_entry()
        assert alert.call_args.args[1] == "Limite do caderno excedido"
        assert "404 bytes" in alert.call_args.args[2]
        assert app.body_editor.value == "😀" * 100
        assert app.title_entry.value == "Nota"
        assert path.read_bytes() == before
        assert (session._fingerprint, session._salt, session._key) == state
        assert session.snapshot.document == original.document
        app.body_editor.value = "Texto menor"
        assert app.save_entry()
        reopened = open_vault(path, "synthetic-password")
        assert reopened.snapshot.document["entries"][0]["body_markdown"] == "Texto menor"
        reopened.close()
    finally:
        session.close()


@pytest.mark.parametrize("reason", ["content", "structure"])
def test_capacity_alert_distinguishes_useful_and_structure_budgets(monkeypatch, reason):
    snapshot = VaultSnapshot({"schema_version": 1, "collections": [
        {"id": "capacity-collection", "name": "Geral"},
    ], "entries": [], "attachments": []})
    limit = 100_000_000 if reason == "content" else 8 * 1024 * 1024
    session = Mock(snapshot=snapshot)
    session.save.side_effect = CapacityExceededError(reason, actual_bytes=limit + 1, limit_bytes=limit)
    app = app_with_editor(session)
    app.title_entry.value, app.body_editor.value = "Nota", "Rascunho preservado"
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    assert not app.save_entry()

    message = alert.call_args.args[2]
    if reason == "content":
        assert "100 MB de textos e imagens" in message
        assert "100 000 001 bytes" in message and "100 000 000 bytes" in message
    else:
        assert "organização interna" in message and "limite adicional" in message
        assert "100 MB" not in message
    assert "Esta tentativa não alterou o arquivo" in message
    assert app.body_editor.value == "Rascunho preservado"
    app.refresh_notes.assert_not_called()


class EditableField(FakeEntry):
    def __init__(self, value):
        super().__init__(value)
        self.replacements = 0

    def delete(self, *_args):
        self.value = ""

    def insert(self, _index, value):
        self.value = value
        self.replacements += 1


def test_saving_updates_the_open_editor_in_place_and_keeps_letter_mode(tmp_path):
    session = create_vault(tmp_path / "synthetic-in-place.cpv", "synthetic-password", VaultSnapshot({
        "schema_version": 1, "collections": [], "attachments": [], "entries": [],
    }))
    app = search_app()
    app.root, app.session, app.active_entry_id = Mock(), session, None
    app.saved_title = app.saved_body = ""
    app.saved_collection_id, app.saved_tags = None, []
    app.favorite_choice = app.saved_favorite = False
    app.editor_metadata_ready = app.focus_mode = app.letter_mode = True
    app.collection_choice = Mock(get=Mock(return_value="Geral"))
    app.collection_id_by_label = {"Geral": None}
    app.title_entry = EditableField("Título já limpo")
    app.tags_entry = EditableField("ensaio,  #macOS")
    app.body_editor = body = FakeBody("Corpo")
    app.title_dates, app.delete_entry_button = Mock(), Mock()
    app.collection_selector, app.refresh_notes = Mock(), Mock()
    app._render_collection_list = Mock()

    assert app.save_entry()

    app.refresh_notes.assert_not_called()
    assert app.focus_mode and app.letter_mode and app.body_editor is body
    assert app.title_entry.replacements == 0
    assert app.tags_entry.value == "#ensaio, #macOS"
    assert "Modificada em" in app.title_dates.configure.call_args.kwargs["text"]
    assert app.delete_entry_button.configure.call_args.kwargs["state"] == "normal"
    assert app.note_list.items == ["Título já limpo"]
    collection = session.snapshot.document["collections"][0]
    assert app.collection_id_by_label == {"Geral": collection["id"]}
    app._render_collection_list.assert_called_once_with()
    assert not app._has_pending_changes()
    session.close()


@pytest.mark.parametrize("size, label", [
    (0, "1 kB"), (420, "1 kB"), (184_320, "184 kB"), (2_450_000, "2.450 kB"),
])
def test_image_size_is_shown_in_kilobytes(size, label):
    assert ui.format_image_size(size) == label


@pytest.mark.parametrize("window, rows", [(1, 1), (620, 1), (709, 1), (710, 2), (799, 2), (800, 3), (2000, 3)])
def test_image_list_grows_with_the_window_up_to_three_rows(window, rows):
    assert ui.attachment_list_height(window) == rows * ui.THEME.layout.attachment_row_height


@pytest.mark.parametrize("canvas", [None, Mock(winfo_exists=Mock(return_value=0))])
def test_window_resize_without_editor_does_not_touch_closed_image_list(canvas):
    app = object.__new__(ui.CadernoApp)
    app.root, app.attachment_canvas = object(), canvas
    app._on_window_resize(SimpleNamespace(widget=app.root))
    if canvas is not None:
        canvas.configure.assert_not_called()


def test_item_limit_alert_explains_the_cause(monkeypatch):
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)
    app = object.__new__(ui.CadernoApp)
    app.root = object()
    app._show_capacity_alert(CapacityExceededError("items"))
    message = alert.call_args.args[2]
    assert "Notas, etiquetas e imagens contam juntas" in message
    assert "O conteúdo do editor foi mantido" in message
