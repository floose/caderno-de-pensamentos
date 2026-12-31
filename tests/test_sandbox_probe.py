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
    header = json.dumps({"app_name": "CadernoSandboxProbe"})
    body = json.dumps({
        "exception": {"type": "EXC_CRASH", "signal": "SIGABRT"},
        "termination": {"reason": "synthetic failure"},
        "faultingThread": 0,
        "threads": [{"frames": [{"imageIndex": 1, "symbol": "Tcl_Panic"}]}],
        "usedImages": [{"name": "dyld"}, {"name": "Tk", "path": str(tmp_path)}],
    }, indent=2)
    report.write_text(f"{header}\n{body}", encoding="utf-8")

    summary = diagnostic_runner.crash_summary(0)

    assert "SIGABRT" in summary
    assert "Tk!Tcl_Panic" in summary
    assert str(tmp_path) not in summary


def test_crash_summary_waits_for_late_report(diagnostic_runner, monkeypatch):
    calls = []
    monkeypatch.setattr(diagnostic_runner, "_recent_crash_reports",
                        lambda _started_at: calls.append(1) or [])
    monkeypatch.setattr(diagnostic_runner.time, "monotonic", lambda: len(calls))
    monkeypatch.setattr(diagnostic_runner.time, "sleep", lambda _seconds: None)

    assert "nenhum relatório" in diagnostic_runner.crash_summary(0, wait_seconds=3)
    assert len(calls) == 3


def test_runner_stops_before_launch_inside_another_sandbox(
        diagnostic_runner, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["run_sandbox_probe.py", "--mvp"])
    monkeypatch.setattr(diagnostic_runner, "running_in_sandbox", lambda: True)

    def unexpected(*_args, **_kwargs):
        pytest.fail("O probe não deveria ser verificado nem lançado")

    monkeypatch.setattr(diagnostic_runner.subprocess, "run", unexpected)
    with pytest.raises(SystemExit) as stopped:
        diagnostic_runner.main()

    assert stopped.value.code == diagnostic_runner.NOT_RUN_EXIT_CODE
    assert "NÃO EXECUTADO" in capsys.readouterr().err


def test_sandbox_detection_tolerates_missing_private_api(
        diagnostic_runner, monkeypatch):
    monkeypatch.setattr(diagnostic_runner.ctypes, "CDLL", lambda _name: object())
    assert diagnostic_runner.running_in_sandbox() is False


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
