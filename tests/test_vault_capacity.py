"""Regressões de capacidade CPV1 com fixtures sintéticas e backend real."""

import io
import json
import random
import struct
from pathlib import Path

import pytest
from PIL import Image

from caderno.vault import api, codec
from caderno.vault.model import InvalidVaultError, VaultAttachment, VaultSnapshot

FIXTURES = Path(__file__).parent / "fixtures"
PASSWORD = "senha sintética de capacidade"
MIB = 1024 * 1024


def capacity_snapshot(body="", data=None, identifier="fixture-image-1"):
    """Monta uma nota com anexo sintético, permitindo testar bytes e escapes."""
    document = json.loads((FIXTURES / "cofre_exemplo.json").read_text(encoding="utf-8"))
    document["entries"] = document["entries"][:1]
    document["entries"][0]["body_markdown"] = body
    document["entries"][0]["attachments"] = [identifier]
    document["attachments"][0]["id"] = identifier
    if data is None:
        data = (FIXTURES / "pixel.png").read_bytes()
    attachment = VaultAttachment(identifier, "pixel.png", "image/png", data)
    return VaultSnapshot(document, [attachment])


def raw_records(snapshot, *, indent=None):
    """Serializa registros independentemente do escritor para medir o contrato."""
    descriptors = [
        {"id": a.id, "name": a.name, "media_type": a.media_type, "size": len(a.data)}
        for a in snapshot.attachments
    ]
    manifest = json.dumps(
        {"document": snapshot.document, "attachments": descriptors},
        ensure_ascii=False, separators=(",", ":"), indent=indent,
    ).encode("utf-8")
    records = [b"\x01" + struct.pack(">I", len(manifest)) + manifest]
    for attachment in snapshot.attachments:
        identifier = attachment.id.encode("utf-8")
        records.append(b"\x02" + struct.pack(">H", len(identifier)) + identifier
                       + struct.pack(">Q", len(attachment.data)) + attachment.data)
    return b"".join(records)


def encrypted_size(plaintext_size):
    """Conta frames cheios/parcial e TAG_FINAL vazio, sem executar a cifra."""
    frames = (plaintext_size + codec.CHUNK - 1) // codec.CHUNK + 1
    return codec.HEADER.size + plaintext_size + frames * (4 + codec.STREAM_ABYTES)


def snapshot_at_plaintext_size(size):
    """Combina texto e binário para atingir o tamanho exato, sem ultrapassar manifesto."""
    body = "a" * (6 * MIB)
    data_size = size - len(raw_records(capacity_snapshot(body, b"")))
    for _ in range(3):
        snapshot = capacity_snapshot(body, b"x" * data_size)
        data_size += size - len(raw_records(snapshot))
    assert len(raw_records(snapshot)) == size
    return snapshot


def assert_snapshot_equal(actual, expected):
    assert actual.document == expected.document
    assert actual.attachments == expected.attachments


def capacity_limits(snapshot):
    raw = raw_records(snapshot)
    return {
        "MAX_PLAINTEXT": len(raw),
        "MAX_MANIFEST": struct.unpack_from(">I", raw, 1)[0],
        "MAX_FILE": encrypted_size(len(raw)),
        "MAX_ATTACHMENT": len(snapshot.attachments[0].data),
    }


def test_real_save_rejects_audit_text_and_png_before_publication(tmp_path, monkeypatch):
    """A reprodução original deve recusar o excesso e conservar a revisão anterior."""
    original = capacity_snapshot("revisão anterior")
    target = tmp_path / "audit.cpv"
    session = api.create_vault(target, PASSWORD, original)
    before, fingerprint = target.read_bytes(), session._fingerprint
    output = io.BytesIO()
    image = Image.frombytes("RGB", (1400, 1400), random.Random(0).randbytes(1400 * 1400 * 3))
    image.save(output, format="PNG")
    oversized = capacity_snapshot("a" * (6 * MIB), output.getvalue())
    assert len(raw_records(oversized)) > 10 * MIB
    published = []
    real_replace = api.os.replace

    def observe_replace(*args, **kwargs):
        published.append(True)
        return real_replace(*args, **kwargs)

    monkeypatch.setattr(api.os, "replace", observe_replace)
    try:
        with pytest.raises(ValueError):
            session.save(oversized)
        assert published == []
        assert target.read_bytes() == before
        assert session._fingerprint == fingerprint
        assert_snapshot_equal(session.snapshot, original)
        assert list(tmp_path.glob(".cpvault-*")) == []
        reopened = api.open_vault(target, PASSWORD)
        assert_snapshot_equal(reopened.snapshot, original)
        reopened.close()
    finally:
        session.close()


