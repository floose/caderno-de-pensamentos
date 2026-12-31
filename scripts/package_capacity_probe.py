"""Prova sintética de capacidade no runtime fonte ou PyInstaller, sem dados reais."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk

from caderno import ui
from caderno.vault import CapacityExceededError, create_vault, open_vault
from caderno.vault.api import _fingerprint
from caderno.vault.codec import MAX_CONTENT_BYTES, _content_size
from capacity_scenario import PASSWORD, image_snapshot, prepare_profile, text_snapshot


def _widgets(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _widgets(child)


def _exercise_ui(root, app, path, result):
    original = app.body_editor.get("1.0", "end-1c")
    before = _fingerprint(path)
    seen = []

    def inspect_alert(parent, title, message):
        dialog = ui.AlertDialog(parent, title, message)

        def inspect_and_close():
            try:
                assert title == "Limite do caderno excedido"
                assert "100 MB de textos e imagens" in message
                assert "100 000 044 bytes" in message
                assert dialog.window.winfo_viewable()
                assert dialog.dismiss_button.winfo_viewable()
                assert all(item.winfo_height() >= item.winfo_reqheight()
                           for item in _widgets(dialog.window) if isinstance(item, tk.Label))
                bottom = dialog.dismiss_button.winfo_rooty() + dialog.dismiss_button.winfo_height()
                assert bottom <= dialog.window.winfo_rooty() + dialog.window.winfo_height()
                seen.append({"height": dialog.window.winfo_height(), "button_visible": True})
            except Exception as error:
                result["error"] = repr(error)
            finally:
                dialog.dismiss()

        dialog.window.after(200, inspect_and_close)
        parent.wait_window(dialog.window)

    ui.show_alert = inspect_alert
    app.body_editor.insert("end-1c", "x" * 300)
    assert not app.save_entry()
    assert len(seen) == 1, result
    assert app.body_editor.get("1.0", "end-1c") == original + "x" * 300
    assert _fingerprint(path) == before
    app.body_editor.delete("1.0", "end")
    app.body_editor.insert("1.0", original + "x")
    assert app.save_entry()
    assert _fingerprint(path) != before
    reopened = open_vault(path, PASSWORD)
    entry = next(item for item in reopened.snapshot.document["entries"] if item["id"] == "capacity-active")
    assert entry["body_markdown"] == original + "x"
    reopened.close()
    result.update({"status": "PASS", "alert": seen[0], "draft_preserved": True, "retry_reopened": True})


def _ui_check():
    result = {}
    with TemporaryDirectory(prefix="caderno-capacity-ui-") as temporary:
        profile = Path(temporary).resolve()
        path = prepare_profile(profile)
        import os

        os.environ["CADERNO_UI_TEST_PROFILE"] = str(profile)
        root = tk.Tk()
        app = ui.CadernoApp(root)
        app.restore_last_vault = lambda: None
        app._activate(open_vault(path, PASSWORD))

        def complete():
            try:
                _exercise_ui(root, app, path, result)
            except Exception as error:
                result["error"] = repr(error)
            finally:
                root.quit()

        def timeout():
            result["error"] = "timeout"
            root.destroy()

        root.after(700, complete)
        root.after(90_000, timeout)
        try:
            root.mainloop()
        finally:
            if app.session is not None:
                app.session.close()
            try:
                root.destroy()
            except tk.TclError:
                pass
    assert result.get("status") == "PASS" and "error" not in result
    return result


def _benchmark(kind):
    """Mede operações reais; RSS inclui runtime, fixtures e verificações sintéticas."""
    import resource
    import sys
    from time import perf_counter

    result = {"kind": kind, "useful_bytes": MAX_CONTENT_BYTES}
    factory = text_snapshot if kind == "text" else image_snapshot
    started = perf_counter()
    snapshot = factory(MAX_CONTENT_BYTES)
    result["fixture_seconds"] = perf_counter() - started
    with TemporaryDirectory(prefix="caderno-capacity-probe-") as temporary:
        path = Path(temporary).resolve() / "synthetic.cpv"
        started = perf_counter()
        session = create_vault(path, PASSWORD, snapshot)
        result["create_seconds"] = perf_counter() - started
        result["file_bytes"] = path.stat().st_size
        try:
            started = perf_counter()
            session.save(snapshot)
            result["save_seconds"] = perf_counter() - started
            started = perf_counter()
            reopened = open_vault(path, PASSWORD)
            result["open_seconds"] = perf_counter() - started
            assert _content_size(reopened.snapshot.document, reopened.snapshot.attachments) == MAX_CONTENT_BYTES
            reopened.close()
            before = _fingerprint(path)
            document = snapshot.document
            document["entries"][-1]["body_markdown"] += "x"
            from caderno.vault import VaultSnapshot

            oversized = VaultSnapshot(document, snapshot.attachments)
            started = perf_counter()
            try:
                session.save(oversized)
            except CapacityExceededError as error:
                assert error.reason == "content" and error.actual_bytes == MAX_CONTENT_BYTES + 1
            else:
                raise AssertionError("Excesso foi aceito")
            result["reject_seconds"] = perf_counter() - started
            assert _fingerprint(path) == before
        finally:
            session.close()
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    result["status"] = "PASS"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", choices=("text", "images", "ui"), required=True)
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    result = _ui_check() if args.check == "ui" else _benchmark(args.check)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        args.result.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
