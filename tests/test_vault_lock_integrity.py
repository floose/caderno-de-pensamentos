"""Regressões dos achados da auditoria independente do CPV1."""

import errno
import fcntl
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from caderno.vault import api
from caderno.vault.model import ConcurrentModificationError


def test_concurrent_first_lock_open_uses_one_inode(tmp_path, monkeypatch):
    """Reproduz a corrida de criação APFS sem executar uma KDF por tentativa."""
    monkeypatch.setattr(api.tempfile, "tempdir", str(tmp_path))
    barrier = Barrier(2, timeout=10)

    def worker():
        identities = []
        try:
            for number in range(50):
                barrier.wait()
                fd = api._lock(tmp_path / f"synthetic-{number}.cpv")
                try:
                    identities.append(os.fstat(fd).st_ino)
                finally:
                    os.close(fd)
        except BaseException:
            barrier.abort()
            raise
        return identities

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = [pool.submit(worker) for _ in range(2)]
        assert first.result() == second.result()


def test_failed_flock_closes_descriptor(tmp_path, monkeypatch):
    descriptors = []

    def fail(descriptor, operation):
        descriptors.append(descriptor)
        raise OSError(errno.ENOTSUP, "falha sintética de lock")

    monkeypatch.setattr(api.fcntl, "flock", fail)
    with pytest.raises(OSError):
        api._lock(tmp_path / "synthetic.cpv")
    assert len(descriptors) == 1
    with pytest.raises(OSError) as error:
        os.fstat(descriptors[0])
    assert error.value.errno == errno.EBADF


def test_missing_parent_does_not_open_lock_directory(tmp_path, monkeypatch):
    opened = []
    original = api.os.open

    def observe(*args, **kwargs):
        opened.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(api.os, "open", observe)
    with pytest.raises(FileNotFoundError):
        api._lock(tmp_path / "missing" / "synthetic.cpv")
    assert not opened


@pytest.mark.parametrize("first,second", [
    ("CoFRE-é.cpv", "cofre-e\u0301.cpv"),
    ("\u03b1\u0345\u0301.cpv", "\u03b1\u0301\u0345.cpv"),
])
def test_case_and_unicode_aliases_share_lock(tmp_path, monkeypatch, first, second):
    original = fcntl.flock
    monkeypatch.setattr(api.fcntl, "flock", lambda fd, op: original(fd, op | fcntl.LOCK_NB))
    descriptor = api._lock(tmp_path / first)
    try:
        with pytest.raises(BlockingIOError):
            api._lock(tmp_path / second)
    finally:
        os.close(descriptor)


def test_copy_with_unexpected_digest_is_never_published(tmp_path):
    source = tmp_path / "source.cpv"
    destination = tmp_path / "backup.cpv"
    source.write_bytes(b"synthetic changed ciphertext")
    expected = hashlib.sha256(b"synthetic original ciphertext").digest()
    with pytest.raises(ConcurrentModificationError):
        api._copy_ciphertext_new(source, destination, expected)
    assert not destination.exists()
    assert not list(tmp_path.glob(".cpvault-*"))
