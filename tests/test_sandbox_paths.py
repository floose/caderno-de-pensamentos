"""Regras de autorização e seleção de pastas do MVP sandboxed."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from caderno import sandbox, ui


@pytest.fixture
def paths(tmp_path):
    user = tmp_path / "synthetic-user"
    home = user / "Library" / "Containers" / sandbox.BUNDLE_ID / "Data"
    home.mkdir(parents=True)
    private = sandbox.default_vault_directory(home)
    documents = user / "Documents" / "Caderno"
    documents.mkdir(parents=True)
    return user, home, private, documents


def test_sandbox_paths_allow_personal_data(paths):
    user, home, private, documents = paths
    assert sandbox.allowed_path(private / "nota.cpv", home)
    assert sandbox.allowed_path(documents / "nota.cpv", home)
    for path in (user, user / "Library", user / "Applications", user / ".ssh",
                 documents / "App.app" / "nota.cpv", Path("/System/Library")):
        assert not sandbox.allowed_path(path, home)


def test_sandbox_paths_reject_links(paths):
    _, home, private, documents = paths
    alias = private / "alias"
    alias.symlink_to(documents, target_is_directory=True)
    assert not sandbox.allowed_path(alias / "nota.cpv", home)


@pytest.mark.parametrize("action", ["create", "choose"])
def test_sandbox_starts_in_user_documents_and_limits_access_to_selection(paths, monkeypatch, action):
    user, home, private, documents = paths
    monkeypatch.delenv("CADERNO_UI_TEST_PROFILE", raising=False)
    monkeypatch.setattr(ui, "container_home", lambda: home)
    monkeypatch.setattr(ui, "load_last_vault", lambda: private / "previous.cpv")
    chooser = Mock(side_effect=["", str(documents)])
    monkeypatch.setattr(ui.filedialog, "askdirectory", chooser)
    dialog = Mock(return_value=Mock(result=None))
    monkeypatch.setattr(ui, "PathDialog", dialog)
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = Mock()
    select = getattr(app, action)

    select()
    dialog.assert_not_called()
    select()

    assert [call.kwargs["initialdir"] for call in chooser.call_args_list] == [
        str(user / "Documents"), str(user / "Documents"),
    ]
    dialog.assert_called_once()
    assert dialog.call_args.args[2:4] == (documents, documents)


def test_native_folder_authorization_limits_path_dialog(paths, monkeypatch):
    _, home, private, documents = paths
    monkeypatch.setattr(ui, "container_home", lambda: home)
    chooser = Mock(return_value=str(documents))
    monkeypatch.setattr(ui.filedialog, "askdirectory", chooser)
    dialog = Mock(result=documents / "nota.cpv")
    make_dialog = Mock(return_value=dialog)
    monkeypatch.setattr(ui, "PathDialog", make_dialog)
    assert ui.ask_path(Mock(), "save", private) == documents / "nota.cpv"
    assert make_dialog.call_args.args[2:4] == (documents, documents)


def test_native_folder_rejects_outside_test_profile(paths, monkeypatch):
    _, home, private, documents = paths
    monkeypatch.setattr(ui.filedialog, "askdirectory", lambda **kwargs: str(documents))
    monkeypatch.setattr(ui, "show_alert", Mock())
    assert ui._authorize_sandbox_folder(Mock(), private, home, private) is None


def test_native_folder_cancel(paths, monkeypatch):
    _, home, private, _ = paths
    monkeypatch.setattr(ui.filedialog, "askdirectory", lambda **kwargs: "")
    assert ui._authorize_sandbox_folder(Mock(), private, home) is None


@pytest.mark.parametrize("selection", ["imagem.PNG", "invalida.cpv", "fora", "cancelar"])
def test_sandbox_import_requests_only_image_file(paths, monkeypatch, selection):
    _, home, private, documents = paths
    target = documents / selection
    if selection == "fora":
        target = private / "outra.png"
    chooser = Mock(return_value="" if selection == "cancelar" else str(target))
    folder = Mock(side_effect=AssertionError("Não solicitar pasta para imagens"))
    monkeypatch.setattr(ui, "container_home", lambda: home)
    monkeypatch.setattr(ui.filedialog, "askopenfilename", chooser)
    monkeypatch.setattr(ui.filedialog, "askdirectory", folder)
    monkeypatch.setattr(ui, "show_alert", Mock())
    actual = ui.ask_path(Mock(), "open", documents, documents, "Escolher imagem", (".png", ".jpg"))
    assert actual == (target if selection == "imagem.PNG" else None)
    chooser.assert_called_once()
    folder.assert_not_called()


def test_sandbox_restore_requires_authorization_of_the_saved_parent(paths, monkeypatch):
    _, home, private, documents = paths
    path = documents / "synthetic.cpv"
    path.touch()
    monkeypatch.delenv("CADERNO_UI_TEST_PROFILE", raising=False)
    monkeypatch.setattr(ui, "container_home", lambda: home)
    monkeypatch.setattr(ui, "load_last_vault", lambda: path)
    chooser = Mock(side_effect=["", str(private), str(documents)])
    monkeypatch.setattr(ui.filedialog, "askdirectory", chooser)
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = Mock()
    app.unlock = Mock()
    app.restore_last_vault()
    app.restore_last_vault()
    app.unlock.assert_not_called()
    app.restore_last_vault()
    app.unlock.assert_called_once_with(path)


def test_source_path_dialog_does_not_use_native_selector(paths, monkeypatch):
    _, _, private, _ = paths
    monkeypatch.setattr(ui, "container_home", lambda: None)
    chooser = Mock()
    monkeypatch.setattr(ui.filedialog, "askdirectory", chooser)
    dialog = Mock(result=private / "nota.cpv")
    make_dialog = Mock(return_value=dialog)
    monkeypatch.setattr(ui, "PathDialog", make_dialog)
    assert ui.ask_path(Mock(), "save", private) == private / "nota.cpv"
    chooser.assert_not_called()
    assert make_dialog.call_args.args[2:4] == (private, None)
