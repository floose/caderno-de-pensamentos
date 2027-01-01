from pathlib import Path
from unittest.mock import Mock

import pytest

from caderno import ui
from caderno.vault import VaultAttachment, VaultSnapshot


class FakeTextField:
    def __init__(self):
        self.value = ""
        self.bindings = {}

    def get(self, *_args):
        return self.value

    def delete(self, *_args):
        self.value = ""

    def insert(self, _index, value):
        self.value = value

    def bind(self, event, callback):
        self.bindings[event] = callback

    def focus_set(self):
        pass


def bare_app():
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    app.root = object()
    app.session = None
    app.active_entry_id = None
    app.title_entry = FakeTextField()
    app.body_editor = FakeTextField()
    app.saved_title = ""
    app.saved_body = ""
    app.saved_collection_id = None
    app.saved_tags = []
    app.favorite_choice = False
    app.saved_favorite = False
    app.favorite_button = Mock()
    app.editor_metadata_ready = False
    app.focus_mode = False
    app.letter_mode = False
    app._focus_pack_info = {}
    app._activate = Mock()
    app._remember_path = Mock()
    app.refresh_notes = Mock()
    app._sync_saved_editor = Mock()
    app.new_entry_button = Mock()
    app.collection_add_button = Mock()
    app.welcome_area = Mock()
    app.search_area = Mock()
    app.state_area = Mock()
    return app


class FakeDialogWidget:
    def __init__(self, *_args, **options):
        self.options = options
        self.bindings = {}

    def pack(self, **_kwargs):
        pass

    def grid(self, **_kwargs):
        pass

    def columnconfigure(self, *_args, **_kwargs):
        pass

    def configure(self, **options):
        self.configure_options = options

    def bind(self, event, callback):
        self.bindings[event] = callback

    def focus_set(self):
        pass

    def get(self):
        return "synthetic password"

    def set(self, *_args):
        pass


class FakeEditorWidget:
    def __init__(self, *_args, **options):
        self.bindings = {}
        self.options = options
        self.pack_options = []
        self.configure_options = {}

    def pack(self, **options):
        self.pack_options.append(options)

    def pack_configure(self, **options):
        self.pack_configure_options = options

    def pack_propagate(self, value):
        self.pack_propagate_value = value

    def pack_forget(self):
        self.pack_options.append({"forget": True})

    def bind(self, event, callback):
        self.bindings[event] = callback

    def insert(self, *_args):
        pass

    def edit_reset(self):
        pass

    def edit_modified(self, value=None):
        self.modified = value

    def configure(self, **options):
        self.configure_options.update(options)

    def set(self, *_args):
        pass

    def yview(self, *_args):
        pass

    def focus_set(self):
        pass


class FakePackWidget(FakeEditorWidget):
    def __init__(self, **pack_options):
        super().__init__()
        self.manager = "pack"
        self.saved_pack_options = pack_options

    def winfo_manager(self):
        return self.manager

    def pack_info(self):
        return {"in": "parent", **self.saved_pack_options}

    def pack_forget(self):
        self.manager = ""

    def pack(self, **options):
        self.manager = "pack"
        self.saved_pack_options = options


class FakeSearchEntry(FakeEditorWidget):
    def __init__(self, *_args, **options):
        super().__init__(*_args, **options)
        self.value = ""

    def insert(self, _index, value):
        self.value += value

    def delete(self, *_args):
        self.value = ""

    def get(self):
        return self.value


class FakeStringVar:
    def __init__(self, _master=None, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakePasswordWindow(FakeDialogWidget):
    def __init__(self, *_args, **options):
        super().__init__(**options)
        self._title = ""
        self.bindings = {}
        self.protocols = {}
        self.lifecycle = []
        self.destroyed = False

    def title(self, value=None):
        if value is not None:
            self._title = value
        return self._title

    def configure(self, **_kwargs):
        pass

    def resizable(self, *_args):
        pass

    def minsize(self, *_args):
        pass

    def transient(self, *_args):
        pass

    def protocol(self, event, callback):
        self.protocols[event] = callback

    def update_idletasks(self):
        pass

    def winfo_reqheight(self):
        return 220

    def geometry(self, value):
        self.geometry_value = value

    def deiconify(self):
        self.lifecycle.append("show")

    def wait_visibility(self):
        self.lifecycle.append("visible")

    def after_idle(self, callback):
        self.lifecycle.append("focus_scheduled")
        self.focus_callback = callback

    def grab_set(self):
        self.lifecycle.append("grab")

    def withdraw(self):
        pass

    def destroy(self):
        self.destroyed = True


class FakePasswordEntry(FakeDialogWidget):
    def insert(self, _index, value):
        self.inserted_value = value


class FakePathEntry(FakeDialogWidget):
    def __init__(self, *_args, **options):
        super().__init__(**options)
        self.value = ""

    def get(self):
        return self.value

    def delete(self, *_args):
        self.value = ""

    def insert(self, _index, value):
        self.value += value


class FakePathListbox(FakeDialogWidget):
    def __init__(self, *_args, **options):
        super().__init__(**options)
        self.items = []
        self.selection = ()

    def delete(self, *_args):
        self.items.clear()
        self.selection = ()

    def insert(self, _index, value):
        self.items.append(value)

    def curselection(self):
        return self.selection

    def selection_set(self, index):
        self.selection = (index,)

    def yview(self, *_args):
        pass

    def see(self, *_args):
        pass

    def configure(self, **options):
        self.configure_options = options


class FakePasswordParent:
    def winfo_rootx(self):
        return 100

    def winfo_rooty(self):
        return 200

    def winfo_width(self):
        return 1180

    def winfo_height(self):
        return 760

    def wait_window(self, window):
        self.waited_window = window


def install_dialog_widgets(monkeypatch):
    monkeypatch.setattr(ui.tk, "Toplevel", FakePasswordWindow)
    monkeypatch.setattr(ui.tk, "Frame", FakeDialogWidget)
    monkeypatch.setattr(ui.tk, "Label", FakeDialogWidget)
    monkeypatch.setattr(ui.tk, "Entry", FakePasswordEntry)


def test_password_dialog_uses_masked_theme_field_and_styled_actions(monkeypatch):
    install_dialog_widgets(monkeypatch)
    buttons = []
    make_button = Mock(side_effect=lambda *args, **kwargs: buttons.append(FakeDialogWidget()) or buttons[-1])
    monkeypatch.setattr(ui, "make_button", make_button)

    dialog = ui.PasswordDialog(FakePasswordParent(), "Abrir base", "Digite a senha.", "Abrir")

    assert dialog.password_entry.options["show"] == "•"
    assert dialog.password_entry.options["bg"] == ui.THEME.panel
    assert dialog.password_entry.options["font"] == ui.THEME.font_body
    assert [call.args[1:3] for call in make_button.call_args_list] == [
        ("Cancelar", "secondary"), ("Abrir", "primary")
    ]
    assert dialog.window.geometry_value == "480x300+450+430"
    assert dialog.window.lifecycle == ["show", "grab", "focus_scheduled"]
    assert dialog.password_entry.bindings["<Return>"] == dialog._submit_event
    assert dialog.window.bindings["<Return>"] == dialog._submit_event
    assert dialog.password_entry.bindings["<Return>"](None) == "break"
    assert dialog.result == "synthetic password"
    assert dialog.window.destroyed


def test_password_dialog_escape_and_window_close_cancel_without_value(monkeypatch):
    install_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    escaped = ui.PasswordDialog(FakePasswordParent(), "Abrir", "Senha", "Abrir")
    escaped.window.bindings["<Escape>"](None)
    assert escaped.result is None and escaped.window.destroyed

    closed = ui.PasswordDialog(FakePasswordParent(), "Abrir", "Senha", "Abrir")
    closed.window.protocols["WM_DELETE_WINDOW"]()
    assert closed.result is None and closed.window.destroyed


def test_alert_dialog_uses_theme_tokens_and_dismisses_with_keyboard(monkeypatch):
    install_dialog_widgets(monkeypatch)
    labels = []
    buttons = []
    monkeypatch.setattr(
        ui.tk, "Label",
        lambda *_args, **options: labels.append(options) or FakeDialogWidget(**options),
    )
    make_button = Mock(side_effect=lambda *args, **kwargs: buttons.append((args, kwargs)) or FakeDialogWidget())
    monkeypatch.setattr(ui, "make_button", make_button)

    dialog = ui.AlertDialog(FakePasswordParent(), "Coleção existente", "A coleção já existe.")

    assert dialog.window.geometry_value == "460x220+460+470"
    assert labels[0]["bg"] == ui.THEME.state_icon_background
    assert labels[0]["fg"] == ui.THEME.state_icon_foreground
    assert labels[1]["bg"] == ui.THEME.state_panel
    assert labels[1]["fg"] == ui.THEME.state_title
    assert labels[1]["font"] == ui.THEME.font_heading
    assert labels[2]["fg"] == ui.THEME.muted
    assert labels[2]["font"] == ui.THEME.font_body
    assert buttons[0][0][1:3] == ("Entendi", "primary")
    assert dialog.window.lifecycle == ["show", "grab", "focus_scheduled"]
    dialog.window.bindings["<Escape>"](None)
    assert dialog.window.destroyed


def test_alert_dialog_expands_to_fit_long_capacity_message(monkeypatch):
    install_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    monkeypatch.setattr(FakePasswordWindow, "winfo_reqheight", lambda _self: 480)

    dialog = ui.AlertDialog(FakePasswordParent(), "Limite do caderno excedido", "Mensagem extensa")

    assert dialog.window.geometry_value.startswith("460x480+")


def test_alert_dialog_enter_and_window_close_dismiss(monkeypatch):
    install_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())

    confirmed = ui.AlertDialog(FakePasswordParent(), "Aviso", "Mensagem")
    assert confirmed.window.bindings["<Return>"](None) == "break"
    assert confirmed.window.destroyed

    closed = ui.AlertDialog(FakePasswordParent(), "Aviso", "Mensagem")
    closed.window.protocols["WM_DELETE_WINDOW"]()
    assert closed.window.destroyed


