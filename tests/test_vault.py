import json
import io
import copy
import random
import stat
import struct
from pathlib import Path

import pytest

from caderno.vault.codec import (
    HEADER, _is_final_frame, _manifest, _parse_plaintext, _read_cipher_frame,
    _read_header, _records, _require_eof,
)
from caderno.vault.model import (
    AuthenticationError, CapacityExceededError, InvalidVaultError, VaultAttachment, VaultSnapshot,
)

ROOT = Path(__file__).parent


def fixture_snapshot():
    """Monta as duas notas curtas e a imagem PNG sintética usadas nos testes básicos."""
    document = json.loads((ROOT / "fixtures/cofre_exemplo.json").read_text())
    image = (ROOT / "fixtures/pixel.png").read_bytes()
    attachment = VaultAttachment("fixture-image-1", "pixel.png", "image/png", image)
    return VaultSnapshot(document, [attachment])


def volume_snapshot():
    """Carrega cinco notas longas e associa apenas a imagem PNG sintética versionada."""
    document = json.loads((ROOT / "fixtures/cofre_volume.json").read_text())
    attachment_id = "volume-image-synthetic"
    entry = document["entries"][0]
    entry["attachments"].append(attachment_id)
    document["attachments"].append({
        "id": attachment_id,
        "entry_id": entry["id"],
        "filename": "volume-pixel.png",
        "media_type": "image/png",
    })
    image = (ROOT / "fixtures/pixel.png").read_bytes()
    attachment = VaultAttachment(attachment_id, "volume-pixel.png", "image/png", image)
    return VaultSnapshot(document, [attachment])


def million_word_snapshot():
    """Gera 200 notas sintéticas de 5.000 palavras e associa uma imagem sintética."""
    source = json.loads((ROOT / "fixtures/cofre_volume.json").read_text(encoding="utf-8"))
    vocabulary = [word.strip(".,") for entry in source["entries"] for word in entry["body_markdown"].split()]
    rng = random.Random(20261024)
    entries = []
    for index in range(200):
        body = " ".join(rng.choice(vocabulary) for _ in range(5000))
        entries.append({
            "id": f"million-entry-{index:03}",
            "title": f"Nota sintética {index + 1}",
            "body_markdown": body,
            "collection_id": "million-collection",
            "tags": ["teste-volume"],
            "created_at": "2026-10-24T09:00:00Z",
            "updated_at": "2026-10-24T09:00:00Z",
            "published_at": "2026-10-24T09:00:00Z",
            "favorite": False,
            "attachments": [],
        })
    document = {
        "schema_version": 1,
        "collections": [{"id": "million-collection", "name": "Coleção sintética"}],
        "attachments": [],
        "entries": entries,
    }
    attachments = volume_snapshot().attachments
    for index, attachment in enumerate(attachments):
        entry = entries[index % len(entries)]
        entry["attachments"].append(attachment.id)
        document["attachments"].append({
            "id": attachment.id,
            "entry_id": entry["id"],
            "filename": attachment.name,
            "media_type": attachment.media_type,
        })
    return VaultSnapshot(document, attachments)


def plaintext(snapshot):
    """Monta os registros internos sem cifrar, para testar o parser isoladamente."""
    return b"".join(_records(snapshot))


def test_snapshot_is_immutable_from_callers():
    """Confirma que alterações no JSON de entrada ou na cópia lida não mudam o snapshot."""
    document = {"items": [{"text": "original"}]}
    snapshot = VaultSnapshot(document)
    document["items"][0]["text"] = "changed"
    returned = snapshot.document
    returned["items"].clear()
    assert snapshot.document == {"items": [{"text": "original"}]}


@pytest.mark.parametrize("value", [float("nan"), float("inf"), b"bytes", {1: "chave"}, {"conjunto"}])
def test_snapshot_rejects_values_outside_json(value):
    """Recusa ao criar o snapshot o que o arquivo não conseguiria representar."""
    with pytest.raises((TypeError, ValueError)):
        VaultSnapshot({"items": [value]})


@pytest.mark.parametrize(
    "attachment",
    [
        VaultAttachment(7, "image.png", "image/png", b"x"),
        VaultAttachment("id", None, "image/png", b"x"),
        VaultAttachment("id", "image.png", 7, b"x"),
        VaultAttachment("id", "image.png", "image/png", [120]),
    ],
)
def test_snapshot_rejects_coerced_or_non_bytes_attachment_fields(attachment):
    """Não converte tipos inválidos de metadados ou dados de anexo silenciosamente."""
    with pytest.raises(TypeError):
        VaultSnapshot({}, [attachment])


def test_snapshot_copies_mutable_bytes_like_data():
    source = bytearray(b"image")
    snapshot = VaultSnapshot({}, [VaultAttachment("id", "image.png", "image/png", source)])
    source[0] = ord("X")
    assert snapshot.attachments[0].data == b"image"


def test_schema_complexity_rejects_wide_list_before_queue_expansion():
    from caderno.vault.schema import _check_complexity

    with pytest.raises(CapacityExceededError) as error:
        _check_complexity({"wide": [None] * 100_001})
    assert error.value.reason == "items"


