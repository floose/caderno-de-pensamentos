"""Testes dos controles da prova; a contenção real é validada pelo bundle assinado."""

import errno
from pathlib import Path
import plistlib
import sys

import pytest


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import sandbox_probe
    return sandbox_probe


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


def test_container_guard_rejects_regular_home(probe, tmp_path, monkeypatch):
    monkeypatch.setattr(probe.Path, "home", lambda: tmp_path)
    with pytest.raises(RuntimeError, match="fora do container"):
        probe.container_home()