def test_text_input_dialog_uses_theme_and_supports_submit_or_cancel(monkeypatch):
    install_dialog_widgets(monkeypatch)
    labels = []
    buttons = []
    monkeypatch.setattr(
        ui.tk, "Label",
        lambda *_args, **options: labels.append(options) or FakeDialogWidget(**options),
    )
    monkeypatch.setattr(
        ui, "make_button",
        lambda *args, **kwargs: buttons.append((args, kwargs)) or FakeDialogWidget(),
    )

    submitted = ui.TextInputDialog(FakePasswordParent(), "Nova coleção", "Nome da coleção:")

    assert submitted.window.geometry_value == "480x260+450+450"
    assert labels[0]["fg"] == ui.THEME.state_title
    assert labels[0]["font"] == ui.THEME.font_heading
    assert submitted.text_entry.options["bg"] == ui.THEME.panel
    assert submitted.text_entry.options["font"] == ui.THEME.font_body
    assert [button[0][1:3] for button in buttons] == [
        ("Cancelar", "secondary"), ("Criar", "primary"),
    ]
    submitted.window.bindings["<Return>"](None)
    assert submitted.result == "synthetic password" and submitted.window.destroyed

    cancelled = ui.TextInputDialog(FakePasswordParent(), "Nova coleção", "Nome da coleção:")
    cancelled.window.bindings["<Escape>"](None)
    assert cancelled.result is None and cancelled.window.destroyed

    renamed = ui.TextInputDialog(
        FakePasswordParent(), "Renomear imagem", "Novo nome:", "Renomear", "foto.png",
    )
    assert renamed.text_entry.inserted_value == "foto.png"
    assert buttons[-1][0][1:3] == ("Renomear", "primary")


def test_text_input_dialog_cancel_button_and_window_close_return_no_value(monkeypatch):
    install_dialog_widgets(monkeypatch)
    button_options = []
    monkeypatch.setattr(
        ui, "make_button",
        lambda *_args, **kwargs: button_options.append(kwargs) or FakeDialogWidget(),
    )

    cancelled = ui.TextInputDialog(FakePasswordParent(), "Nova coleção", "Nome:")
    button_options[0]["command"]()
    assert cancelled.result is None and cancelled.window.destroyed

    closed = ui.TextInputDialog(FakePasswordParent(), "Nova coleção", "Nome:")
    closed.window.protocols["WM_DELETE_WINDOW"]()
    assert closed.result is None and closed.window.destroyed


def test_ask_text_waits_for_dialog_and_returns_input(monkeypatch):
    dialog = Mock(window=object(), result="Projetos")
    monkeypatch.setattr(ui, "TextInputDialog", Mock(return_value=dialog))
    parent = FakePasswordParent()

    result = ui.ask_text(parent, "Nova coleção", "Nome:")

    assert result == "Projetos"
    assert parent.waited_window is dialog.window


def install_path_dialog_widgets(monkeypatch):
    install_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui.tk, "Entry", FakePathEntry)
    monkeypatch.setattr(ui.tk, "Listbox", FakePathListbox)
    monkeypatch.setattr(ui.tk, "Scrollbar", FakeDialogWidget)


def test_path_dialog_uses_theme_and_lists_only_base_files_by_default(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "base.cpv").touch()
    (profile / "nota.txt").touch()
    (profile / "Colecao").mkdir()
    labels = []
    monkeypatch.setattr(
        ui.tk, "Label",
        lambda *_args, **options: labels.append(options) or FakeDialogWidget(**options),
    )
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())

    dialog = ui.PathDialog(FakePasswordParent(), "open", profile, profile)

    assert dialog.window.geometry_value == "720x520+330+320"
    assert dialog.file_list.items == ["[Pasta] Colecao", "base.cpv"]
    assert dialog.file_list.options["bg"] == ui.THEME.panel
    assert dialog.file_list.options["font"] == ui.THEME.font_body
    assert labels[0]["fg"] == ui.THEME.state_title
    assert dialog.window.lifecycle == ["show", "grab", "focus_scheduled"]

    dialog._toggle_file_filter()
    assert dialog.file_list.items == ["[Pasta] Colecao", "base.cpv", "nota.txt"]
    dialog.file_list.selection = (0,)
    dialog._activate_item()
    assert dialog.directory == profile / "Colecao"
    assert dialog.location_entry.value == str(profile / "Colecao")