def test_fixture_roundtrips_manifest_and_binary_attachment():
    """Testa serialização e leitura de texto/anexo, sem executar a cifra."""
    original = fixture_snapshot()
    restored = _parse_plaintext(plaintext(original))
    assert restored.document == original.document
    assert restored.attachments == original.attachments
    assert restored.attachments[0].data.startswith(b"\x89PNG\r\n\x1a\n")


def test_schema_v1_accepts_both_synthetic_fixtures():
    """Confirma compatibilidade do contrato v1 com fixtures curta e de volume."""
    assert _manifest(fixture_snapshot())
    assert _manifest(volume_snapshot())


@pytest.mark.parametrize(
    "mutate",
    [
        lambda doc: doc["entries"][0].pop("title"),
        lambda doc: doc["entries"][0].__setitem__("favorite", "false"),
        lambda doc: doc["entries"][0].__setitem__("collection_id", "missing-collection"),
        lambda doc: doc["entries"][0].__setitem__("created_at", "2026-10-24T09:00:00"),
        lambda doc: doc["entries"][0].__setitem__("id", doc["collections"][0]["id"]),
        lambda doc: doc["attachments"][0].__setitem__("media_type", "text/plain"),
        lambda doc: doc["attachments"][0].__setitem__("filename", "../pixel.png"),
        lambda doc: doc["attachments"][0].__setitem__("filename", "."),
        lambda doc: doc["attachments"][0].__setitem__("filename", ".."),
        lambda doc: doc["entries"][0]["attachments"].append("missing-attachment"),
        lambda doc: doc.__setitem__("schema_version", 2),
    ],
)
def test_schema_v1_rejects_invalid_fields_types_ids_and_references(mutate):
    """Rejeita campos ausentes, tipos errados, IDs repetidos e referências quebradas."""
    snapshot = fixture_snapshot()
    document = copy.deepcopy(snapshot.document)
    mutate(document)
    with pytest.raises(InvalidVaultError):
        _manifest(VaultSnapshot(document, snapshot.attachments))


def test_schema_v1_allows_unpublished_entry_and_rejects_metadata_mismatch():
    """Aceita rascunho sem publicação e exige metadados binários idênticos."""
    snapshot = fixture_snapshot()
    draft = copy.deepcopy(snapshot.document)
    draft["entries"][0]["published_at"] = None
    assert _manifest(VaultSnapshot(draft, snapshot.attachments))
    draft["attachments"][0]["filename"] = "other.png"
    with pytest.raises(InvalidVaultError):
        _manifest(VaultSnapshot(draft, snapshot.attachments))


def test_reader_rejects_invalid_schema_before_returning_snapshot():
    """O parser CPV1 não devolve snapshot se um documento autenticado viola schema v1."""
    document = volume_snapshot().document
    document["entries"][0]["favorite"] = 1
    raw_manifest = json.dumps({"document": document, "attachments": []}, separators=(",", ":")).encode()
    raw = b"\x01" + struct.pack(">I", len(raw_manifest)) + raw_manifest
    with pytest.raises(InvalidVaultError):
        _parse_plaintext(raw)


def test_reader_rejects_duplicate_json_keys():
    """Não deixa o parser escolher silenciosamente o último valor de uma chave repetida."""
    document = volume_snapshot().document
    inner = json.dumps({"document": document, "attachments": []}, separators=(",", ":"))
    inner = inner.replace('"schema_version":1', '"schema_version":1,"schema_version":1', 1)
    raw_manifest = inner.encode()
    raw = b"\x01" + struct.pack(">I", len(raw_manifest)) + raw_manifest
    with pytest.raises(InvalidVaultError):
        _parse_plaintext(raw)


def test_schema_and_snapshot_reject_per_attachment_and_aggregate_limits(monkeypatch):
    """Verifica limites de anexos sem alocar imagens grandes de teste."""
    import caderno.vault.codec as codec

    original = fixture_snapshot()
    monkeypatch.setattr(codec, "MAX_ATTACHMENT", len(original.attachments[0].data) - 1)
    with pytest.raises(ValueError):
        _manifest(original)

    monkeypatch.setattr(codec, "MAX_ATTACHMENT", 100)
    monkeypatch.setattr(codec, "MAX_AGGREGATE", 100)
    document = original.document
    document["entries"][0]["attachments"].append("fixture-image-2")
    document["attachments"].append({
        "id": "fixture-image-2", "entry_id": "fixture-entry-1",
        "filename": "pixel-2.png", "media_type": "image/png",
    })
    second = VaultAttachment("fixture-image-2", "pixel-2.png", "image/png", b"x" * 40)
    with pytest.raises(ValueError):
        _manifest(VaultSnapshot(document, (*original.attachments, second)))


def test_manifest_and_record_attachment_ids_must_match():
    """Confirma que o parser rejeita um ID de anexo divergente do manifesto."""
    snapshot = fixture_snapshot()
    content = bytearray(plaintext(snapshot))
    manifest_size = struct.unpack_from(">I", content, 1)[0]
    marker = content.find(b"fixture-image-1", 5 + manifest_size)
    content[marker:marker + len("fixture-image-1")] = b"fixture-image-2"
    with pytest.raises(InvalidVaultError):
        _parse_plaintext(bytes(content))


