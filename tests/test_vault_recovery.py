"""Falhas de I/O e interrupção de processos com backend CPV1 real."""

import errno
import importlib.util
import multiprocessing
from pathlib import Path

import pytest

from caderno.vault import api, codec
from caderno.vault.model import ConcurrentModificationError, DurabilityUncertainError
from test_vault import fixture_snapshot


@pytest.mark.parametrize("stage", ["frame", "file-fsync", "replace", "directory-fsync"])
def test_real_io_failure_preserves_an_authenticated_revision(tmp_path, monkeypatch, stage):
    path = tmp_path / "synthetic.cpv"
    original = fixture_snapshot()
    session = api.create_vault(path, "synthetic-password", original)
    previous = path.read_bytes()
    document = original.document
    document["entries"][0]["body_markdown"] += " synthetic-pending-revision"
    changed = codec.VaultSnapshot(document, original.attachments)

    def fail(*_args, **_kwargs):
        raise OSError(errno.ENOSPC, "synthetic I/O failure")

    with monkeypatch.context() as injection:
        if stage == "frame":
            injection.setattr(codec, "_write_frame", fail)
        elif stage == "file-fsync":
            injection.setattr(codec.os, "fsync", fail)
        elif stage == "replace":
            injection.setattr(api.os, "replace", fail)
        else:
            injection.setattr(api, "_sync_parent", lambda _path: (_ for _ in ()).throw(
                DurabilityUncertainError("synthetic directory failure")))
        error = DurabilityUncertainError if stage == "directory-fsync" else OSError
        with pytest.raises(error):
            session.save(changed)
    expected = changed if stage == "directory-fsync" else original
    assert session.snapshot == expected
    reopened = api.open_vault(path, "synthetic-password")
    try:
        assert reopened.snapshot == expected
        assert not list(tmp_path.glob(".cpvault-*"))
        if expected is original:
            assert path.read_bytes() == previous
    finally:
        reopened.close()
        session.close()


def test_sigkill_checkpoints_leave_reopenable_vaults_and_private_ciphertext():
    path = Path(__file__).resolve().parents[1] / "scripts/recovery_probe.py"
    spec = importlib.util.spec_from_file_location("recovery_probe", path)
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)

    result = probe.run_probe()

    assert result["status"] == "PASS"
    assert len(result["cases"]) == 6
    assert all(case["status"] == "PASS" for case in result["cases"])


def _concurrent_writer(path, revision, barrier, result):
    """Abre uma revisão comum e disputa o salvamento em outro processo real."""
    session = api.open_vault(path, "synthetic-password")
    try:
        original = session.snapshot
        document = original.document
        document["entries"][0]["body_markdown"] = revision
        changed = codec.VaultSnapshot(document, original.attachments)
        barrier.wait()
        try:
            session.save(changed)
        except ConcurrentModificationError:
            assert session.snapshot == original
            result.send(("stale", revision))
        else:
            assert session.snapshot == changed
            result.send(("saved", revision))
    finally:
        session.close()
        result.close()


def test_concurrent_processes_preserve_one_authenticated_revision(tmp_path):
    """Dois escritores cooperantes partem do mesmo snapshot; só um pode publicar."""
    path = tmp_path / "concurrent.cpv"
    original = fixture_snapshot()
    api.create_vault(path, "synthetic-password", original).close()
    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(2, timeout=30)
    processes = []
    receivers = []
    try:
        for revision in ("synthetic-revision-a", "synthetic-revision-b"):
            receiver, sender = context.Pipe(duplex=False)
            process = context.Process(target=_concurrent_writer, args=(path, revision, barrier, sender))
            receivers.append(receiver)
            processes.append(process)
            try:
                process.start()
            finally:
                sender.close()
        for process in processes:
            process.join(timeout=60)
            assert process.exitcode == 0
        results = [receiver.recv() for receiver in receivers]
    finally:
        for process in processes:
            if process.pid is not None and process.is_alive():
                process.terminate()
                process.join(timeout=5)
                if process.is_alive():
                    process.kill()
                    process.join()
        for receiver in receivers:
            receiver.close()
    assert sorted(status for status, _ in results) == ["saved", "stale"]
    winner = next(revision for status, revision in results if status == "saved")
    expected = original.document
    expected["entries"][0]["body_markdown"] = winner
    reopened = api.open_vault(path, "synthetic-password")
    try:
        assert reopened.snapshot == codec.VaultSnapshot(expected, original.attachments)
    finally:
        reopened.close()
    assert not list(tmp_path.glob(".cpvault-*"))
