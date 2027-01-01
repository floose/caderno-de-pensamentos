"""CPV1 file codec backed by PyNaCl/libsodium secretstream."""

from __future__ import annotations

import hmac
import json
import os
import struct
import unicodedata
from dataclasses import dataclass

from .model import (
    AuthenticationError, CapacityExceededError, InvalidVaultError,
    VaultAttachment, VaultSnapshot,
)
from .schema import reject_duplicate_keys, validate_document_v1

MAGIC = b"CPVAULT\0"
VERSION = 1
OPS = 3
MEM = 268435456
SALT_BYTES = 16
CHUNK = 65536
STREAM_ABYTES = 17
MAX_CONTENT_BYTES = 100_000_000
MAX_STRUCTURE_BYTES = 10 * 1024 * 1024
MAX_PLAINTEXT = MAX_CONTENT_BYTES + MAX_STRUCTURE_BYTES
MAX_MANIFEST = MAX_PLAINTEXT
MAX_ATTACHMENTS = 256
MAX_ATTACHMENT = 8 * 1024 * 1024
MAX_AGGREGATE = MAX_CONTENT_BYTES
HEADER = struct.Struct(">8sHBBBIQ16s24s")
MAX_FILE = HEADER.size + MAX_PLAINTEXT + (((MAX_PLAINTEXT + CHUNK - 1) // CHUNK) + 1) * (4 + STREAM_ABYTES)


@dataclass(frozen=True, slots=True)
class _EncodedSnapshot:
    manifest: bytes
    attachments: tuple[VaultAttachment, ...]


def _bindings():
    """Importa PyNaCl sob demanda para permitir inspecionar o pacote sem backend."""
    from nacl import bindings, pwhash

    return bindings, pwhash


def _password_bytes(password: str) -> bytes:
    """Aplica a normalização CPV1 e impõe o limite de bytes antes da KDF."""
    if not isinstance(password, str):
        raise TypeError("A senha deve ser texto")
    encoded = unicodedata.normalize("NFC", password).encode("utf-8")
    if not encoded or len(encoded) > 1024:
        raise ValueError("A senha deve ter entre 1 e 1024 bytes UTF-8")
    return encoded


def _derive(password: str, salt: bytes) -> bytes:
    """Deriva a chave CPV1 com perfil Argon2id fixo, nunca controlado pelo arquivo."""
    _, pwhash = _bindings()
    return pwhash.argon2id.kdf(32, _password_bytes(password), salt, opslimit=OPS, memlimit=MEM)


def _validate_file_size(size: int):
    """Rejeita arquivos fora dos limites globais antes de carregar o backend/KDF."""
    minimum = HEADER.size + 4 + STREAM_ABYTES
    if size < minimum or size > MAX_FILE:
        raise InvalidVaultError("Tamanho de arquivo CPV1 inválido")


def new_key(password: str) -> tuple[bytes, bytes]:
    """Gera salt aleatório e deriva a chave para uma nova gravação de cofre."""
    salt = os.urandom(SALT_BYTES)
    return salt, _derive(password, salt)


def password_matches(password: str, salt: bytes, key: bytes) -> bool:
    """Deriva a chave com o salt dado e a compara em tempo constante, sem ler o arquivo."""
    try:
        candidate = _derive(password, salt)
    except ValueError:  # Vazia ou acima do limite: nunca protegeu um cofre.
        return False
    return hmac.compare_digest(candidate, key)


def _manifest(snapshot: VaultSnapshot) -> bytes:
    """Devolve o manifesto validado, com a mesma preparação usada na escrita."""
    return _prepare_snapshot(snapshot).manifest


def _prepare_snapshot(snapshot: VaultSnapshot) -> _EncodedSnapshot:
    """Valida e mede os registros exatos antes de cifrar ou escrever no stream.

    Não altera o snapshot. Schema inválido levanta InvalidVaultError; limites
    excedidos levantam CapacityExceededError antes de qualquer byte de saída.
    """
    document = snapshot.document
    validate_document_v1(document, snapshot.attachments)
    content_size = _content_size(document, snapshot.attachments)
    _check_attachment_capacity(snapshot.attachments)
    attachments = [{"id": item.id, "name": item.name, "media_type": item.media_type,
                    "size": len(item.data)} for item in snapshot.attachments]
    raw = json.dumps({"document": document, "attachments": attachments}, ensure_ascii=False,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    encoded = _EncodedSnapshot(raw, snapshot.attachments)
    _validate_encoded_capacity(encoded, content_size)
    return encoded


def _content_size(document: dict, attachments: tuple[VaultAttachment, ...]) -> int:
    """Conta títulos/corpos UTF-8 e binários, excluindo metadados e escaping JSON."""
    size = sum(len(item.data) for item in attachments)
    size += sum(len(entry[field].encode("utf-8")) for entry in document["entries"]
                for field in ("title", "body_markdown"))
    if size > MAX_CONTENT_BYTES:
        raise CapacityExceededError("content", actual_bytes=size, limit_bytes=MAX_CONTENT_BYTES)
    return size


def _check_structure_capacity(plaintext_size: int, content_size: int):
    """Limita os bytes reais de metadados, expansão JSON e registros."""
    size = plaintext_size - content_size
    if size < 0:
        raise InvalidVaultError("Contagem de estrutura CPV1 inválida")
    if size > MAX_STRUCTURE_BYTES:
        raise CapacityExceededError("structure", actual_bytes=size, limit_bytes=MAX_STRUCTURE_BYTES)


def _attachment_header(attachment: VaultAttachment) -> bytes:
    """Monta o cabeçalho binário usado tanto na medição quanto na emissão."""
    ident = attachment.id.encode("utf-8")
    if not ident or len(ident) > 65535:
        raise ValueError("ID de anexo inválido")
    return b"\x02" + struct.pack(">H", len(ident)) + ident + struct.pack(">Q", len(attachment.data))


def _validate_encoded_capacity(encoded: _EncodedSnapshot, content_size: int):
    """Recusa excesso antes da cifra; inclui cabeçalhos, frames e TAG_FINAL vazio."""
    size = 5 + len(encoded.manifest)
    size += sum(len(_attachment_header(item)) + len(item.data) for item in encoded.attachments)
    _check_structure_capacity(size, content_size)
    if len(encoded.manifest) > MAX_MANIFEST:
        raise CapacityExceededError("manifest", actual_bytes=len(encoded.manifest), limit_bytes=MAX_MANIFEST)
    if size > MAX_PLAINTEXT:
        raise CapacityExceededError("plaintext", actual_bytes=size, limit_bytes=MAX_PLAINTEXT)
    frames = (size + CHUNK - 1) // CHUNK + 1
    file_size = HEADER.size + size + frames * (4 + STREAM_ABYTES)
    if file_size > MAX_FILE:
        raise CapacityExceededError("file", actual_bytes=file_size, limit_bytes=MAX_FILE)


def _check_attachment_capacity(attachments):
    if len(attachments) > MAX_ATTACHMENTS:
        raise CapacityExceededError("attachment")
    total = sum(len(item.data) for item in attachments)
    if total > MAX_AGGREGATE:
        raise CapacityExceededError("attachment", actual_bytes=total, limit_bytes=MAX_AGGREGATE)
    for item in attachments:
        if len(item.data) > MAX_ATTACHMENT:
            raise CapacityExceededError("attachment", actual_bytes=len(item.data), limit_bytes=MAX_ATTACHMENT)


def _records(snapshot: VaultSnapshot):
    """Produz manifesto primeiro e registros binários de anexos na ordem declarada."""
    encoded = _prepare_snapshot(snapshot)
    yield from _encoded_records(encoded)


def _encoded_records(encoded):
    """Emite os bytes medidos na preparação sem copiar o manifesto inteiro."""
    yield b"\x01" + struct.pack(">I", len(encoded.manifest))
    for offset in range(0, len(encoded.manifest), CHUNK):
        yield encoded.manifest[offset:offset + CHUNK]
    for attachment in encoded.attachments:
        yield _attachment_header(attachment)
        for offset in range(0, len(attachment.data), CHUNK):
            yield attachment.data[offset:offset + CHUNK]


def _header(salt: bytes, key: bytes):
    """Inicializa secretstream e monta o cabeçalho CPV1 usado como AAD."""
    bindings, _ = _bindings()
    state = bindings.crypto_secretstream_xchacha20poly1305_state()
    stream_header = bindings.crypto_secretstream_xchacha20poly1305_init_push(state, key)
    data = HEADER.pack(MAGIC, VERSION, 1, 1, 0, OPS, MEM, salt, stream_header)
    return data, key, state


def _write_frame(output, state, plaintext: bytes, aad: bytes, tag: int):
    """Autentica e grava um frame, respeitando o limite total do arquivo."""
    bindings, _ = _bindings()
    cipher = bindings.crypto_secretstream_xchacha20poly1305_push(state, plaintext, aad, tag)
    if output.tell() + 4 + len(cipher) > MAX_FILE:
        raise CapacityExceededError("file", actual_bytes=output.tell() + 4 + len(cipher), limit_bytes=MAX_FILE)
    output.write(struct.pack(">I", len(cipher)))
    output.write(cipher)


def encrypt_file(output, snapshot: VaultSnapshot, salt: bytes, key: bytes):
    """Cifra snapshot válido em frames e encerra com TAG_FINAL, sem fechar o stream.

    Excesso de capacidade levanta CapacityExceededError antes de escrever;
    falhas de I/O propagam ao chamador, responsável pela publicação atômica.
    """
    encoded = _prepare_snapshot(snapshot)
    _encrypt_prepared_file(output, encoded, salt, key)


def _encrypt_prepared_file(output, encoded: _EncodedSnapshot, salt: bytes, key: bytes):
    """Cifra uma preparação já validada, sem reserializar; propaga falhas de I/O."""
    bindings, _ = _bindings()
    aad, _, state = _header(salt, key)
    tag_message = bindings.crypto_secretstream_xchacha20poly1305_TAG_MESSAGE
    tag_final = bindings.crypto_secretstream_xchacha20poly1305_TAG_FINAL
    output.write(aad)
    pending = bytearray()
    total = 0
    for record in _encoded_records(encoded):
        total += len(record)
        if total > MAX_PLAINTEXT:
            raise CapacityExceededError("plaintext", actual_bytes=total, limit_bytes=MAX_PLAINTEXT)
        pending.extend(record)
        while len(pending) >= CHUNK:
            _write_frame(output, state, bytes(pending[:CHUNK]), aad, tag_message)
            del pending[:CHUNK]
    if pending:
        _write_frame(output, state, bytes(pending), aad, tag_message)
    _write_frame(output, state, b"", aad, tag_final)
    output.flush()
    os.fsync(output.fileno())


def _read_header(source):
    """Valida todos os IDs e o perfil permitido antes de executar Argon2id."""
    raw = source.read(HEADER.size)
    if len(raw) != HEADER.size:
        raise InvalidVaultError("Arquivo de cofre inválido")
    magic, version, kdf, stream, flags, ops, mem, salt, stream_header = HEADER.unpack(raw)
    if (magic, version, kdf, stream, flags, ops, mem) != (MAGIC, 1, 1, 1, 0, OPS, MEM):
        raise InvalidVaultError("Arquivo de cofre inválido")
    return raw, salt, stream_header


def _read_cipher_frame(source, file_size: int) -> bytes:
    """Lê um frame limitado pelo tamanho restante e pelo máximo do protocolo."""
    frame_header = source.read(4)
    if len(frame_header) != 4:
        raise AuthenticationError("Senha incorreta ou arquivo alterado")
    frame_size = struct.unpack(">I", frame_header)[0]
    if frame_size < STREAM_ABYTES or frame_size > CHUNK + STREAM_ABYTES:
        raise AuthenticationError("Senha incorreta ou arquivo alterado")
    if frame_size > file_size - source.tell():
        raise AuthenticationError("Senha incorreta ou arquivo alterado")
    frame = source.read(frame_size)
    if len(frame) != frame_size:
        raise AuthenticationError("Senha incorreta ou arquivo alterado")
    return frame


def _require_eof(source):
    """Exige EOF logo após TAG_FINAL para rejeitar bytes anexados ao arquivo."""
    if source.read(1):
        raise AuthenticationError("Senha incorreta ou arquivo alterado")


def _is_final_frame(message: bytes, tag: int, tag_message: int, tag_final: int) -> bool:
    """Aceita mensagens de dados ou um marcador final vazio, rejeitando outras tags."""
    if tag == tag_final and not message:
        return True
    if tag == tag_message:
        return False
    raise AuthenticationError("Senha incorreta ou arquivo alterado")


def decrypt_file(path: str, password: str):
    """Valida, autentica e interpreta o cofre; retorna snapshot, chave e salt."""
    _validate_file_size(os.path.getsize(path))
    bindings, _ = _bindings()
    state = bindings.crypto_secretstream_xchacha20poly1305_state()
    tag_message = bindings.crypto_secretstream_xchacha20poly1305_TAG_MESSAGE
    tag_final = bindings.crypto_secretstream_xchacha20poly1305_TAG_FINAL
    try:
        return _decrypt(path, password, bindings, state, tag_message, tag_final)
    except AuthenticationError:
        raise
    except InvalidVaultError:
        raise
    except Exception as exc:
        raise AuthenticationError("Senha incorreta ou arquivo alterado") from exc


def _decrypt(path, password, bindings, state, tag_message, tag_final):
    """Autentica o stream inteiro antes de expor qualquer snapshot ao chamador."""
    size = os.path.getsize(path)
    _validate_file_size(size)
    with open(path, "rb") as source:
        aad, salt, stream_header = _read_header(source)
        key = _derive(password, salt)
        bindings.crypto_secretstream_xchacha20poly1305_init_pull(state, stream_header, key)
        plaintext = bytearray()
        final_seen = False
        while not final_seen:
            ciphertext = _read_cipher_frame(source, size)
            message, tag = bindings.crypto_secretstream_xchacha20poly1305_pull(state, ciphertext, aad)
            final_seen = _is_final_frame(message, tag, tag_message, tag_final)
            if not final_seen:
                if len(plaintext) + len(message) > MAX_PLAINTEXT:
                    raise InvalidVaultError("Conteúdo do cofre excede o limite")
                plaintext.extend(message)
        _require_eof(source)
    return _parse_plaintext(plaintext), key, salt


def _parse_plaintext(plaintext: bytes | bytearray) -> VaultSnapshot:
    """Valida framing, manifesto e schema antes de construir o snapshot imutável.

    Lê por memoryview: fatiar bytes duplicaria textos e imagens na memória.
    """
    raw = memoryview(plaintext)
    if len(raw) > MAX_PLAINTEXT:
        raise InvalidVaultError("Conteúdo do cofre excede o limite")
    if len(raw) < 5 or raw[0] != 1:
        raise InvalidVaultError("Registros CPV1 inválidos")
    manifest_size = struct.unpack_from(">I", raw, 1)[0]
    if manifest_size > MAX_MANIFEST or 5 + manifest_size > len(raw):
        raise InvalidVaultError("Manifesto CPV1 inválido")
    manifest = json.loads(str(raw[5:5 + manifest_size], "utf-8"), object_pairs_hook=reject_duplicate_keys)
    if (not isinstance(manifest, dict) or set(manifest) != {"document", "attachments"}
            or not isinstance(manifest.get("document"), dict)):
        raise InvalidVaultError("Documento inválido")
    if manifest["document"].get("schema_version") != 1:
        raise InvalidVaultError("Versão de schema inválida")
    pos = 5 + manifest_size
    descriptors = manifest.get("attachments")
    if not isinstance(descriptors, list) or len(descriptors) > MAX_ATTACHMENTS:
        raise InvalidVaultError("Manifesto CPV1 inválido")
    _validate_outer_descriptors(descriptors)
    attachments = _parse_attachments(raw, pos, descriptors)
    validate_document_v1(manifest["document"], attachments)
    try:
        content_size = _content_size(manifest["document"], attachments)
        _check_structure_capacity(len(raw), content_size)
    except CapacityExceededError as exc:
        raise InvalidVaultError("Capacidade do cofre excede o limite") from exc
    return VaultSnapshot(manifest["document"], attachments)


def _validate_outer_descriptors(descriptors: list):
    required = {"id", "name", "media_type", "size"}
    for item in descriptors:
        if not isinstance(item, dict) or set(item) != required:
            raise InvalidVaultError("Descritor binário inválido")
        if not all(isinstance(item[field], str) and item[field] for field in ("id", "name", "media_type")):
            raise InvalidVaultError("Metadados binários inválidos")
        if type(item["size"]) is not int or item["size"] < 0:
            raise InvalidVaultError("Tamanho de anexo inválido")


def _parse_attachments(raw: memoryview, pos: int, descriptors: list) -> tuple[VaultAttachment, ...]:
    """Confere IDs, referências e tamanhos dos anexos contra o manifesto autenticado."""
    expected = {str(item["id"]): item for item in descriptors}
    if len(expected) != len(descriptors):
        raise InvalidVaultError("IDs duplicados no manifesto")
    found = []
    seen = set()
    total = 0
    for _ in descriptors:
        if pos + 3 > len(raw) or raw[pos] != 2:
            raise InvalidVaultError("Registro de anexo inválido")
        ident_size = struct.unpack_from(">H", raw, pos + 1)[0]
        pos += 3
        if pos + ident_size + 8 > len(raw):
            raise InvalidVaultError("Registro de anexo truncado")
        ident = str(raw[pos:pos + ident_size], "utf-8")
        pos += ident_size
        size = struct.unpack_from(">Q", raw, pos)[0]
        pos += 8
        total += size
        if ident in seen or ident not in expected or size != expected[ident]["size"] or size > MAX_ATTACHMENT or total > MAX_AGGREGATE:
            raise InvalidVaultError("Anexo não corresponde ao manifesto")
        seen.add(ident)
        if pos + size > len(raw):
            raise InvalidVaultError("Dados de anexo truncados")
        found.append(VaultAttachment(ident, expected[ident]["name"], expected[ident]["media_type"], bytes(raw[pos:pos + size])))
        pos += size
    if pos != len(raw) or {a.id for a in found} != set(expected):
        raise InvalidVaultError("Registros extras ou ausentes")
    return tuple(found)