def test_rejects_unbounded_manifest_before_parsing():
    """Confirma que um tamanho de manifesto acima do limite é rejeitado."""
    with pytest.raises(InvalidVaultError):
        _parse_plaintext(b"\x01" + struct.pack(">I", 0xFFFFFFFF))


def test_manifest_is_json_and_contains_binary_size_only():
    """Confirma que o manifesto é JSON e não contém a imagem codificada em Base64."""
    raw = _manifest(fixture_snapshot())
    manifest = json.loads(raw)
    assert manifest["attachments"][0]["size"] == len(fixture_snapshot().attachments[0].data)
    assert "iVBOR" not in raw.decode()


def test_schema_version_is_required():
    """Confirma que o conteúdo precisa declarar uma versão de schema reconhecida."""
    raw = json.dumps({"document": {}, "attachments": []}).encode()
    with pytest.raises(InvalidVaultError):
        _parse_plaintext(b"\x01" + struct.pack(">I", len(raw)) + raw)


def test_rejects_truncated_frame_and_bad_header_without_crypto_backend():
    """Testa framing inválido sem exigir PyNaCl nem derivar uma chave."""
    with pytest.raises(AuthenticationError):
        _read_cipher_frame(io.BytesIO(b"\x00\x00\x00\x20short"), 9)
    bad = HEADER.pack(b"BADMAGIC", 1, 1, 1, 0, 3, 268435456, b"s" * 16, b"h" * 24)
    with pytest.raises(InvalidVaultError):
        _read_header(io.BytesIO(bad))


def test_short_file_is_rejected_before_kdf_or_backend_import(tmp_path):
    """Confirma que arquivo curto é rejeitado antes de importar o backend criptográfico."""
    from caderno.vault.codec import decrypt_file

    target = tmp_path / "header-only.cpv"
    target.write_bytes(HEADER.pack(b"CPVAULT\0", 1, 1, 1, 0, 3, 268435456, b"s" * 16, b"h" * 24))
    with pytest.raises(InvalidVaultError):
        decrypt_file(str(target), "password")


@pytest.mark.parametrize("operation", ["open", "restore"])
def test_oversized_vault_is_rejected_before_hashing_or_decrypting(tmp_path, monkeypatch, operation):
    """Arquivos esparsos acima do teto não são lidos nem passam pela KDF."""
    from unittest.mock import Mock
    from caderno.vault import api, codec

    source = tmp_path / "oversized.cpv"
    destination = tmp_path / "restored.cpv"
    with source.open("wb") as output:
        output.truncate(codec.MAX_FILE + 1)
    reader = Mock(side_effect=AssertionError("arquivo acima do teto não deve ser lido"))
    decrypt = Mock(side_effect=AssertionError("arquivo acima do teto não deve ser decifrado"))
    monkeypatch.setattr(api.os, "fdopen", reader)
    monkeypatch.setattr(api, "decrypt_file", decrypt)

    with pytest.raises(InvalidVaultError):
        if operation == "open":
            api.open_vault(source, "synthetic-password")
        else:
            api.restore_backup(source, destination, "synthetic-password")

    reader.assert_not_called()
    decrypt.assert_not_called()
    assert not destination.exists()


def test_fingerprint_bounds_reads_if_file_grows_after_stat(tmp_path, monkeypatch):
    """Mesmo com stat obsoleto, o hash lê no máximo teto+1 e rejeita crescimento."""
    from types import SimpleNamespace
    from caderno.vault import api

    path = tmp_path / "growing.cpv"
    path.write_bytes(b"x" * 32)
    real_fdopen = api.os.fdopen
    metadata = path.stat()
    reads = []

    class ObservedFile:
        def __init__(self, descriptor, mode):
            self.file = real_fdopen(descriptor, mode)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            self.file.close()

        def read(self, size):
            data = self.file.read(size)
            reads.append(len(data))
            return data

    monkeypatch.setattr(api, "MAX_FILE", 8)
    monkeypatch.setattr(api.os, "fstat", lambda _fd: SimpleNamespace(st_mode=metadata.st_mode, st_size=0))
    monkeypatch.setattr(api.os, "fdopen", ObservedFile)

    with pytest.raises(InvalidVaultError):
        api._fingerprint(path)

    assert sum(reads) == 9


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [("kdf", 2), ("stream", 2), ("flags", 1), ("opslimit", 4), ("memlimit", 64 * 1024 * 1024)],
)
def test_header_profile_rejected_before_argon2_kdf(tmp_path, monkeypatch, field, invalid_value):
    """Prova por spy que qualquer perfil CPV1 desconhecido é recusado antes de Argon2id."""
    import caderno.vault.codec as codec

    target = tmp_path / f"invalid-{field}.cpv"
    header = list(HEADER.unpack(HEADER.pack(b"CPVAULT\0", 1, 1, 1, 0, 3, 268435456, b"s" * 16, b"h" * 24)))
    index = {"kdf": 2, "stream": 3, "flags": 4, "opslimit": 5, "memlimit": 6}[field]
    header[index] = invalid_value
    target.write_bytes(HEADER.pack(*header) + struct.pack(">I", 17) + b"x" * 17)
    calls = []
    monkeypatch.setattr(codec, "_derive", lambda *args: calls.append(args))
    with pytest.raises(InvalidVaultError):
        codec.decrypt_file(str(target), "password")
    assert calls == []


