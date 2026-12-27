"""Testes dos controles da prova; a contenção real é validada pelo bundle assinado."""

import errno
import json
import os
from pathlib import Path
import plistlib
import sys
from types import SimpleNamespace

import pytest


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import sandbox_probe
    return sandbox_probe


@pytest.fixture
def diagnostic_runner(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import run_sandbox_probe
    return run_sandbox_probe


def test_entitlements_minimal():
    path = Path(__file__).resolve().parents[1] / "scripts/sandbox.entitlements"
    assert plistlib.loads(path.read_bytes()) == {"com.apple.security.app-sandbox": True}


def test_mvp_entitlements_only_sandbox_and_user_selected_files():
    path = Path(__file__).resolve().parents[1] / "scripts/sandbox_app.entitlements"
    assert plistlib.loads(path.read_bytes()) == {
        "com.apple.security.app-sandbox": True,
        "com.apple.security.files.user-selected.read-write": True,
    }


def test_write_probe_rejects_unrestricted_access(probe, tmp_path):
    target = tmp_path / "synthetic.txt"
    target.write_bytes(b"synthetic")
    with pytest.raises(AssertionError, match="permitida"):
        probe.verify_write_denied(target)
    assert target.read_bytes() == b"synthetic"


@pytest.mark.parametrize("code", [errno.EPERM, errno.EACCES])
def test_write_probe_accepts_permission_denial(probe, monkeypatch, code):
    def deny(*args):
        raise OSError(code, "negado")

    monkeypatch.setattr(probe.os, "open", deny)
    probe.verify_write_denied("synthetic.txt")


def test_write_probe_does_not_accept_missing_target(probe, tmp_path):
    with pytest.raises(FileNotFoundError):
        probe.verify_write_denied(tmp_path / "absent.txt")


def test_latest_progress_reads_newest_synthetic_checkpoint(
        diagnostic_runner, tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostic_runner.Path, "home", lambda: tmp_path)
    container = tmp_path / "Library/Containers/org.caderno.sandbox-probe/Data"
    old = container / "caderno-probe-old/result-progress.txt"
    latest = container / "caderno-probe-latest/result-progress.txt"
    old.parent.mkdir(parents=True)
    latest.parent.mkdir(parents=True)
    old.write_text("janela criada\n", encoding="utf-8")
    latest.write_text("salvamento iniciado\n", encoding="utf-8")
    os.utime(old, (10, 10))
    os.utime(latest, (20, 20))

    assert diagnostic_runner.latest_progress(15) == "salvamento iniciado\n"


def test_crash_summary_shows_only_exception_and_frames(
        diagnostic_runner, tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostic_runner.Path, "home", lambda: tmp_path)
    reports = tmp_path / "Library/Logs/DiagnosticReports"
    reports.mkdir(parents=True)
    report = reports / "CadernoSandboxProbe-test.ips"
    report.write_text(json.dumps({
        "exception": {"type": "EXC_CRASH", "signal": "SIGABRT"},
        "termination": {"reason": "synthetic failure"},
        "faultingThread": 0,
        "threads": [{"frames": [{"imageName": "Tk", "symbol": "Tcl_Panic"}]}],
    }), encoding="utf-8")

    summary = diagnostic_runner.crash_summary(0)

    assert "SIGABRT" in summary
    assert "Tk!Tcl_Panic" in summary
    assert str(tmp_path) not in summary


def test_packaged_ui_probe_expects_original_and_pasted_image(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from ui_event_checks import _assert_packaged_attachment_names

    attachments = [
        SimpleNamespace(name="synthetic-image.png"),
        SimpleNamespace(name="imagem-colada.png"),
    ]
    _assert_packaged_attachment_names(attachments)


def test_container_guard_rejects_regular_home(probe, tmp_path, monkeypatch):
    monkeypatch.setattr(probe.Path, "home", lambda: tmp_path)
    with pytest.raises(RuntimeError, match="fora do container"):
        probe.container_home()