def test_path_dialog_adds_extension_and_rejects_paths_outside_profile(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    profile = tmp_path / "profile"
    profile.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    save_dialog = ui.PathDialog(FakePasswordParent(), "save", profile, profile)
    save_dialog.name_entry.value = "notes"
    save_dialog.submit()
    assert save_dialog.result == profile / "notes.cpv"
    assert save_dialog.window.destroyed

    blocked = ui.PathDialog(FakePasswordParent(), "save", profile, profile)
    blocked.name_entry.value = str(outside / "real.cpv")
    blocked.submit()
    assert blocked.result is None
    assert not blocked.window.destroyed
    alert.assert_called_once()


def test_path_dialog_rejects_non_cpv_extension_for_new_vault(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    profile = tmp_path / "profile"
    profile.mkdir()
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    dialog = ui.PathDialog(FakePasswordParent(), "save", profile)
    dialog.name_entry.value = "notes.txt"
    dialog.submit()

    assert dialog.result is None
    assert not dialog.window.destroyed
    alert.assert_called_once()
    assert alert.call_args.args[1] == "Extensão inválida"


def test_path_dialog_rejects_symlink_vault_file_before_resolving_it(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    profile = tmp_path / "profile"
    profile.mkdir()
    target = profile / "real.cpv"
    target.touch()
    alias = profile / "alias.cpv"
    try:
        alias.symlink_to(target)
    except OSError as error:
        pytest.skip(f"O sistema de arquivos não permite symlinks: {error}")
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    dialog = ui.PathDialog(FakePasswordParent(), "open", profile)
    dialog.name_entry.value = alias.name
    dialog.submit()

    assert dialog.result is None and not dialog.window.destroyed
    alert.assert_called_once()
    assert "links simbólicos" in alert.call_args.args[2]


def test_path_dialog_rejects_symlink_in_vault_parent_path(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    real_directory = tmp_path / "real-directory"
    real_directory.mkdir()
    target = real_directory / "base.cpv"
    target.touch()
    alias_directory = tmp_path / "alias-directory"
    try:
        alias_directory.symlink_to(real_directory, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"O sistema de arquivos não permite symlinks: {error}")
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    dialog = ui.PathDialog(FakePasswordParent(), "open", tmp_path)
    dialog.name_entry.value = str(alias_directory / target.name)
    dialog.submit()

    assert dialog.result is None and not dialog.window.destroyed
    alert.assert_called_once()
    assert "links simbólicos" in alert.call_args.args[2]


def test_path_dialog_cannot_navigate_into_symlink_directory(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    profile = tmp_path / "profile"
    profile.mkdir()
    destination = tmp_path / "destination"
    destination.mkdir()
    shortcut = profile / "shortcut"
    try:
        shortcut.symlink_to(destination, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"O sistema de arquivos não permite symlinks: {error}")
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    dialog = ui.PathDialog(FakePasswordParent(), "open", profile)
    dialog.file_list.selection = (0,)
    dialog._activate_item()

    assert dialog.directory == profile
    assert dialog.file_list.items == ["[Pasta] shortcut"]
    alert.assert_called_once()
    assert alert.call_args.args[1] == "Pasta indisponível"


def test_create_and_open_start_in_documents_even_after_using_another_folder(tmp_path, monkeypatch):
    documents = tmp_path / "Documents"
    documents.mkdir()
    vault = tmp_path / "notes.cpv"
    vault.touch()
    monkeypatch.delenv("CADERNO_UI_TEST_PROFILE", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(ui, "load_last_vault", lambda: vault)
    chooser = Mock(return_value=None)
    monkeypatch.setattr(ui, "ask_path", chooser)
    app = bare_app()

    app.create()
    app.choose()

    assert [call.args[1:] for call in chooser.call_args_list] == [
        ("save", documents, None), ("open", documents, None),
    ]


def test_source_falls_back_to_home_when_documents_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert ui.PathDialog._initial_directory(ui._vault_dialog_initial_directory(None)) == tmp_path


def test_vault_dialog_test_profile_overrides_last_vault(tmp_path, monkeypatch):
    profile = tmp_path / "synthetic-profile"
    profile.mkdir()
    monkeypatch.setattr(ui, "load_last_vault", lambda: tmp_path / "real.cpv")

    assert ui._vault_dialog_initial_directory(str(profile)) == profile


def test_path_dialog_escape_cancels_and_all_files_filter_opens_other_extensions(tmp_path, monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "note.txt").touch()
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    dialog = ui.PathDialog(FakePasswordParent(), "open", profile, profile)
    dialog.name_entry.value = "note.txt"
    dialog.submit()
    assert dialog.result is None and not dialog.window.destroyed
    alert.assert_called_once()
    dialog.show_all_files = True
    dialog.submit()
    assert dialog.result == profile / "note.txt"

    cancelled = ui.PathDialog(FakePasswordParent(), "open", profile, profile)
    assert cancelled.window.bindings["<Escape>"](None) == "break"
    assert cancelled.result is None and cancelled.window.destroyed


def test_choice_dialog_uses_theme_and_returns_selection_or_cancel(monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    lists = []
    monkeypatch.setattr(
        ui.tk, "Listbox",
        lambda *_args, **options: lists.append(FakePathListbox(**options)) or lists[-1],
    )
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())

    chosen = ui.ChoiceDialog(
        FakePasswordParent(), "Coleção da nota", "Escolha:",
        [("first", "Geral"), ("second", "Projetos")], "second",
    )
    assert chosen.window.geometry_value == "440x380+470+390"
    assert lists[0].options["bg"] == ui.THEME.panel
    assert lists[0].items == ["Geral", "Projetos"]
    assert lists[0].selection == (1,)
    assert chosen.window.bindings["<Return>"](None) == "break"
    assert chosen.result == "second" and chosen.window.destroyed

    cancelled = ui.ChoiceDialog(
        FakePasswordParent(), "Coleção da nota", "Escolha:", [("first", "Geral")], "first",
    )
    assert cancelled.window.bindings["<Escape>"](None) == "break"
    assert cancelled.result is None and cancelled.window.destroyed


def test_filter_dialog_applies_selected_facets_and_escape_cancels(monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    lists = []
    monkeypatch.setattr(
        ui.tk, "Listbox",
        lambda *_args, **options: lists.append(FakePathListbox(**options)) or lists[-1],
    )
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())

    dialog = ui.FilterDialog(
        FakePasswordParent(), [("collection-projects", "Projetos")], ["desenho", "leitura"],
        "collection-projects", "leitura",
    )
    assert dialog.window.geometry_value == "560x560+410+300"
    assert lists[0].items == ["Todas as coleções", "Projetos"]
    assert lists[1].items == ["Todas as hashtags", "desenho", "leitura"]
    assert lists[0].selection == (1,) and lists[1].selection == (2,)
    dialog.toggle_favorites()
    assert dialog.favorites_button.configure_options["text"] == "★ Somente favoritas"
    dialog.apply()
    assert dialog.result == ("collection-projects", "leitura", True)

    cancelled = ui.FilterDialog(FakePasswordParent(), [], [], None, None)
    assert cancelled.window.bindings["<Escape>"](None) == "break"
    assert cancelled.result is None and cancelled.window.destroyed


def test_ui_does_not_import_platform_ttk_widgets():
    assert not hasattr(ui, "ttk")


def test_search_control_uses_application_entry_with_clear_and_escape_bindings(monkeypatch):
    entry = FakeSearchEntry()
    options = {}
    buttons = []
    monkeypatch.setattr(ui.tk, "Frame", FakeEditorWidget)

    def make_search_entry(*_args, **entry_options):
        options.update(entry_options)
        return entry

    monkeypatch.setattr(ui.tk, "Entry", make_search_entry)

    def make_search_button(*args, **button_options):
        buttons.append((args, button_options))
        return FakeEditorWidget()

    monkeypatch.setattr(ui, "make_button", make_search_button)
    app = bare_app()
    app.sort_mode = ui.DEFAULT_SORT_MODE

    ui.build_search(FakeEditorWidget(), app)

    assert entry.value == app.search_placeholder
    assert options["fg"] == ui.THEME.muted
    assert buttons[0][0][1:3] == ("Filtrar ▾", "secondary")
    assert buttons[0][1]["command"] == app.choose_filters
    assert buttons[0][1]["state"] == "disabled"
    assert buttons[1][0][1:3] == (app._sort_button_text(), "secondary")
    assert buttons[1][1]["command"] == app.choose_sort
    assert buttons[1][1]["state"] == "disabled"
    assert {"<FocusIn>", "<FocusOut>", "<KeyRelease>", "<Escape>"} <= set(entry.bindings)
    entry.bindings["<FocusIn>"](None)
    assert entry.value == "" and not app.search_placeholder_visible
    entry.insert(0, "sintético")
    entry.bindings["<KeyRelease>"](None)
    assert app.search_query == "sintético"
    assert entry.bindings["<Escape>"](None) == "break"
    assert entry.value == "" and app.search_query == ""


def test_search_is_enabled_only_when_a_vault_is_open():
    app = bare_app()
    app.sort_mode = ui.DEFAULT_SORT_MODE
    app.search_placeholder = "Buscar"
    app.search_entry = Mock()
    app.filter_button = Mock()
    app.sort_button = Mock()
    app.status = Mock()
    app.status_detail = Mock()
    app.close_button = Mock()
    app.render_state = Mock()

    app.show_locked()
    assert app.search_query == ""
    app.search_area.pack.assert_not_called()
    app.search_area.pack_forget.assert_called_once_with()
    assert app.welcome_area.pack.call_args.kwargs["before"] is app.state_area
    app.search_entry.configure.assert_any_call(state="disabled", fg=ui.THEME.muted)
    app.filter_button.configure.assert_any_call(text="Filtrar ▾")
    app.filter_button.configure.assert_called_with(state="disabled", cursor="arrow", fg=ui.THEME.muted)
    app.sort_button.configure.assert_any_call(text="Ordenar: edição ↓ ▾")
    app.sort_button.configure.assert_called_with(state="disabled", cursor="arrow", fg=ui.THEME.muted)
    app.search_area.reset_mock()

    session = Mock(path=Path("synthetic.cpv"), snapshot=Mock(document={"entries": [], "collections": []}))
    app.show_unlocked(session)

    app.welcome_area.pack_forget.assert_called_once_with()
    app.search_entry.configure.assert_called_with(state="normal")
    app.filter_button.configure.assert_called_with(state="normal", cursor=ui.CLICKABLE_CURSOR, fg=ui.THEME.ink)
    app.sort_button.configure.assert_called_with(state="normal", cursor=ui.CLICKABLE_CURSOR, fg=ui.THEME.ink)
    app.search_area.pack.assert_called_once_with(fill="x", before=app.state_area)


def test_switching_vaults_clears_ephemeral_search_and_filters():
    app = bare_app()
    app._activate = ui.CadernoApp._activate.__get__(app)
    app.session = Mock()
    app.search_placeholder = "Buscar"
    app.search_entry = Mock()
    app.filter_button = Mock()
    app.sort_button = Mock()
    app.search_query = "termo privado"
    app.collection_filter_id = "old-collection"
    app.tag_filter = "old-tag"
    app.new_entry_collection_id = "old-collection"
    app.status = Mock()
    app.status_detail = Mock()
    app.close_button = Mock()
    new_session = Mock(
        path=Path("synthetic-new-vault.cpv"),
        snapshot=Mock(document={"entries": [], "collections": []}),
    )

    app._activate(new_session)

    assert app.search_query == ""
    assert app.collection_filter_id is None and app.tag_filter is None
    assert app.new_entry_collection_id is None
    assert app.sort_mode == ui.DEFAULT_SORT_MODE
    assert app.search_entry.insert.call_args.args == (0, "Buscar")
    app.filter_button.configure.assert_any_call(text="Filtrar ▾")
    app.filter_button.configure.assert_any_call(state="disabled", cursor="arrow", fg=ui.THEME.muted)
    app.filter_button.configure.assert_called_with(state="normal", cursor=ui.CLICKABLE_CURSOR, fg=ui.THEME.ink)
    app.sort_button.configure.assert_any_call(text="Ordenar: edição ↓ ▾")
    app.sort_button.configure.assert_any_call(state="disabled", cursor="arrow", fg=ui.THEME.muted)
    app.sort_button.configure.assert_called_with(state="normal", cursor=ui.CLICKABLE_CURSOR, fg=ui.THEME.ink)


def test_unsaved_dialog_binds_save_discard_and_cancel_shortcuts(monkeypatch):
    install_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())

    saved = ui.UnsavedChangesDialog(FakePasswordParent())
    assert "<Command-s>" in saved.window.bindings
    saved.window.bindings["<Command-s>"](None)
    assert saved.result == "save" and saved.window.destroyed

    discarded = ui.UnsavedChangesDialog(FakePasswordParent())
    discarded.window.bindings["<Command-BackSpace>"](None)
    assert discarded.result == "discard" and discarded.window.destroyed

    cancelled = ui.UnsavedChangesDialog(FakePasswordParent())
    cancelled.window.bindings["<Escape>"](None)
    assert cancelled.result == "cancel" and cancelled.window.destroyed


def test_ask_password_waits_for_dialog_and_returns_cancel_value(monkeypatch):
    dialog = Mock(window=object(), result=None)
    monkeypatch.setattr(ui, "PasswordDialog", Mock(return_value=dialog))
    parent = FakePasswordParent()

    result = ui.ask_password(parent, "Abrir", "Digite a senha", "Abrir")

    assert result is None
    assert parent.waited_window is dialog.window


def test_last_vault_restore_waits_until_main_window_is_mapped():
    root = Mock()
    app = type("App", (), {"root": root, "_restore_binding": "binding-1", "restore_last_vault": Mock()})()

    ui.CadernoApp._restore_after_map(app, type("Event", (), {"widget": object()})())
    root.unbind.assert_not_called()

    ui.CadernoApp._restore_after_map(app, type("Event", (), {"widget": root})())

    root.unbind.assert_called_once_with("<Map>", "binding-1")
    root.after_idle.assert_called_once_with(app.restore_last_vault)


def test_create_activates_and_remembers_only_after_password_confirmation(tmp_path, monkeypatch):
    app = bare_app()
    monkeypatch.delenv("CADERNO_CONFIG_DIR", raising=False)
    target = tmp_path / "new.cpv"
    session = object()
    monkeypatch.setattr(ui, "ask_path", lambda *_args: target)
    answers = iter(("passphrase", "passphrase"))
    ask_password = Mock(side_effect=lambda *_args: next(answers))
    monkeypatch.setattr(ui, "ask_password", ask_password)
    create = Mock(return_value=session)
    monkeypatch.setattr(ui, "create_vault", create)
    monkeypatch.setattr(ui, "show_alert", Mock())

    app.create()

    assert [call.args[1:] for call in ask_password.call_args_list] == [
        ("Criar base", "Escolha uma senha para esta base.", "Continuar"),
        ("Confirmar senha", "Digite a senha novamente para confirmar.", "Confirmar"),
    ]
    create.assert_called_once()
    app._activate.assert_called_once_with(session)
    app._remember_path.assert_called_once_with(Path(target))


def test_create_with_mismatched_password_does_not_create_or_remember(monkeypatch):
    app = bare_app()
    monkeypatch.setattr(ui, "ask_path", lambda *_args: Path("/tmp/new.cpv"))
    answers = iter(("first", "second"))
    monkeypatch.setattr(ui, "ask_password", lambda *_args: next(answers))
    create = Mock()
    monkeypatch.setattr(ui, "create_vault", create)
    monkeypatch.setattr(ui, "show_alert", Mock())

    app.create()

    create.assert_not_called()
    app._activate.assert_not_called()
    app._remember_path.assert_not_called()


def test_cancelled_create_picker_does_not_prompt_or_discard_editor_draft(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "Rascunho que deve ficar"
    monkeypatch.setattr(ui, "ask_path", lambda *_args: None)
    unsaved_prompt = Mock()
    monkeypatch.setattr(ui, "ask_unsaved_changes", unsaved_prompt)

    app.create()

    unsaved_prompt.assert_not_called()
    assert app.title_entry.value == "Rascunho que deve ficar"


def test_create_existing_vault_name_alerts_and_preserves_editor_draft(tmp_path, monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "Rascunho que deve ficar"
    target = tmp_path / "already-exists.cpv"
    target.touch()
    monkeypatch.delenv("CADERNO_UI_TEST_PROFILE", raising=False)
    monkeypatch.setattr(ui, "ask_path", lambda *_args: target)
    unsaved_prompt = Mock()
    ask_password = Mock()
    monkeypatch.setattr(ui, "ask_unsaved_changes", unsaved_prompt)
    monkeypatch.setattr(ui, "ask_password", ask_password)
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    app.create()

    unsaved_prompt.assert_not_called()
    ask_password.assert_not_called()
    app._activate.assert_not_called()
    assert app.title_entry.value == "Rascunho que deve ficar"
    showerror.assert_called_once_with(
        app.root, "Não foi possível criar", "Já existe uma base com esse nome nesta pasta."
    )


def test_create_file_appearing_after_selection_shows_duplicate_vault_alert(tmp_path, monkeypatch):
    app = bare_app()
    target = tmp_path / "created-concurrently.cpv"
    monkeypatch.delenv("CADERNO_UI_TEST_PROFILE", raising=False)
    monkeypatch.setattr(ui, "ask_path", lambda *_args: target)
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "passphrase")
    create = Mock(side_effect=FileExistsError(target))
    monkeypatch.setattr(ui, "create_vault", create)
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)

    app.create()

    create.assert_called_once()
    app._activate.assert_not_called()
    app._remember_path.assert_not_called()
    alert.assert_called_once_with(
        app.root, "Não foi possível criar", "Já existe uma base com esse nome nesta pasta."
    )


def test_rejected_test_profile_path_does_not_touch_pending_draft(tmp_path, monkeypatch):
    app = bare_app()
    profile = tmp_path / "synthetic-profile"
    profile.mkdir()
    app.session = Mock()
    app.title_entry.value = "Rascunho"
    monkeypatch.setenv("CADERNO_UI_TEST_PROFILE", str(profile))
    ask_unsaved = Mock()
    monkeypatch.setattr(ui, "ask_unsaved_changes", ask_unsaved)
    monkeypatch.setattr(ui, "show_alert", Mock())

    app.unlock(tmp_path / "outside.cpv")

    ask_unsaved.assert_not_called()
    assert app.title_entry.value == "Rascunho"


def test_unlock_success_activates_and_remembers_path(tmp_path, monkeypatch):
    app = bare_app()
    monkeypatch.delenv("CADERNO_CONFIG_DIR", raising=False)
    path = tmp_path / "existing.cpv"
    session = object()
    ask_password = Mock(return_value="passphrase")
    monkeypatch.setattr(ui, "ask_password", ask_password)
    open_file = Mock(return_value=session)
    monkeypatch.setattr(ui, "open_vault", open_file)

    app.unlock(path)

    ask_password.assert_called_once_with(
        app.root, "Abrir base", "Digite a senha desta base para desbloqueá-la.", "Abrir base"
    )
    open_file.assert_called_once_with(path, "passphrase")
    app._activate.assert_called_once_with(session)
    app._remember_path.assert_called_once_with(path)


def test_unlock_failure_keeps_current_session_and_does_not_remember(monkeypatch):
    app = bare_app()
    monkeypatch.delenv("CADERNO_CONFIG_DIR", raising=False)
    original_session = object()
    app.session = original_session
    app.title_entry.value = "Rascunho a preservar"
    app.body_editor.value = "Conteúdo a preservar"
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "wrong")
    monkeypatch.setattr(ui, "open_vault", Mock(side_effect=ValueError("secret detail")))
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    app.unlock(Path("invalid.cpv"))

    app._activate.assert_not_called()
    app._remember_path.assert_not_called()
    assert app.session is original_session
    assert app.title_entry.value == "Rascunho a preservar"
    assert app.body_editor.value == "Conteúdo a preservar"
    assert "secret detail" not in showerror.call_args.args[2]


def test_cancelled_unlock_keeps_old_session_and_closes_candidate(monkeypatch):
    app = bare_app()
    current = Mock(path=Path("current.cpv"))
    candidate = Mock()
    app.session = current
    app.title_entry.value = "Rascunho a preservar"
    app.body_editor.value = "Conteúdo a preservar"
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "synthetic-password")
    monkeypatch.setattr(ui, "open_vault", Mock(return_value=candidate))
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")

    app.unlock(Path("other.cpv"))

    candidate.close.assert_called_once_with()
    app._activate.assert_not_called()
    app._remember_path.assert_not_called()
    assert app.session is current
    assert app.title_entry.value == "Rascunho a preservar"
    assert app.body_editor.value == "Conteúdo a preservar"


def test_unlocking_current_vault_is_noop_and_preserves_dirty_editor(monkeypatch, tmp_path):
    app = bare_app()
    path = tmp_path / "current.cpv"
    app.session = Mock(path=path)
    app.title_entry.value = "Rascunho a preservar"
    ask_password = Mock()
    monkeypatch.setattr(ui, "ask_password", ask_password)
    monkeypatch.setattr(ui, "open_vault", Mock())

    app.unlock(path)

    ask_password.assert_not_called()
    ui.open_vault.assert_not_called()
    assert app.title_entry.value == "Rascunho a preservar"


def test_close_vault_closes_session_and_returns_to_locked_state():
    app = bare_app()
    session = Mock()
    app.session = session
    app.show_locked = Mock()

    app.close_vault()

    session.close.assert_called_once_with()
    assert app.session is None
    app.show_locked.assert_called_once_with()


def test_save_new_note_creates_entry_with_schema_fields(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.session.snapshot = VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "collection-1", "name": "Geral"}],
        "attachments": [],
        "entries": [],
    })
    app.title_entry.value = "  Ideia nova  "
    app.body_editor.value = "Corpo sintético"
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app.save_entry()

    saved = app.session.save.call_args.args[0]
    entry = saved.document["entries"][0]
    assert entry["title"] == "Ideia nova"
    assert entry["body_markdown"] == "Corpo sintético"
    assert entry["collection_id"] == "collection-1"
    assert entry["tags"] == [] and entry["attachments"] == []
    assert entry["created_at"].endswith("Z")
    assert entry["updated_at"] == entry["created_at"]
    assert entry["published_at"] is None and entry["favorite"] is False
    assert app.active_entry_id == entry["id"]
    assert app.saved_title == "Ideia nova"