def test_final_tag_must_be_empty_and_trailing_bytes_are_rejected():
    """Confirma que o stream termina em TAG_FINAL vazio e imediatamente chega ao EOF."""
    assert _is_final_frame(b"", 2, 0, 2)
    with pytest.raises(AuthenticationError):
        _is_final_frame(b"x", 2, 0, 2)
    with pytest.raises(AuthenticationError):
        _is_final_frame(b"", 3, 0, 2)
    with pytest.raises(AuthenticationError):
        _require_eof(io.BytesIO(b"extra"))


def test_create_no_overwrite_stale_session_and_failed_replace(tmp_path, monkeypatch):
    """Simula falhas de persistência, destino existente e edição concorrente."""
    import caderno.vault.api as api

    monkeypatch.setattr(api, "new_key", lambda password: (b"s" * 16, b"k" * 32))
    monkeypatch.setattr(api, "_encrypt_prepared_file", lambda output, encoded, salt, key: output.write(b"CPV test"))
    target = tmp_path / "test.cpv"
    session = api.create_vault(target, "password", fixture_snapshot())
    assert not hasattr(session, "_password")
    original = target.read_bytes()
    with pytest.raises(FileExistsError):
        api.create_vault(target, "password", fixture_snapshot())
    target.write_bytes(b"external edit")
    with pytest.raises(api.ConcurrentModificationError):
        session.save(fixture_snapshot())
    target.write_bytes(original)
    before = target.read_bytes()
    monkeypatch.setattr(api.os, "replace", lambda *args: (_ for _ in ()).throw(OSError("simulated")))
    with pytest.raises(OSError):
        session.save(fixture_snapshot())
    assert target.read_bytes() == before
    session.close()


def test_create_race_preserves_destination_created_before_atomic_link(tmp_path, monkeypatch):
    """Não sobrescreve um destino que aparece entre a checagem e o link atômico."""
    import caderno.vault.api as api

    monkeypatch.setattr(api, "new_key", lambda password: (b"s" * 16, b"k" * 32))
    monkeypatch.setattr(api, "_encrypt_prepared_file", lambda output, encoded, salt, key: output.write(b"synthetic ciphertext"))
    target = tmp_path / "race.cpv"
    sentinel = b"file created by a competing writer"
    real_link = api.os.link

    def create_competing_destination(source, destination, **kwargs):
        Path(destination).write_bytes(sentinel)
        return real_link(source, destination, **kwargs)

    monkeypatch.setattr(api.os, "link", create_competing_destination)

    with pytest.raises(FileExistsError):
        api.create_vault(target, "synthetic password", fixture_snapshot())

    assert target.read_bytes() == sentinel
    assert list(tmp_path.glob(".cpvault-*")) == []


def test_post_replace_directory_fsync_failure_updates_session(tmp_path, monkeypatch):
    """Simula falha de durabilidade após replace e verifica o estado visível da sessão."""
    import caderno.vault.api as api

    monkeypatch.setattr(api, "new_key", lambda password: (b"s" * 16, b"k" * 32))
    monkeypatch.setattr(api, "_encrypt_prepared_file", lambda output, encoded, salt, key: output.write(key[:4]))
    target = tmp_path / "durability.cpv"
    session = api.create_vault(target, "password", fixture_snapshot())
    original_snapshot = session.snapshot
    monkeypatch.setattr(api, "new_key", lambda password: (b"t" * 16, b"n" * 32))
    monkeypatch.setattr(api, "password_matches", lambda *_args: True)
    monkeypatch.setattr(api, "_sync_parent", lambda path: (_ for _ in ()).throw(
        api.DurabilityUncertainError("simulated directory fsync failure")
    ))
    with pytest.raises(api.DurabilityUncertainError):
        session.change_password("password", "new password")
    assert target.read_bytes() == b"nnnn"
    assert session.snapshot == original_snapshot
    assert session._key == b"n" * 32
    assert session._fingerprint == api._fingerprint(target)
    session.close()


def test_crypto_backend_roundtrip_and_authentication(tmp_path):
    """Usa PyNaCl real para criar/abrir um cofre e rejeitar senha incorreta."""
    from caderno.vault.api import create_vault, open_vault
    from caderno.vault.model import AuthenticationError

    target = tmp_path / "fixture.cpv"
    original = fixture_snapshot()
    session = create_vault(target, "senha de teste", original)
    assert target.stat().st_mode & 0o777 == 0o600
    assert open_vault(target, "senha de teste").snapshot.document == original.document
    with pytest.raises(FileExistsError):
        create_vault(target, "outra", original)
    with pytest.raises(AuthenticationError):
        open_vault(target, "senha errada")
    session.close()