@pytest.mark.parametrize("limit", ["MAX_PLAINTEXT", "MAX_MANIFEST", "MAX_FILE", "MAX_ATTACHMENT"])
def test_rejected_save_preserves_state_and_session_can_retry(tmp_path, monkeypatch, limit):
    original = capacity_snapshot("revisão anterior")
    updated = capacity_snapshot('nova revisão 😀 "\\\n' * 20, b"x" * 128)
    target = tmp_path / "retry.cpv"
    session = api.create_vault(target, PASSWORD, original)
    before = target.read_bytes()
    state = (session._fingerprint, session._salt, session._key)

    def forbidden_replace(*_args, **_kwargs):
        pytest.fail("excesso chegou à publicação")

    try:
        with monkeypatch.context() as limited:
            limited.setattr(codec, limit, capacity_limits(original)[limit])
            limited.setattr(api.os, "replace", forbidden_replace)
            with pytest.raises(ValueError):
                session.save(updated)
            assert target.read_bytes() == before
            assert (session._fingerprint, session._salt, session._key) == state
            assert_snapshot_equal(session.snapshot, original)
            assert list(tmp_path.glob(".cpvault-*")) == []
            reopened = api.open_vault(target, PASSWORD)
            assert_snapshot_equal(reopened.snapshot, original)
            reopened.close()
        session.save(updated)
        assert_snapshot_equal(session.snapshot, updated)
        reopened = api.open_vault(target, PASSWORD)
        assert_snapshot_equal(reopened.snapshot, updated)
        reopened.close()
    finally:
        session.close()


def test_rejected_password_change_keeps_bytes_and_previous_password(tmp_path, monkeypatch):
    original = capacity_snapshot("revisão anterior")
    target = tmp_path / "password.cpv"
    session = api.create_vault(target, PASSWORD, original)
    before = target.read_bytes()
    state = (session._fingerprint, session._salt, session._key)
    try:
        with monkeypatch.context() as limited:
            limited.setattr(codec, "MAX_PLAINTEXT", len(raw_records(original)) - 1)
            with pytest.raises(ValueError):
                session.change_password("nova senha sintética")
        assert target.read_bytes() == before
        assert (session._fingerprint, session._salt, session._key) == state
        assert list(tmp_path.glob(".cpvault-*")) == []
        reopened = api.open_vault(target, PASSWORD)
        assert_snapshot_equal(reopened.snapshot, original)
        reopened.close()
        from caderno.vault.model import AuthenticationError

        with pytest.raises(AuthenticationError):
            api.open_vault(target, "nova senha sintética")
    finally:
        session.close()


@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("limit", ["MAX_PLAINTEXT", "MAX_MANIFEST", "MAX_FILE"])
def test_writer_boundaries_include_utf8_json_and_record_overhead(tmp_path, monkeypatch, limit, offset):
    """Só aceita bytes dentro do teto; recusa antes de carregar cifra ou escrever."""
    snapshot = capacity_snapshot('ação 😀 "\\\n\x00' * 5, identifier="imagem-á😀")
    raw = raw_records(snapshot)
    manifest_size = struct.unpack_from(">I", raw, 1)[0]
    size = {"MAX_PLAINTEXT": len(raw), "MAX_MANIFEST": manifest_size,
            "MAX_FILE": encrypted_size(len(raw))}[limit]
    monkeypatch.setattr(codec, limit, size + offset)
    if offset < 0:
        monkeypatch.setattr(codec, "_bindings", lambda: pytest.fail("cifra carregada para excesso"))
        with (tmp_path / "rejected.bin").open("wb") as output:
            with pytest.raises(ValueError) as error:
                codec.encrypt_file(output, snapshot, b"s" * 16, b"k" * 32)
            assert error.value.reason == {
                "MAX_PLAINTEXT": "plaintext", "MAX_MANIFEST": "manifest", "MAX_FILE": "file",
            }[limit]
            assert output.tell() == 0
        return
    with (tmp_path / "accepted.cpv").open("wb") as output:
        codec.encrypt_file(output, snapshot, b"s" * 16, b"k" * 32)
    monkeypatch.setattr(codec, "_derive", lambda _password, _salt: b"k" * 32)
    restored, _, _ = codec.decrypt_file(str(tmp_path / "accepted.cpv"), PASSWORD)
    assert_snapshot_equal(restored, snapshot)