def test_save_edit_preserves_created_time_tags_favorite_and_attachments(monkeypatch):
    app = bare_app()
    document = {
        "schema_version": 1,
        "collections": [{"id": "collection-1", "name": "Geral"}],
        "attachments": [{
            "id": "attachment-1", "entry_id": "entry-1", "filename": "pixel.png",
            "media_type": "image/png",
        }],
        "entries": [{
            "id": "entry-1", "title": "Antes", "body_markdown": "Texto antigo",
            "collection_id": "collection-1", "tags": ["sintética"],
            "created_at": "2026-10-24T09:00:00Z", "updated_at": "2026-10-24T09:00:00Z",
            "published_at": None, "favorite": True, "attachments": ["attachment-1"],
        }],
    }
    app.session = Mock()
    attachment = VaultAttachment(
        "attachment-1", "pixel.png", "image/png",
        (Path(__file__).parent / "fixtures" / "pixel.png").read_bytes(),
    )
    app.session.snapshot = VaultSnapshot(document, [attachment])
    app.editor_attachments = [attachment]
    app.saved_editor_attachments = (attachment,)
    app.active_entry_id = "entry-1"
    app.title_entry.value = "Depois"
    app.body_editor.value = "Texto editado"
    app.saved_title = "Antes"
    app.saved_body = "Texto antigo"
    app.favorite_choice = True
    app.saved_favorite = True
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert app.save_entry()

    saved = app.session.save.call_args.args[0]
    entry = saved.document["entries"][0]
    assert entry["title"] == "Depois" and entry["body_markdown"] == "Texto editado"
    assert entry["created_at"] == document["entries"][0]["created_at"]
    assert entry["tags"] == ["sintética"] and entry["favorite"] is True
    assert entry["attachments"] == ["attachment-1"]
    assert saved.document["attachments"] == document["attachments"]