def test_reference_vault_from_released_version_still_opens(tmp_path):
    """Abre bytes gravados pela 1.4.3 com a wheel oficial; não regrave a fixture para o teste passar."""
    from caderno.vault.api import open_vault

    target = tmp_path / "referencia.cpv"
    target.write_bytes((ROOT / "fixtures/cofre_referencia.cpv").read_bytes())
    with pytest.raises(AuthenticationError):
        open_vault(target, "senha errada")
    session = open_vault(target, "sênha de referência")
    assert session.snapshot == fixture_snapshot()
    session.close()


def test_encrypted_backup_and_restore_copy_ciphertext_without_plaintext(tmp_path):
    """Exports/restores CPV1 bytes exactly and keeps the pre-password-change copy valid."""
    from caderno.vault import api

    source = tmp_path / "source.cpv"
    backup = tmp_path / "backup.cpv"
    restored_path = tmp_path / "restored.cpv"
    original = fixture_snapshot()
    document = original.document
    document["entries"][0]["body_markdown"] += " synthetic-backup-marker"
    snapshot = VaultSnapshot(document, original.attachments)
    session = api.create_vault(source, "synthetic old password", snapshot)
    original_ciphertext = source.read_bytes()

    assert session.export_backup(backup) == backup
    assert backup.read_bytes() == original_ciphertext
    assert source.read_bytes() == original_ciphertext
    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert b"synthetic-backup-marker" not in backup.read_bytes()
    session.change_password("synthetic old password", "synthetic new password")
    restored = api.restore_backup(backup, restored_path, "synthetic old password")
    assert restored.path == restored_path
    assert restored.snapshot == snapshot
    assert restored_path.read_bytes() == original_ciphertext
    with pytest.raises(AuthenticationError):
        api.open_vault(backup, "synthetic new password")
    restored.close()
    session.close()


def test_backup_and_restore_never_overwrite_or_publish_invalid_backup(tmp_path):
    """Preserves existing destinations and leaves no destination after auth failure."""
    from caderno.vault import api

    source = tmp_path / "source.cpv"
    backup = tmp_path / "backup.cpv"
    existing = tmp_path / "existing.cpv"
    target = tmp_path / "restored.cpv"
    session = api.create_vault(source, "synthetic password", fixture_snapshot())
    session.export_backup(backup)
    existing.write_bytes(b"synthetic existing destination")
    with pytest.raises(FileExistsError):
        session.export_backup(existing)
    with pytest.raises(FileExistsError):
        api.restore_backup(backup, existing, "synthetic password")
    with pytest.raises(AuthenticationError):
        api.restore_backup(backup, target, "synthetic wrong password")
    assert existing.read_bytes() == b"synthetic existing destination"
    assert not target.exists()
    assert list(tmp_path.glob(".cpvault-*")) == []
    session.close()


def test_stale_session_cannot_export_and_symlink_backup_is_rejected(tmp_path):
    """Rejects stale source state and symlink destinations before publishing a copy."""
    from caderno.vault import api

    source = tmp_path / "source.cpv"
    link = tmp_path / "backup-link.cpv"
    target = tmp_path / "backup.cpv"
    creator = api.create_vault(source, "synthetic password", fixture_snapshot())
    stale = api.open_vault(source, "synthetic password")
    link.symlink_to(source)
    with pytest.raises(ValueError, match="symlink"):
        creator.export_backup(link)
    changed = creator.snapshot.document
    changed["entries"][0]["body_markdown"] += " updated"
    creator.save(VaultSnapshot(changed, creator.snapshot.attachments))
    with pytest.raises(api.ConcurrentModificationError):
        stale.export_backup(target)
    assert not target.exists()
    stale.close()
    creator.close()


def test_backup_copy_reports_directory_durability_uncertainty(tmp_path, monkeypatch):
    """Signals post-publication fsync uncertainty while leaving the copy visible."""
    from caderno.vault import api

    source = tmp_path / "source.cpv"
    backup = tmp_path / "backup.cpv"
    session = api.create_vault(source, "synthetic password", fixture_snapshot())
    monkeypatch.setattr(api, "_sync_parent", lambda _path: (_ for _ in ()).throw(
        api.DurabilityUncertainError("synthetic directory fsync failure")
    ))

    with pytest.raises(api.DurabilityUncertainError):
        session.export_backup(backup)

    assert backup.exists()
    assert backup.read_bytes() == source.read_bytes()
    assert list(tmp_path.glob(".cpvault-*")) == []
    session.close()


@pytest.mark.parametrize("suffix", ["truncated", "tampered"])
def test_restore_invalid_backup_never_publishes_destination(tmp_path, suffix):
    """Rejects an unauthenticated backup before creating its restored path."""
    from caderno.vault import api

    source = tmp_path / "source.cpv"
    backup = tmp_path / f"{suffix}.cpv"
    target = tmp_path / "restored.cpv"
    session = api.create_vault(source, "synthetic password", fixture_snapshot())
    session.export_backup(backup)
    encrypted = backup.read_bytes()
    backup.write_bytes(encrypted[:-1] if suffix == "truncated" else encrypted[:-2] + b"xx")

    with pytest.raises(AuthenticationError):
        api.restore_backup(backup, target, "synthetic password")

    assert not target.exists()
    assert list(tmp_path.glob(".cpvault-*")) == []
    session.close()