@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("limit", ["MAX_ATTACHMENT", "MAX_AGGREGATE", "MAX_ATTACHMENTS"])
def test_attachment_boundaries(monkeypatch, limit, offset):
    snapshot = capacity_snapshot()
    size = len(snapshot.attachments) if limit == "MAX_ATTACHMENTS" else len(snapshot.attachments[0].data)
    monkeypatch.setattr(codec, limit, size + offset)
    if offset < 0:
        with pytest.raises(ValueError) as error:
            list(codec._records(snapshot))
        assert error.value.reason == "attachment"
    else:
        assert b"".join(codec._records(snapshot)) == raw_records(snapshot)


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_aggregate_boundary_sums_multiple_attachments(monkeypatch, offset):
    original = capacity_snapshot()
    document = original.document
    document["entries"][0]["attachments"].append("second-image")
    document["attachments"].append({
        "id": "second-image", "entry_id": "fixture-entry-1",
        "filename": "second.png", "media_type": "image/png",
    })
    second = VaultAttachment("second-image", "second.png", "image/png", b"x" * 128)
    snapshot = VaultSnapshot(document, (*original.attachments, second))
    size = sum(len(item.data) for item in snapshot.attachments)
    monkeypatch.setattr(codec, "MAX_AGGREGATE", size + offset)
    if offset < 0:
        with pytest.raises(ValueError) as error:
            list(codec._records(snapshot))
        assert error.value.reason == "attachment"
    else:
        assert b"".join(codec._records(snapshot)) == raw_records(snapshot)


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_real_total_plaintext_boundary(tmp_path, offset):
    """Teste no teto documentado real, sem diminuir limites nem substituir backend/KDF."""
    snapshot = snapshot_at_plaintext_size(10 * MIB + offset)
    target = tmp_path / "boundary.cpv"
    if offset > 0:
        with pytest.raises(ValueError):
            api.create_vault(target, PASSWORD, snapshot)
        assert not target.exists()
        assert list(tmp_path.glob(".cpvault-*")) == []
        return
    session = api.create_vault(target, PASSWORD, snapshot)
    assert target.stat().st_size == encrypted_size(10 * MIB + offset)
    session.close()
    reopened = api.open_vault(target, PASSWORD)
    assert_snapshot_equal(reopened.snapshot, snapshot)
    reopened.close()


def test_parser_counts_original_json_whitespace_without_reserializing(monkeypatch):
    snapshot = capacity_snapshot("conteúdo sintético")
    compact, padded = raw_records(snapshot), raw_records(snapshot, indent=2)
    assert len(padded) > len(compact)
    monkeypatch.setattr(codec, "MAX_PLAINTEXT", len(padded) - 1)
    with pytest.raises(InvalidVaultError):
        codec._parse_plaintext(padded)
    monkeypatch.setattr(codec, "MAX_PLAINTEXT", len(padded))
    assert_snapshot_equal(codec._parse_plaintext(padded), snapshot)


@pytest.mark.parametrize("size", [codec.CHUNK - 1, codec.CHUNK, codec.CHUNK + 1])
def test_file_budget_accounts_for_partial_frames_and_empty_final(tmp_path, monkeypatch, size):
    snapshot = capacity_snapshot(data=b"x" * size)
    raw = raw_records(snapshot)
    monkeypatch.setattr(codec, "CHUNK", len(raw) + codec.CHUNK - size)
    expected_size = encrypted_size(len(raw))
    with (tmp_path / "framed.cpv").open("wb") as output:
        codec.encrypt_file(output, snapshot, b"s" * 16, b"k" * 32)
    assert (tmp_path / "framed.cpv").stat().st_size == expected_size
    monkeypatch.setattr(codec, "MAX_FILE", expected_size - 1)
    output = io.BytesIO()
    with pytest.raises(ValueError):
        codec.encrypt_file(output, snapshot, b"s" * 16, b"k" * 32)
    assert output.getvalue() == b""


def test_real_capacity_boundary_save_password_backup_and_restore(tmp_path):
    """No teto real, salvar/trocar senha/reabrir e restaurar backup conservam o conteúdo."""
    original = capacity_snapshot("revisão inicial")
    boundary = snapshot_at_plaintext_size(10 * MIB)
    target, backup, restored = (tmp_path / name for name in ("source.cpv", "backup.cpv", "restored.cpv"))
    session = api.create_vault(target, PASSWORD, original)
    try:
        session.save(boundary)
        session.export_backup(backup)
        assert backup.read_bytes() == target.read_bytes()
        session.change_password("nova senha sintética")
    finally:
        session.close()
    reopened = api.open_vault(target, "nova senha sintética")
    assert_snapshot_equal(reopened.snapshot, boundary)
    reopened.close()
    copy = api.restore_backup(backup, restored, PASSWORD)
    assert_snapshot_equal(copy.snapshot, boundary)
    assert restored.read_bytes() == backup.read_bytes()
    copy.close()
    reopened = api.open_vault(restored, PASSWORD)
    assert_snapshot_equal(reopened.snapshot, boundary)
    reopened.close()


def test_restore_oversized_authenticated_backup_does_not_publish(tmp_path, monkeypatch):
    """Backup cifrado/autêntico fora do teto não publica destino nem altera a origem."""
    oversized = snapshot_at_plaintext_size(10 * MIB + 1)
    backup, target = tmp_path / "oversized.cpv", tmp_path / "restored.cpv"
    with monkeypatch.context() as permissive:
        permissive.setattr(codec, "MAX_PLAINTEXT", 11 * MIB)
        session = api.create_vault(backup, PASSWORD, oversized)
        session.close()
        verified = api.open_vault(backup, PASSWORD)
        assert_snapshot_equal(verified.snapshot, oversized)
        verified.close()
    before = backup.read_bytes()
    with pytest.raises(InvalidVaultError):
        api.restore_backup(backup, target, PASSWORD)
    assert not target.exists()
    assert backup.read_bytes() == before
    assert list(tmp_path.glob(".cpvault-*")) == []