def test_save_without_title_keeps_editor_open(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "   "
    app.body_editor.value = "Corpo que não deve sumir"
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    assert not app.save_entry()

    app.session.save.assert_not_called()
    assert app.body_editor.value == "Corpo que não deve sumir"
    showerror.assert_called_once()


def test_saving_unchanged_existing_note_does_not_rewrite_the_vault():
    app = bare_app()
    app.session = Mock()
    app.active_entry_id = "entry-1"
    app.title_entry.value = "Already saved"
    app.body_editor.value = "Unchanged body"
    app.saved_title = "Already saved"
    app.saved_body = "Unchanged body"

    assert app.save_entry()

    app.session.save.assert_not_called()


def test_failed_save_keeps_draft_and_saved_baseline(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.session.snapshot = VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "c", "name": "Geral"}],
        "attachments": [], "entries": [],
    })
    app.session.save.side_effect = OSError("synthetic failure")
    app.title_entry.value = "Rascunho"
    app.body_editor.value = "Não perder"
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    assert not app.save_entry()

    assert app.title_entry.value == "Rascunho"
    assert app.body_editor.value == "Não perder"
    assert app.saved_title == "" and app.active_entry_id is None
    showerror.assert_called_once()


def test_uncertain_durability_treats_visible_snapshot_as_saved(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.session.snapshot = VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "c", "name": "Geral"}],
        "attachments": [], "entries": [],
    })

    def save_with_uncertain_durability(updated):
        app.session.snapshot = updated
        raise ui.DurabilityUncertainError("synthetic")

    app.session.save.side_effect = save_with_uncertain_durability
    app.title_entry.value = "Alteração visível"
    app.body_editor.value = "Conteúdo"
    warning = Mock()
    monkeypatch.setattr(ui, "show_alert", warning)

    assert not app.save_entry()

    assert app.saved_title == "Alteração visível"
    assert app.session.snapshot.document["entries"][0]["title"] == app.saved_title
    warning.assert_called_once()


def test_uncertain_durability_does_not_close_vault_from_same_action(monkeypatch):
    app = bare_app()
    session = Mock()
    session.snapshot = VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "c", "name": "Geral"}],
        "attachments": [], "entries": [],
    })
    app.session = session
    app.title_entry.value = "Gravado com durabilidade incerta"
    app.body_editor.value = "Conteúdo"
    app.show_locked = Mock()

    def uncertain_save(updated):
        session.snapshot = updated
        raise ui.DurabilityUncertainError("synthetic")

    session.save.side_effect = uncertain_save
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "save")
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert not app.close_vault()

    session.close.assert_not_called()
    assert app.session is session
    assert app.session.snapshot.document["entries"][0]["title"] == app.saved_title
    assert not app._has_pending_changes()