def test_restore_copy_reports_directory_durability_uncertainty(tmp_path, monkeypatch):
    """Leaves the authenticated copy visible when parent fsync fails after linking."""
    from caderno.vault import api

    source = tmp_path / "source.cpv"
    backup = tmp_path / "backup.cpv"
    target = tmp_path / "restored.cpv"
    session = api.create_vault(source, "synthetic password", fixture_snapshot())
    session.export_backup(backup)
    session.close()
    monkeypatch.setattr(api, "_sync_parent", lambda _path: (_ for _ in ()).throw(
        api.DurabilityUncertainError("synthetic directory fsync failure")
    ))

    with pytest.raises(api.DurabilityUncertainError):
        api.restore_backup(backup, target, "synthetic password")

    assert target.exists()
    assert target.read_bytes() == backup.read_bytes()
    assert list(tmp_path.glob(".cpvault-*")) == []


def test_restore_rejects_fifo_without_blocking_or_publishing(tmp_path):
    """Rejects a FIFO source immediately instead of waiting for a writer."""
    import os
    from caderno.vault import api

    fifo = tmp_path / "synthetic-backup.fifo"
    target = tmp_path / "restored.cpv"
    os.mkfifo(fifo, 0o600)

    with pytest.raises(ValueError, match="arquivo regular"):
        api.restore_backup(fifo, target, "synthetic password")
    with pytest.raises(ValueError, match="arquivo regular"):
        api.open_vault(fifo, "synthetic password")

    assert not target.exists()


def test_crypto_backend_rejects_tampered_stream_without_publishing_snapshot(tmp_path, monkeypatch):
    """Rejeita mutações reais do envelope sem construir uma sessão parcial."""
    from caderno.vault import api

    original = fixture_snapshot()
    source = tmp_path / "original.cpv"
    session = api.create_vault(source, "senha de teste", original)
    session.close()
    encrypted = source.read_bytes()
    final_start = HEADER.size
    while True:
        frame_size = struct.unpack_from(">I", encrypted, final_start)[0]
        next_frame = final_start + 4 + frame_size
        if next_frame == len(encrypted):
            break
        final_start = next_frame
    mutations = [
        ("salt.cpv", encrypted[:25] + bytes([encrypted[25] ^ 1]) + encrypted[26:], AuthenticationError),
        ("cipher.cpv", encrypted[:HEADER.size + 4] + bytes([encrypted[HEADER.size + 4] ^ 1]) + encrypted[HEADER.size + 5:], AuthenticationError),
        ("truncated.cpv", encrypted[:-1], AuthenticationError),
        ("no-final.cpv", encrypted[:final_start], AuthenticationError),
        ("trailing.cpv", encrypted + b"x", AuthenticationError),
        ("unknown-kdf.cpv", encrypted[:10] + b"\x02" + encrypted[11:], InvalidVaultError),
    ]
    published = []
    monkeypatch.setattr(api, "VaultSession", lambda *args, **kwargs: published.append(args))
    for name, altered, expected_error in mutations:
        target = tmp_path / name
        target.write_bytes(altered)
        with pytest.raises(expected_error):
            api.open_vault(target, "senha de teste")
        assert published == []


def _authenticated_frames(salt, key, messages):
    """Produz frames de teste autenticados pelo secretstream real."""
    from caderno.vault import codec

    bindings, _ = codec._bindings()
    aad, _, state = codec._header(salt, key)
    frames = []
    for payload, tag in messages:
        ciphertext = bindings.crypto_secretstream_xchacha20poly1305_push(state, payload, aad, tag)
        frames.append(struct.pack(">I", len(ciphertext)) + ciphertext)
    return aad, frames


@pytest.mark.parametrize("case", ["invalid-schema", "reordered", "duplicated", "nonempty-final"])
def test_authenticated_malformed_stream_never_publishes_session(tmp_path, monkeypatch, case):
    """Rejeita corrupção de sequência e registros autenticados inválidos pela API real."""
    from caderno.vault import api, codec

    password = "synthetic-stream-test-password"
    salt, key = codec.new_key(password)
    bindings, _ = codec._bindings()
    message = bindings.crypto_secretstream_xchacha20poly1305_TAG_MESSAGE
    final = bindings.crypto_secretstream_xchacha20poly1305_TAG_FINAL
    if case == "invalid-schema":
        document = fixture_snapshot().document
        document["schema_version"] = 2
        manifest = json.dumps({"document": document, "attachments": []}).encode("utf-8")
        raw = b"\x01" + struct.pack(">I", len(manifest)) + manifest
        aad, frames = _authenticated_frames(salt, key, [(raw, message), (b"", final)])
        expected = InvalidVaultError
    elif case == "nonempty-final":
        aad, frames = _authenticated_frames(salt, key, [(b"invalid final", final)])
        expected = AuthenticationError
    else:
        aad, frames = _authenticated_frames(salt, key, [(b"first", message), (b"second", message), (b"", final)])
        frames = [frames[1], frames[0], frames[2]] if case == "reordered" else [frames[0], *frames]
        expected = AuthenticationError
    source = tmp_path / "malformed.cpv"
    destination = tmp_path / "restored.cpv"
    encrypted = aad + b"".join(frames)
    source.write_bytes(encrypted)
    published = []
    monkeypatch.setattr(api, "VaultSession", lambda *args, **kwargs: published.append(args))
    with pytest.raises(expected):
        api.open_vault(source, password)
    with pytest.raises(expected):
        api.restore_backup(source, destination, password)
    assert not published and not destination.exists()
    assert source.read_bytes() == encrypted


