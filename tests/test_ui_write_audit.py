"""Verifica que o ensaio acusa plaintext temporário e gravações fora do perfil."""

import importlib.util
from pathlib import Path


def audit_class():
    return audit_module().SyntheticWriteAudit


def audit_module():
    path = Path(__file__).resolve().parents[1] / "scripts/ui_write_audit.py"
    spec = importlib.util.spec_from_file_location("ui_write_audit", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_write_audit_detects_marker_split_across_chunks_before_tempfile_removal(tmp_path):
    audit = audit_class()(tmp_path)
    path = tmp_path / "temporary"
    try:
        path.write_bytes(b"x" * 65530 + b"synthetic-close-draft")
        path.unlink()
    finally:
        result = audit.finish()

    assert result["status"] == "FAIL"
    assert result["plaintext_marker_files"] == ["temporary"]


def test_write_audit_ignores_reads_and_reports_but_rejects_external_writes(tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    report = tmp_path / "result.json"
    outside = tmp_path / "outside"
    outside.write_bytes(b"synthetic-close-draft")
    audit = audit_class()(profile, (report,))
    try:
        outside.read_bytes()
        report.write_text("synthetic report")
        outside.write_bytes(b"synthetic data")
    finally:
        result = audit.finish()

    assert result["status"] == "FAIL"
    assert result["outside_profile_write_count"] == 1
    assert result["plaintext_marker_files"] == []


def test_write_audit_accepts_private_profile_with_ciphertext_like_bytes(tmp_path):
    audit = audit_class()(tmp_path)
    try:
        (tmp_path / "synthetic.cpv").write_bytes(b"synthetic ciphertext")
    finally:
        result = audit.finish()

    assert result["status"] == "PASS"
    assert result["written_files"] == ["synthetic.cpv"]


def test_isolated_write_profile_covers_real_lock_files_and_restores_process(tmp_path):
    import os
    import tempfile
    from caderno.vault import api

    module = audit_module()
    previous_directory, previous_tempdir = Path.cwd(), tempfile.tempdir
    with module.isolated_write_profile(tmp_path, ()) as audit:
        descriptor = api._lock(tmp_path / "synthetic.cpv")
        os.close(descriptor)
        (tmp_path / "safe.cpv").write_bytes(b"synthetic ciphertext")
        result = audit.finish()

    assert Path.cwd() == previous_directory and tempfile.tempdir == previous_tempdir
    assert result["status"] == "PASS"
    assert len(result["relative_open_names"]) == 1
    assert len(list(tmp_path.glob("caderno-vault-locks-*/*"))) == 1


def test_write_audit_rejects_relative_path_escaping_profile(tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    module = audit_module()
    with module.isolated_write_profile(profile, ()) as audit:
        Path("../outside").write_bytes(b"synthetic data")
        result = audit.finish()

    assert result["status"] == "FAIL"
    assert result["outside_profile_write_count"] == 1