def test_pending_changes_can_be_saved_discarded_or_cancelled(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "Alteração"
    app.save_entry = Mock(return_value=True)
    ask = Mock(side_effect=("cancel", "discard", "save"))
    monkeypatch.setattr(ui, "ask_unsaved_changes", ask)

    assert not app._confirm_pending_changes()
    assert app._confirm_pending_changes()
    assert app._confirm_pending_changes()
    app.save_entry.assert_called_once_with()


def test_cancelled_note_switch_restores_previous_selection(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.active_entry_id = "entry-old"
    app.note_entry_ids = ["entry-old", "entry-new"]
    app.note_list = Mock()
    app.title_entry.value = "Rascunho"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")

    app.select_entry("entry-new")

    assert app.active_entry_id == "entry-old"
    app.note_list.selection_clear.assert_called_once_with(0, "end")
    app.note_list.selection_set.assert_called_once_with(0)
    app.refresh_notes.assert_not_called()


def test_selecting_active_note_does_not_prompt_or_replace_draft(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.active_entry_id = "entry-old"
    app.title_entry.value = "Rascunho"
    ask = Mock(side_effect=AssertionError("seleção repetida não deve abrir modal"))
    monkeypatch.setattr(ui, "ask_unsaved_changes", ask)

    app.select_entry("entry-old")

    ask.assert_not_called()
    app.refresh_notes.assert_not_called()
    assert app.title_entry.value == "Rascunho"


def test_pending_confirmation_rejects_reentrant_requests(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "Rascunho"

    def answer(_parent):
        assert not app._confirm_pending_changes()
        return "cancel"

    ask = Mock(side_effect=answer)
    monkeypatch.setattr(ui, "ask_unsaved_changes", ask)

    assert not app._confirm_pending_changes()
    assert not app._pending_confirmation
    ask.assert_called_once_with(app.root)


@pytest.mark.parametrize("window_system", ["aqua", "x11"])
def test_close_handlers_route_window_shortcut_and_aqua_menu_to_safe_close(window_system):
    app = bare_app()
    app.root = Mock()
    app.root.tk.call.return_value = window_system

    app._configure_close_handlers()

    app.root.protocol.assert_called_once_with("WM_DELETE_WINDOW", app.close_app)
    app.root.bind.assert_called_once_with("<Command-q>", app._close_app_shortcut)
    if window_system == "aqua":
        app.root.createcommand.assert_called_once_with("::tk::mac::Quit", app.close_app)
    else:
        app.root.createcommand.assert_not_called()


def test_close_app_rejects_reentrant_request_and_consumes_shortcut():
    app = bare_app()
    app.root = Mock()
    app.close_vault = Mock(side_effect=lambda: not app.close_app())

    assert app._close_app_shortcut() == "break"

    app.close_vault.assert_called_once_with()
    app.root.destroy.assert_called_once_with()
    assert not app._closing


def test_close_vault_cancel_preserves_session_and_pending_text(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "Rascunho"
    app.body_editor.value = "Texto"
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: "cancel")

    assert not app.close_vault()

    app.session.close.assert_not_called()
    assert app.session is not None
    assert app.body_editor.value == "Texto"


def test_closing_app_after_closing_vault_does_not_read_destroyed_editor():
    app = bare_app()
    app.root = Mock()
    session = Mock()
    app.session = session
    app.show_locked = Mock()
    old_title, old_body = app.title_entry, app.body_editor

    assert app.close_vault()
    assert app.title_entry is app.body_editor is None
    old_title.get = Mock(side_effect=AssertionError("widget should not be read"))
    old_body.get = Mock(side_effect=AssertionError("widget should not be read"))
    app.close_app()

    app.root.destroy.assert_called_once_with()
    session.close.assert_called_once_with()


def test_shortcut_handlers_keep_cancel_and_discard_distinct(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app.title_entry.value = "Rascunho"
    app.save_entry = Mock()
    decisions = iter(("cancel", "discard", "save"))
    monkeypatch.setattr(ui, "ask_unsaved_changes", lambda _parent: next(decisions))

    assert app._editor_escape_shortcut() == "break"
    assert app.title_entry.value == "Rascunho"
    assert app._editor_escape_shortcut() == "break"
    assert app._editor_escape_shortcut() == "break"
    app.save_entry.assert_called_once_with()


def test_command_s_handler_saves_and_consumes_key_event():
    app = bare_app()
    app.save_entry = Mock()

    assert app._save_shortcut() == "break"
    app.save_entry.assert_called_once_with()


def test_hashtag_parser_trims_prefixes_and_removes_duplicates():
    assert ui.CadernoApp._parse_tags(" #Ideia, projeto, ##Ideia, , # ") == ["Ideia", "projeto"]


def test_collection_editor_labels_avoid_generated_and_literal_suffix_collisions():
    document = {"collections": [
        {"id": "collection-one", "name": "Ideias"},
        {"id": "collection-two", "name": "Ideias"},
        {"id": "collection-literal", "name": "Ideias · 1"},
        {"id": "collection-nested", "name": "Ideias · 1 (2)"},
    ]}

    options = ui.CadernoApp._collection_options(document)
    labels_by_identifier = dict(options)

    assert len({identifier for identifier, _label in options}) == len(options)
    assert {identifier for identifier, _label in options} == {
        "collection-one", "collection-two", "collection-literal", "collection-nested",
    }
    assert labels_by_identifier["collection-one"] == "Ideias · 1"
    assert labels_by_identifier["collection-literal"] == "Ideias · 1 (2)"
    assert labels_by_identifier["collection-nested"] == "Ideias · 1 (2) (2)"


def test_collection_options_follow_choice_dialog_id_label_contract(monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    lists = []
    monkeypatch.setattr(
        ui.tk, "Listbox",
        lambda *_args, **options: lists.append(FakePathListbox(**options)) or lists[-1],
    )
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    options = ui.CadernoApp._collection_options({"collections": [
        {"id": "default", "name": "Geral"},
        {"id": "collection-ideas", "name": "Ideias"},
    ]})

    dialog = ui.ChoiceDialog(
        FakePasswordParent(), "Coleção da nota", "Escolha:", options,
        "collection-ideas",
    )

    assert options == [("default", "Geral"), ("collection-ideas", "Ideias")]
    assert lists[0].items == ["Geral", "Ideias"]
    assert lists[0].selection == (1,)
    assert dialog.window.bindings["<Return>"](None) == "break"
    assert dialog.result == "collection-ideas"


@pytest.mark.parametrize(("body", "expected"), [
    ("", "0 palavras"),
    ("# **...** —   😊", "0 palavras"),
    ("**Capítulo**", "1 palavra"),
    ("Capi\u0301tulo", "1 palavra"),
    ("O *pôr-do-sol*\nà beira d’água!", "5 palavras"),
    ("Um,dois\t3\n\nquatro", "4 palavras"),
])
def test_word_count_uses_body_words_without_markdown_punctuation(body, expected):
    assert ui.word_count_label(body) == expected


def test_note_editor_binds_save_and_cancel_shortcuts_to_all_editable_fields(monkeypatch):
    app = bare_app()
    app.editor_panel = FakeEditorWidget()
    app.session = Mock(snapshot=VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "collection-1", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    app.save_entry = Mock()
    app._confirm_pending_changes = Mock()
    for widget_name in ("Label", "Frame", "Entry", "Text", "Scrollbar"):
        monkeypatch.setattr(ui.tk, widget_name, FakeEditorWidget)
    monkeypatch.setattr(ui.tk, "StringVar", FakeStringVar)
    monkeypatch.setattr(ui.CadernoApp, "_render_attachment_panel", Mock())
    monkeypatch.setattr(
        ui, "make_button",
        lambda _parent, label, _variant, pady=0, command=None, **_kwargs:
        FakeDialogWidget(text=label, command=command),
    )

    entry = {
        "id": "entry-dates", "title": "Nota com datas", "body_markdown": "Texto",
        "collection_id": "collection-1", "tags": [], "favorite": False,
        "created_at": "2026-10-20T12:34:56Z", "updated_at": "2026-10-30T14:20:00Z",
    }
    ui.CadernoApp._render_note_editor(app, entry)

    assert app.focus_button.options["command"] == app.toggle_note_focus
    assert app.focus_button.options["text"] == "Expandir escrita  ⌃⌘E"
    assert app.letter_mode_button.options == {
        "text": "Modo Carta  ⌃⌘L", "command": app.toggle_letter_mode,
    }
    assert app.title_dates.options["text"] == ui.CadernoApp._format_note_dates(entry)
    assert "Criada em 20/10/2026" in app.title_dates.options["text"]
    assert "Modificada em 30/10/2026" in app.title_dates.options["text"]
    assert app.title_dates.options["text"].count(" às ") == 2
    for time in app.title_dates.options["text"].split(" às ")[1::2]:
        assert len(time[:5]) == 5 and time[2] == ":"
    assert app.collection_selector.configure_options == {
        "wraplength": 180, "justify": "left", "anchor": "w",
    }
    for field in (
        app.title_entry, app.tags_entry, app.collection_selector,
        app.favorite_button, app.export_note_button, app.body_editor,
    ):
        expected_bindings = {"<Command-s>", "<Escape>"}
        if field is app.body_editor:
            expected_bindings.update((
                "<KP_Enter>", "<<Modified>>", "<Destroy>", "<Command-b>", "<Command-i>",
                "<Command-v>", "<Control-v>",
            ))
        assert set(field.bindings) == expected_bindings
        field.bindings["<Command-s>"](None)
        field.bindings["<Escape>"](None)
    assert app.save_entry.call_count == 6
    assert app._confirm_pending_changes.call_count == 6


def test_note_focus_hides_and_restores_chrome_without_replacing_draft():
    app = ui.CadernoApp.__new__(ui.CadernoApp)
    widget_names = (
        "sidebar", "main_panel", "topbar", "content_panel",
        "attachment_panel", "search_area", "state_area", "note_list_panel",
        "editor_panel", "title_header", "title_entry", "metadata_panel",
        "title_dates", "body_header", "body_label", "body_frame", "body_surface",
        "body_content",
        "body_editor", "focus_button", "letter_mode_button",
    )
    for name in widget_names:
        setattr(app, name, FakePackWidget(side="left", fill="both", expand=True))
    app.title_entry.value = "Título de rascunho"
    app.body_editor.value = "Corpo longo de rascunho"
    app.collection_choice = FakeStringVar(value="Projetos")
    app.tags_entry = FakeTextField()
    app.tags_entry.value = "#rascunho"
    app.favorite_choice = True
    app.saved_favorite = False
    app.content_panel.configure_options = {}
    app.state_area.configure_options = {}
    app.root = Mock()
    app.root.bind.return_value = "focus-escape-binding"
    app.focus_mode = False
    app.letter_mode = False
    app._focus_pack_info = {}

    app._confirm_pending_changes = Mock()
    app.body_editor.bind("<Escape>", app._editor_escape_shortcut)
    app.body_editor.bind("<Command-v>", app._paste_clipboard_image)
    app.body_editor.bind("<Control-v>", app._paste_clipboard_image)
    escape = app.body_editor.bindings["<Escape>"]
    paste = app.body_editor.bindings["<Command-v>"]
    control_paste = app.body_editor.bindings["<Control-v>"]
    app.enter_note_focus()

    assert app.focus_mode
    assert all(getattr(app, name).manager == "" for name in (
        "sidebar", "topbar", "search_area",
        "note_list_panel", "title_header", "title_entry", "metadata_panel", "body_label",
        "title_dates",
    ))
    assert app.body_frame.manager == "pack"
    assert app.title_entry.value == "Título de rascunho"
    assert app.body_editor.value == "Corpo longo de rascunho"
    assert app.collection_choice.get() == "Projetos"
    assert app.tags_entry.value == "#rascunho"
    assert app.favorite_choice
    assert app.focus_button.configure_options["text"] == "Voltar ao caderno  ⌃⌘E"
    assert app.letter_mode_button.saved_pack_options == {"side": "right", "padx": (0, 8)}
    assert app.body_editor.bindings["<Escape>"] is escape
    assert app.body_editor.bindings["<Command-v>"] is paste
    assert app.body_editor.bindings["<Control-v>"] is control_paste
    assert escape(None) == "break"
    app._confirm_pending_changes.assert_not_called()

    assert not app.focus_mode
    assert all(getattr(app, name).manager == "pack" for name in (
        "sidebar", "topbar", "search_area",
        "note_list_panel", "title_header", "title_entry", "metadata_panel", "body_label",
        "title_dates",
    ))
    assert app.sidebar.saved_pack_options["before"] is app.main_panel
    assert app.topbar.saved_pack_options["before"] is app.content_panel
    assert app.metadata_panel.saved_pack_options["before"] is app.attachment_panel
    assert app.body_editor.bindings["<Command-v>"] is paste
    assert app.body_editor.bindings["<Control-v>"] is control_paste
    assert app.title_entry.value == "Título de rascunho"
    assert app.body_editor.value == "Corpo longo de rascunho"
    assert app.collection_choice.get() == "Projetos"
    assert app.tags_entry.value == "#rascunho"
    assert app.favorite_choice
    assert app.body_editor.bindings["<Escape>"] is escape
    assert escape(None) == "break"
    app._confirm_pending_changes.assert_called_once_with()
    assert app.focus_button.configure_options["text"] == "Expandir escrita  ⌃⌘E"
    assert app.letter_mode_button.configure_options["text"] == "Modo Carta  ⌃⌘L"
    assert app.letter_mode_button.manager == ""

    app.enter_note_focus()
    root_escape = app.root.bind.call_args.args[1]
    assert root_escape(None) == "break"
    assert not app.focus_mode
    assert app.root.unbind.call_count == 2


def test_save_without_title_exits_note_focus_before_focusing_hidden_field(monkeypatch):
    app = app_for_invalid_note_save(title="", tags="")
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert not app.save_entry()

    assert not app.focus_mode
    app.exit_note_focus.assert_called_once_with()
    app.title_entry.focus_set.assert_called_once_with()


def test_save_with_invalid_tag_exits_note_focus_before_focusing_hidden_field(monkeypatch):
    app = app_for_invalid_note_save(title="Nota válida", tags="#" + "x" * 257)
    monkeypatch.setattr(ui, "show_alert", Mock())

    assert not app.save_entry()

    assert not app.focus_mode
    app.exit_note_focus.assert_called_once_with()
    app.tags_entry.focus_set.assert_called_once_with()


def app_for_invalid_note_save(title, tags):
    app = bare_app()
    app.session = Mock(snapshot=Mock(document={
        "collections": [{"id": "collection-1", "name": "Geral"}],
    }))
    app.title_entry = Mock()
    app.title_entry.get.return_value = title
    app.body_editor = Mock()
    app.body_editor.get.return_value = "rascunho"
    app.tags_entry = Mock()
    app.tags_entry.get.return_value = tags
    app.collection_choice = FakeStringVar(value="Geral")
    app.collection_id_by_label = {"Geral": "collection-1"}
    app.editor_metadata_ready = True
    app.focus_mode = True
    app.exit_note_focus = Mock(side_effect=lambda: setattr(app, "focus_mode", False))
    return app


def test_note_editor_connects_vertical_scrollbar_to_text_widget(monkeypatch):
    app = bare_app()
    app.editor_panel = FakeEditorWidget()
    app.session = Mock(snapshot=VaultSnapshot({
        "schema_version": 1, "collections": [{"id": "collection-1", "name": "Geral"}],
        "attachments": [], "entries": [],
    }))
    widgets = []

    def create_widget(*args, **options):
        widget = FakeEditorWidget(*args, **options)
        widgets.append(widget)
        return widget

    for widget_name in ("Label", "Frame", "Entry", "Text", "Scrollbar"):
        monkeypatch.setattr(ui.tk, widget_name, create_widget)
    monkeypatch.setattr(ui.tk, "StringVar", FakeStringVar)
    monkeypatch.setattr(ui.CadernoApp, "_render_attachment_panel", Mock())
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())

    ui.CadernoApp._render_note_editor(app, None)

    scrollbar = next(widget for widget in widgets if widget.options.get("orient") == "vertical")
    assert scrollbar.options["command"] == app.body_editor.yview
    assert scrollbar.pack_options == [{"side": "right", "fill": "y"}]
    assert app.body_editor.configure_options["yscrollcommand"] == scrollbar.set
    keypad_binding = app.body_editor.bindings["<KP_Enter>"]
    assert keypad_binding.__self__ is app
    assert keypad_binding.__func__ is ui.CadernoApp._insert_note_newline


def test_main_window_applies_minimum_size_from_shared_layout(monkeypatch):
    root = Mock()
    monkeypatch.setattr(ui, "configure_fonts", Mock())
    monkeypatch.setattr(ui, "build_sidebar", Mock())
    monkeypatch.setattr(ui, "build_main_panel", Mock())
    monkeypatch.setattr(ui.CadernoApp, "show_locked", Mock())
    monkeypatch.setattr(ui.tk, "Frame", FakeEditorWidget)

    ui.CadernoApp(root)

    root.geometry.assert_called_once_with("1180x760")
    root.minsize.assert_called_once_with(1000, 620)
    assert ("<Command-n>", ui.CadernoApp._new_entry_shortcut) in [
        (call.args[0], call.args[1].__func__)
        for call in root.bind.call_args_list
        if hasattr(call.args[1], "__func__")
    ]
    assert ("<Control-Command-e>", ui.CadernoApp._toggle_note_focus_shortcut) in [
        (call.args[0], call.args[1].__func__)
        for call in root.bind.call_args_list
        if hasattr(call.args[1], "__func__")
    ]
    expected_shortcuts = {
        "<Command-j>": ui.CadernoApp._focus_body_shortcut,
        "<Command-f>": ui.CadernoApp._focus_search_shortcut,
        "<Command-k>": ui.CadernoApp._collection_switcher_shortcut,
    }
    actual_shortcuts = {
        call.args[0]: call.args[1].__func__
        for call in root.bind.call_args_list if hasattr(call.args[1], "__func__")
    }
    assert all(actual_shortcuts[key] is handler for key, handler in expected_shortcuts.items())


def test_new_entry_inherits_the_current_collection_after_pending_changes_are_resolved():
    app = bare_app()
    app.title_entry = Mock()
    app.session = Mock()
    app._confirm_pending_changes = Mock(return_value=True)
    app._editor_metadata = Mock(return_value=("collection-current", []))

    app.new_entry()

    assert app.new_entry_collection_id == "collection-current"
    app.title_entry.focus_set.assert_called_once_with()
    assert app.active_entry_id is None
    app.refresh_notes.assert_called_once_with()


def test_new_entry_editor_uses_the_inherited_collection(monkeypatch):
    app = bare_app()
    app.session = Mock(snapshot=VaultSnapshot({
        "schema_version": 1,
        "collections": [
            {"id": "collection-default", "name": "Geral"},
            {"id": "collection-current", "name": "Projetos"},
        ],
        "attachments": [], "entries": [],
    }))
    app.new_entry_collection_id = "collection-current"
    app.editor_panel = object()
    monkeypatch.setattr(ui.tk, "StringVar", FakeStringVar)

    ui.CadernoApp._initialize_editor_metadata(app, None)

    assert app.collection_choice.get() == "Projetos"
    assert app.saved_collection_id == "collection-current"


def test_new_note_and_focus_shortcut_handlers_consume_the_key_event():
    app = bare_app()
    app.new_entry = Mock()
    app.toggle_note_focus = Mock()
    app.session = Mock()
    app.body_editor = Mock()

    assert app._new_entry_shortcut() == "break"
    app.new_entry.assert_called_once_with()
    assert app._toggle_note_focus_shortcut() == "break"
    app.toggle_note_focus.assert_called_once_with()

    app.session = None
    assert app._toggle_note_focus_shortcut() == "break"
    app.toggle_note_focus.assert_called_once_with()


def test_focus_body_shortcut_opens_markdown_editing_and_focuses_body():
    app = bare_app()
    app.session = Mock()
    app.body_mode = "preview"
    app.body_editor = Mock()
    app.toggle_body_preview = Mock()

    assert app._focus_body_shortcut() == "break"

    app.toggle_body_preview.assert_called_once_with()
    app.body_editor.focus_set.assert_called_once_with()


def test_focus_search_shortcut_exits_focus_and_selects_query():
    app = bare_app()
    app.session = Mock()
    app.focus_mode = True
    app.exit_note_focus = Mock()
    app.search_placeholder = "Buscar"
    app.search_placeholder_visible = True
    app.search_entry = Mock()

    assert app._focus_search_shortcut() == "break"

    app.exit_note_focus.assert_called_once_with()
    app.search_entry.delete.assert_called_once_with(0, "end")
    app.search_entry.focus_set.assert_called_once_with()
    app.search_entry.selection_range.assert_called_once_with(0, "end")


def test_collection_switcher_applies_only_the_collection_filter(monkeypatch):
    app = bare_app()
    app.session = Mock(snapshot=VaultSnapshot({
        "schema_version": 1,
        "collections": [{"id": "projects", "name": "Projetos"}],
        "attachments": [], "entries": [],
    }))
    app.collection_filter_id = None
    app._update_filter_button = Mock()
    app._populate_note_list = Mock()
    app._render_collection_list = Mock()
    monkeypatch.setattr(ui, "ask_collection_filter", Mock(return_value=(True, "projects")))

    assert app._collection_switcher_shortcut() == "break"

    assert app.collection_filter_id == "projects"
    app._update_filter_button.assert_called_once_with()
    app._populate_note_list.assert_called_once_with()
    app._render_collection_list.assert_called_once_with()


def test_collection_search_dialog_filters_and_chooses_by_keyboard(monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui.tk, "Entry", FakeSearchEntry)
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    dialog = ui.CollectionSearchDialog(
        FakePasswordParent(),
        [("projects", "Projetos"), ("personal", "Pessoal")],
        "personal",
    )
    assert dialog.result_list.items == ["Todas as coleções", "Projetos", "Pessoal"]
    assert dialog.result_list.selection == (2,)
    assert {"<KeyRelease>", "<Down>", "<Up>"} <= set(dialog.search_entry.bindings)

    dialog.search_entry.value = "proj"
    dialog._filter_options()
    assert dialog.result_list.items == ["Projetos"]
    assert dialog._choose_event(None) == "break"
    assert dialog.result == (True, "projects")


def test_collection_search_dialog_handles_no_results_and_escape(monkeypatch):
    install_path_dialog_widgets(monkeypatch)
    monkeypatch.setattr(ui.tk, "Entry", FakeSearchEntry)
    monkeypatch.setattr(ui, "make_button", lambda *_args, **_kwargs: FakeDialogWidget())
    dialog = ui.CollectionSearchDialog(FakePasswordParent(), [("projects", "Projetos")], None)
    dialog.search_entry.value = "missing"
    dialog._filter_options()

    assert dialog.result_list.items == ["Nenhuma coleção encontrada"]
    dialog.choose()
    assert dialog.result is None and not dialog.window.destroyed
    assert dialog._cancel_event(None) == "break"
    assert dialog.window.destroyed


def test_expanded_editor_layout_applies_and_removes_margins_and_background():
    app = bare_app()
    app.body_frame = FakeEditorWidget()
    app.body_surface = FakeEditorWidget()
    app.body_content = FakeEditorWidget()
    app.editor_panel = FakeEditorWidget()
    app.body_editor = FakeEditorWidget()

    ui.CadernoApp._configure_focus_editor_layout(app, True)

    assert app.body_frame.pack_configure_options == {
        "padx": ui.THEME.layout.focus_editor_horizontal_margin,
    }
    assert app.body_frame.configure_options == {"bg": ui.THEME.panel}
    assert app.body_editor.configure_options == {"highlightthickness": 0}

    ui.CadernoApp._configure_focus_editor_layout(app, False)

    assert app.body_frame.pack_configure_options == {"padx": 0}
    assert app.body_frame.configure_options == {"bg": ui.THEME.state_panel}
    assert app.body_editor.configure_options == {
        "highlightthickness": ui.THEME.layout.highlight_thickness,
    }


def test_letter_mode_centers_fixed_paper_and_toggles_back_to_wide_layout():
    app = bare_app()
    app.body_frame = FakeEditorWidget()
    app.body_surface = FakeEditorWidget()
    app.body_content = FakeEditorWidget()
    app.editor_panel = FakeEditorWidget()
    app.body_editor = FakeEditorWidget()
    app.focus_mode = True
    app.letter_mode_button = FakeDialogWidget(text="Modo Carta")

    ui.CadernoApp.toggle_letter_mode(app)

    assert app.letter_mode
    assert app.body_frame.configure_options == {"bg": ui.THEME.paper}
    assert app.body_surface.configure_options == {
        "bg": ui.THEME.panel,
        "width": ui.THEME.layout.focus_letter_page_width,
        "padx": 0,
    }
    assert app.body_content.configure_options == {
        "padx": ui.THEME.layout.focus_letter_page_padding,
        "pady": ui.THEME.layout.focus_letter_page_vertical_padding,
    }
    assert app.body_surface.pack_propagate_value is False
    assert app.body_surface.pack_options[-1] == {"fill": "y", "expand": True}
    assert app.letter_mode_button.configure_options == {"text": "Largura ampla  ⌃⌘L"}

    ui.CadernoApp.toggle_letter_mode(app)

    assert not app.letter_mode
    assert app.body_frame.configure_options == {"bg": ui.THEME.panel}
    assert app.body_surface.pack_propagate_value is True
    assert app.body_surface.pack_options[-1] == {"fill": "both", "expand": True}
    assert app.body_content.configure_options == {"padx": 0, "pady": 0}
    assert app.letter_mode_button.configure_options == {"text": "Modo Carta  ⌃⌘L"}


def test_numeric_keypad_enter_inserts_newline_and_stops_default_binding():
    app = bare_app()
    app.body_editor = FakeTextField()

    result = ui.CadernoApp._insert_note_newline(app)

    assert app.body_editor.value == "\n"
    assert result == "break"


def test_locked_and_unlocked_views_choose_the_shared_button_variants():
    app = bare_app()
    app.status = Mock()
    app.status_detail = Mock()
    app.close_button = Mock()
    app.render_state = Mock()

    app.show_locked()
    locked_actions = app.render_state.call_args.args[2:]
    assert [action[2] for action in locked_actions] == ["primary", "primary"]
    assert app.render_state.call_args.kwargs["note"] == ui.BASE_FOLDER_NOTE
    app.new_entry_button.configure.assert_called_once_with(state="disabled", cursor="arrow", fg=ui.THEME.muted)
    app.collection_add_button.configure.assert_called_once_with(state="disabled", cursor="arrow", fg=ui.THEME.muted)

    app.render_state.reset_mock()
    session = Mock(path=Path("synthetic.cpv"), snapshot=Mock(document={"entries": [], "collections": []}))
    app.show_unlocked(session)
    app.render_state.assert_not_called()
    app.refresh_notes.assert_called_once_with()
    expected = {"state": "normal", "cursor": ui.CLICKABLE_CURSOR, "fg": ui.THEME.ink}
    assert app.new_entry_button.configure.call_args_list[-1].kwargs == expected
    assert app.collection_add_button.configure.call_args_list[-1].kwargs == expected


def test_sidebar_close_button_uses_the_same_secondary_variant(monkeypatch):
    class FakeWidget:
        def pack(self, **_kwargs):
            pass

    monkeypatch.setattr(ui.tk, "Frame", lambda *_args, **_kwargs: FakeWidget())
    monkeypatch.setattr(ui.tk, "Label", lambda *_args, **_kwargs: FakeWidget())
    make_button = Mock(return_value=FakeWidget())
    monkeypatch.setattr(ui, "make_button", make_button)
    app = Mock()

    ui.build_sidebar_status(None, app)

    assert make_button.call_args.args[1:3] == ("Fechar base", "secondary")
    assert make_button.call_args.kwargs["command"] == app.close_vault


def test_brand_uses_the_packaged_app_icon_and_keeps_photo_reference(monkeypatch):
    from PIL import Image, ImageTk

    with Image.open(ui.APP_ICON_PATH) as source:
        assert source.size == (1024, 1024)
        assert source.mode == "RGBA"
        alpha = source.getchannel("A")
        assert alpha.getextrema() == (0, 255)
        assert alpha.getpixel((0, 0)) == alpha.getpixel((1023, 1023)) == 0
    photo = Mock()
    photo_factory = Mock(return_value=photo)
    monkeypatch.setattr(ImageTk, "PhotoImage", photo_factory)
    monkeypatch.setattr(ui.tk, "Frame", FakeEditorWidget)
    labels = []

    def label(*args, **options):
        widget = FakeEditorWidget(*args, **options)
        labels.append(widget)
        return widget

    monkeypatch.setattr(ui.tk, "Label", label)
    ui.build_brand(None)

    assert labels[0].options["image"] is photo and labels[0].image is photo
    assert "text" not in labels[0].options
    assert photo_factory.call_args.args[0].size == (ui.THEME.layout.brand_icon_size,) * 2
    assert [widget.options["text"] for widget in labels[1:]] == ["Caderno", "de pensamentos"]


def test_sidebar_has_no_inactive_navigation_and_keeps_functional_controls(monkeypatch):
    sidebar = Mock()
    monkeypatch.setattr(ui.tk, "Frame", Mock(return_value=sidebar))
    label = Mock()
    monkeypatch.setattr(ui.tk, "Label", label)
    for name in ("build_brand", "build_collections", "build_sidebar_status", "make_button"):
        monkeypatch.setattr(ui, name, Mock())
    app = Mock()

    ui.build_sidebar(None, app)

    label.assert_not_called()
    ui.build_brand.assert_called_once_with(sidebar)
    ui.build_collections.assert_called_once_with(sidebar, app)
    ui.build_sidebar_status.assert_called_once_with(sidebar, app)
    assert ui.make_button.call_args.kwargs["command"] == app.new_entry


def test_make_button_uses_hand_cursor_only_while_enabled(monkeypatch):
    options_seen = []
    button = Mock()
    monkeypatch.setattr(
        ui.tk, "Button", lambda _parent, **options: options_seen.append(options) or button,
    )
    monkeypatch.setattr(ui, "_bind_button_hover", Mock())

    ui.make_button(None, "Abrir", "secondary", pady=4)
    ui.make_button(None, "Indisponível", "secondary", pady=4, state="disabled")

    assert options_seen[0]["cursor"] == ui.CLICKABLE_CURSOR
    assert options_seen[1]["cursor"] == "arrow"


def test_restore_missing_last_vault_warns_without_trying_to_unlock(tmp_path, monkeypatch):
    app = bare_app()
    missing_path = tmp_path / "missing.cpv"
    monkeypatch.setattr(ui, "load_last_vault", lambda: missing_path)
    app.unlock = Mock()
    showinfo = Mock()
    monkeypatch.setattr(ui, "show_alert", showinfo)

    app.restore_last_vault()

    app.unlock.assert_not_called()
    showinfo.assert_called_once()


def test_file_dialogs_start_in_isolated_profile_when_configured(tmp_path, monkeypatch):
    app = bare_app()
    monkeypatch.setenv("CADERNO_UI_TEST_PROFILE", str(tmp_path))
    path_dialog = Mock(side_effect=(None, None))
    monkeypatch.setattr(ui, "ask_path", path_dialog)

    app.create()
    app.choose()

    assert path_dialog.call_args_list[0].args[1:] == ("save", tmp_path, tmp_path)
    assert path_dialog.call_args_list[1].args[1:] == ("open", tmp_path, tmp_path)


def test_unlock_rejects_file_outside_isolated_test_profile(tmp_path, monkeypatch):
    app = bare_app()
    profile = tmp_path / "test-profile"
    profile.mkdir()
    monkeypatch.setenv("CADERNO_CONFIG_DIR", str(profile))
    monkeypatch.setenv("CADERNO_UI_TEST_PROFILE", str(profile))
    monkeypatch.setattr(ui, "open_vault", Mock())
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    app.unlock(tmp_path / "real-vault.cpv")

    ui.open_vault.assert_not_called()
    app._remember_path.assert_not_called()
    showerror.assert_called_once()
    assert "real-vault.cpv" not in showerror.call_args.args[2]


def test_create_rejects_destination_outside_isolated_test_profile(tmp_path, monkeypatch):
    app = bare_app()
    profile = tmp_path / "test-profile"
    profile.mkdir()
    monkeypatch.setenv("CADERNO_CONFIG_DIR", str(profile))
    monkeypatch.setenv("CADERNO_UI_TEST_PROFILE", str(profile))
    monkeypatch.setattr(ui, "ask_path", lambda *_args: tmp_path / "real-vault.cpv")
    password_prompt = Mock()
    monkeypatch.setattr(ui, "ask_password", password_prompt)
    create = Mock()
    monkeypatch.setattr(ui, "create_vault", create)
    showerror = Mock()
    monkeypatch.setattr(ui, "show_alert", showerror)

    app.create()

    password_prompt.assert_not_called()
    create.assert_not_called()
    app._remember_path.assert_not_called()
    showerror.assert_called_once()


def test_preferences_override_alone_does_not_restrict_vault_opening(tmp_path, monkeypatch):
    app = bare_app()
    monkeypatch.setenv("CADERNO_CONFIG_DIR", str(tmp_path / "preferences"))
    monkeypatch.delenv("CADERNO_UI_TEST_PROFILE", raising=False)
    session = object()
    monkeypatch.setattr(ui, "ask_password", lambda *_args: "passphrase")
    open_file = Mock(return_value=session)
    monkeypatch.setattr(ui, "open_vault", open_file)

    vault_path = tmp_path / "outside-profile.cpv"
    app.unlock(vault_path)

    open_file.assert_called_once_with(vault_path, "passphrase")
    app._activate.assert_called_once_with(session)


def test_letter_shortcut_expands_directly_and_then_toggles_only_the_page():
    app = bare_app()
    app.enter_note_focus = Mock(side_effect=lambda: setattr(app, "focus_mode", True))
    app._configure_focus_editor_layout = Mock()
    app.letter_mode_button = Mock()

    assert app._letter_mode_shortcut() == "break"
    app.enter_note_focus.assert_not_called()

    app.session = Mock()
    assert app._letter_mode_shortcut() == "break"
    assert app.focus_mode and app.letter_mode
    assert app._letter_mode_shortcut() == "break"
    assert app.focus_mode and not app.letter_mode
    app.enter_note_focus.assert_called_once_with()


def test_long_titles_are_shortened_with_ellipsis_only_when_needed():
    assert ui.ellipsize("Curto", 5, len) == "Curto"
    assert ui.ellipsize("Um título longo", 10, len) == "Um título…"
    assert ui.ellipsize("Um título longo", 4, len) == "Um…"


@pytest.mark.parametrize("fields, problem", [
    (("", "nova", "nova"), "atual"),
    (("atual", "", ""), "nova senha"),
    (("atual", "nova", "outra"), "confirmação"),
    (("sênha", "se\u0302nha", "se\u0302nha"), "diferente"),
    (("atual", "nova", "nova"), None),
])
def test_password_change_fields_are_checked_before_reaching_the_vault(fields, problem):
    message = ui.password_change_problem(*fields)
    assert message is None if problem is None else problem in message


@pytest.mark.parametrize("failure, expected, alerts", [
    (None, None, 0),
    (ui.AuthenticationError("x"), "incorreta", 0),
    (ui.DurabilityUncertainError("x"), None, 1),
    (ValueError("x"), "inválida", 0),
    (OSError("x"), "anterior continua valendo", 0),
])
def test_password_change_explains_each_outcome(monkeypatch, failure, expected, alerts):
    """Gravação incerta conta como troca feita: a senha nova já protege o arquivo visível."""
    app = bare_app()
    app.session = Mock()
    app.session.change_password.side_effect = failure
    alert = Mock()
    monkeypatch.setattr(ui, "show_alert", alert)
    message = app._try_password_change("atual", "nova")
    assert message is None if expected is None else expected in message
    assert alert.call_count == alerts


def test_password_change_respects_pending_draft_cancellation(monkeypatch):
    app = bare_app()
    app.session = Mock()
    app._confirm_pending_changes = Mock(return_value=False)
    ask = Mock()
    monkeypatch.setattr(ui, "ask_password_change", ask)
    assert app.change_password() is False
    ask.assert_not_called()