def test_crypto_backend_saves_changes_and_reopens_file(tmp_path):
    """Persiste texto alterado e preserva imagem e metadados após fechar a sessão."""
    from caderno.vault.api import create_vault, open_vault

    original = fixture_snapshot()
    target = tmp_path / "saved.cpv"
    session = create_vault(target, "senha de teste", original)

    updated_document = original.document
    updated_document["entries"][0]["body_markdown"] += " Alteração persistida na revisão dois."
    updated_document["attachments"][0]["filename"] = "pixel-atualizado.png"
    original_image = original.attachments[0]
    updated_image = VaultAttachment(
        original_image.id,
        "pixel-atualizado.png",
        original_image.media_type,
        original_image.data,
    )
    updated = VaultSnapshot(updated_document, [updated_image])

    session.save(updated)
    assert session.snapshot == updated
    session.close()

    reopened = open_vault(target, "senha de teste")
    assert reopened.snapshot.document == updated.document
    assert reopened.snapshot.attachments == updated.attachments
    reopened.close()


def test_crypto_backend_changes_password_and_preserves_snapshot(tmp_path):
    """Troca a senha real, rejeita a antiga e conserva textos e bytes dos anexos."""
    from caderno.vault.api import create_vault, open_vault

    original = fixture_snapshot()
    target = tmp_path / "password-change.cpv"
    session = create_vault(target, "senha antiga", original)
    session.change_password("senha antiga", "senha nova")
    session.close()

    with pytest.raises(AuthenticationError):
        open_vault(target, "senha antiga")
    reopened = open_vault(target, "senha nova")
    assert reopened.snapshot.document == original.document
    assert reopened.snapshot.attachments == original.attachments
    reopened.close()


@pytest.mark.parametrize("current, new, error", [
    ("senha errada", "senha nova", AuthenticationError),
    ("", "senha nova", AuthenticationError),
    ("senha atual", "", ValueError),
])
def test_rejected_password_change_writes_nothing(tmp_path, current, new, error):
    """Sessão aberta não dispensa a senha atual; a recusa mantém arquivo e sessão utilizáveis."""
    from caderno.vault.api import create_vault, open_vault

    target = tmp_path / "recusada.cpv"
    session = create_vault(target, "senha atual", fixture_snapshot())
    before = target.read_bytes()
    with pytest.raises(error):
        session.change_password(current, new)
    assert target.read_bytes() == before
    session.save(session.snapshot)
    session.close()
    open_vault(target, "senha atual").close()


def test_crypto_backend_replace_failure_preserves_original_and_cleans_temp(tmp_path, monkeypatch):
    """Falha pré-replace preserva o arquivo/snapshot anterior e remove temporário cifrado."""
    import caderno.vault.api as api

    original = fixture_snapshot()
    target = tmp_path / "replace-failure.cpv"
    session = api.create_vault(target, "senha de teste", original)
    original_bytes = target.read_bytes()
    changed_document = original.document
    changed_document["entries"][0]["body_markdown"] += " alteração que não deve persistir"
    changed = VaultSnapshot(changed_document, original.attachments)
    monkeypatch.setattr(api.os, "replace", lambda *args: (_ for _ in ()).throw(OSError("replace simulado")))

    with pytest.raises(OSError, match="replace simulado"):
        session.save(changed)

    assert target.read_bytes() == original_bytes
    assert session.snapshot.document == original.document
    assert session.snapshot.attachments == original.attachments
    reopened = api.open_vault(target, "senha de teste")
    assert reopened.snapshot.document == original.document
    assert reopened.snapshot.attachments == original.attachments
    assert list(tmp_path.glob(".cpvault-*")) == []
    reopened.close()
    monkeypatch.undo()
    session.save(changed)
    assert session.snapshot == changed
    assert session._fingerprint == api._fingerprint(target)
    saved = api.open_vault(target, "senha de teste")
    assert saved.snapshot.document == changed.document
    assert saved.snapshot.attachments == changed.attachments
    assert list(tmp_path.glob(".cpvault-*")) == []
    saved.close()
    session.close()


def test_real_save_tempfile_excludes_selected_plaintext_markers(tmp_path, monkeypatch):
    """Busca marcadores sintéticos selecionados antes de delegar ao replace real."""
    import caderno.vault.api as api

    original = fixture_snapshot()
    target = tmp_path / "encrypted-temp.cpv"
    session = api.create_vault(target, "senha de teste", original)
    observed = []
    real_replace = api.os.replace

    def inspect_then_replace(source, destination, *args, **kwargs):
        data = Path(source).read_bytes()
        observed.append(data)
        return real_replace(source, destination, *args, **kwargs)

    monkeypatch.setattr(api.os, "replace", inspect_then_replace)
    changed_doc = original.document
    changed_doc["entries"][0]["body_markdown"] += " marker-plaintext-temporary"
    session.save(VaultSnapshot(changed_doc, original.attachments))

    assert len(observed) == 1
    encrypted_temp = observed[0]
    plaintext_markers = [
        b"senha de teste",
        session._key,
        original.document["entries"][0]["title"].encode(),
        changed_doc["entries"][0]["body_markdown"].encode(),
        original.attachments[0].name.encode(),
        original.attachments[0].data[:32],
    ]
    assert all(marker not in encrypted_temp for marker in plaintext_markers)
    assert target.read_bytes() == encrypted_temp
    assert list(tmp_path.glob(".cpvault-*")) == []
    session.close()


def test_closed_session_rejects_operations_before_kdf(tmp_path, monkeypatch):
    """Sessão fechada rejeita leitura/escrita sem derivar chave de senha nova."""
    import caderno.vault.api as api

    session = api.create_vault(tmp_path / "closed.cpv", "senha de teste", fixture_snapshot())
    session.close()
    kdf_calls = []
    monkeypatch.setattr(api, "new_key", lambda password: kdf_calls.append(password))
    monkeypatch.setattr(api, "password_matches", lambda *args: kdf_calls.append(args))
    with pytest.raises(RuntimeError):
        _ = session.snapshot
    with pytest.raises(RuntimeError):
        session.save(fixture_snapshot())
    with pytest.raises(RuntimeError):
        session.change_password("senha de teste", "não derivar")
    assert kdf_calls == []


def test_two_real_sessions_reject_stale_save_without_overwriting(tmp_path):
    """Duas sessões reais não permitem que uma revisão obsoleta sobrescreva a nova."""
    from caderno.vault.api import ConcurrentModificationError, create_vault, open_vault

    original = fixture_snapshot()
    target = tmp_path / "two-sessions.cpv"
    creator = create_vault(target, "senha de teste", original)
    first = open_vault(target, "senha de teste")
    stale = open_vault(target, "senha de teste")
    creator.close()
    newer_document = first.snapshot.document
    newer_document["entries"][0]["body_markdown"] += " revisão mais recente"
    newer = VaultSnapshot(newer_document, first.snapshot.attachments)
    first.save(newer)
    saved_bytes = target.read_bytes()
    stale_document = stale.snapshot.document
    stale_document["entries"][1]["body_markdown"] += " alteração obsoleta"
    with pytest.raises(ConcurrentModificationError):
        stale.save(VaultSnapshot(stale_document, stale.snapshot.attachments))
    assert target.read_bytes() == saved_bytes
    assert stale.snapshot == original
    reopened = open_vault(target, "senha de teste")
    assert reopened.snapshot == newer
    reopened.close()
    first.close()
    stale.close()


def test_crypto_backend_roundtrips_volume_fixture_and_images(tmp_path):
    """Usa PyNaCl real para cifrar e reabrir as notas longas e as imagens da fixture."""
    from caderno.vault.api import create_vault, open_vault

    original = volume_snapshot()
    target = tmp_path / "volume.cpv"
    session = create_vault(target, "senha de teste", original)
    encrypted = target.read_bytes()
    for entry in original.document["entries"]:
        assert entry["title"].encode("utf-8") not in encrypted
        assert entry["body_markdown"].encode("utf-8") not in encrypted
    for attachment in original.attachments:
        assert attachment.name.encode("utf-8") not in encrypted
        assert attachment.data and attachment.data[:32] not in encrypted
    reopened = open_vault(target, "senha de teste")
    assert reopened.snapshot.document == original.document
    assert reopened.snapshot.attachments == original.attachments
    reopened.close()
    session.close()


def test_crypto_backend_roundtrips_one_million_words(tmp_path):
    """Cifra e reabre um milhão de palavras e as imagens de teste sem gravar fixture gigante."""
    from caderno.vault.api import create_vault, open_vault

    original = million_word_snapshot()
    assert sum(len(entry["body_markdown"].split()) for entry in original.document["entries"]) == 1_000_000
    target = tmp_path / "million-words.cpv"
    session = create_vault(target, "senha de teste", original)
    encrypted = target.read_bytes()
    for entry in original.document["entries"][::40]:
        assert entry["title"].encode("utf-8") not in encrypted
        assert entry["body_markdown"].encode("utf-8") not in encrypted
    reopened = open_vault(target, "senha de teste")
    assert reopened.snapshot.document == original.document
    assert reopened.snapshot.attachments == original.attachments
    reopened.close()
    session.close()
