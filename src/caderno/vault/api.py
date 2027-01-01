"""Small filesystem facade around CPV1 encrypted snapshots."""

from __future__ import annotations

import fcntl
import hashlib
import os
import stat
import tempfile
import unicodedata
from pathlib import Path

from .codec import (
    MAX_FILE, _encrypt_prepared_file, _prepare_snapshot, decrypt_file, new_key, password_matches,
)
from .model import (
    AuthenticationError, ConcurrentModificationError, DurabilityUncertainError, InvalidVaultError,
    VaultSnapshot,
)


def _canonical(path) -> Path:
    """Expande e valida o caminho do cofre contra symlinks e pais inseguros."""
    target = Path(path).expanduser().absolute()
    cursor = target
    while cursor != cursor.parent:
        if cursor.is_symlink():
            raise ValueError("Caminhos com symlink não são suportados")
        cursor = cursor.parent
    parent_stat = target.parent.stat()
    if not stat.S_ISDIR(parent_stat.st_mode):
        raise ValueError("O diretório do cofre precisa ser uma pasta")
    if parent_stat.st_mode & 0o022 and not parent_stat.st_mode & stat.S_ISVTX:
        raise ValueError("Diretórios graváveis por terceiros não são suportados")
    if target.exists() and target.stat().st_uid != os.getuid() and parent_stat.st_mode & stat.S_ISVTX:
        raise ValueError("Cofres de outro usuário não são suportados")
    return target.resolve(strict=False)


def _fingerprint(path: Path) -> bytes:
    """Hasheia arquivo regular dentro do teto CPV1; recusa excesso antes da leitura.

    Limita também a leitura se o arquivo crescer após fstat. Arquivos especiais
    levantam ValueError; tamanho excessivo levanta InvalidVaultError.
    """
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("O cofre precisa ser um arquivo regular")
        _check_hash_capacity(metadata.st_size)
        with os.fdopen(descriptor, "rb") as source:
            descriptor = -1
            total = 0
            while block := source.read(min(1024 * 1024, MAX_FILE - total + 1)):
                total += len(block)
                _check_hash_capacity(total)
                digest.update(block)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    return digest.digest()


def _check_hash_capacity(size: int) -> None:
    """Aplica apenas o teto ao hash; o leitor valida o envelope e o tamanho mínimo."""
    if size > MAX_FILE:
        raise InvalidVaultError("Tamanho de arquivo CPV1 inválido")


def _open_lock_file(directory_fd: int, key: str) -> int:
    """Cria um lock exclusivo ou abre o já publicado, sem seguir symlinks.

    No APFS, duas aberturas simultâneas com O_CREAT podem resultar em ENOENT.
    O_EXCL distingue a criação do caso em que outro escritor chegou primeiro.
    Se a entrada desaparecer, a operação falha antes de publicar uma revisão.
    """
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    try:
        return os.open(key, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory_fd)
    except FileExistsError:
        return os.open(key, flags, dir_fd=directory_fd)


def _lock(path: Path):
    """Adquire lock exclusivo por caminho para serializar escritores cooperantes."""
    lock_dir = Path(tempfile.gettempdir()) / f"caderno-vault-locks-{os.getuid()}"
    try:
        lock_dir.mkdir(mode=0o700)
    except FileExistsError:
        pass
    info = lock_dir.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("Diretório privado de locks inseguro")
    # O diretório mantém identidade após replace; APFS pode tratar nomes
    # canonicamente equivalentes e diferenças de caixa como o mesmo arquivo.
    parent = path.parent.stat()
    name = unicodedata.normalize("NFC", unicodedata.normalize("NFD", path.name).casefold())
    lock_name = f"{parent.st_dev}:{parent.st_ino}:{name}"
    key = hashlib.sha256(os.fsencode(lock_name)).hexdigest()
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(lock_dir, dir_flags)
    try:
        descriptor = _open_lock_file(directory_fd, key)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        except BaseException:
            os.close(descriptor)
            raise
        return descriptor
    finally:
        os.close(directory_fd)


def _write_atomic(path: Path, snapshot: VaultSnapshot, salt: bytes, key: bytes, create: bool):
    """Grava somente ciphertext em temporário e publica o arquivo atomicamente."""
    if create and path.exists():
        raise FileExistsError(path)
    encoded = _prepare_snapshot(snapshot)
    descriptor, temporary = tempfile.mkstemp(prefix=".cpvault-", dir=path.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb", closefd=True) as output:
            descriptor = -1
            _encrypt_prepared_file(output, encoded, salt, key)
        if create:
            os.link(temporary, path, follow_symlinks=False)
            os.unlink(temporary)
        else:
            os.replace(temporary, path)
        _sync_parent(path)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if os.path.exists(temporary):
            os.unlink(temporary)


def _copy_ciphertext_new(source: Path, target: Path, fingerprint: bytes) -> None:
    """Publica uma cópia limitada cujo hash corresponde à revisão verificada."""
    if target.exists():
        raise FileExistsError(target)
    descriptor, temporary = tempfile.mkstemp(prefix=".cpvault-", dir=target.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            descriptor = -1
            _copy_verified_bytes(source, output, fingerprint)
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, target, follow_symlinks=False)
        os.unlink(temporary)
        _sync_parent(target)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if os.path.exists(temporary):
            os.unlink(temporary)


def _copy_verified_bytes(source: Path, output, fingerprint: bytes) -> None:
    """Lê somente arquivo regular limitado e recusa bytes de revisão diferente."""
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(source, flags), "rb") as input_file:
        metadata = os.fstat(input_file.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("A origem precisa ser um arquivo regular")
        _check_hash_capacity(metadata.st_size)
        total = 0
        while block := input_file.read(min(1024 * 1024, MAX_FILE - total + 1)):
            total += len(block)
            _check_hash_capacity(total)
            digest.update(block)
            output.write(block)
    if digest.digest() != fingerprint:
        raise ConcurrentModificationError("A origem mudou durante a cópia")


def _remove_published_copy(path: Path) -> None:
    """Remove uma cópia recém-publicada se a origem mudou durante a operação."""
    path.unlink()
    _sync_parent(path)


def _sync_parent(path: Path):
    """Sincroniza a entrada do diretório ou sinaliza durabilidade incerta."""
    descriptor = -1
    try:
        descriptor = os.open(path.parent, os.O_RDONLY)
        os.fsync(descriptor)
    except OSError as exc:
        raise DurabilityUncertainError("Arquivo substituído; durabilidade após falha de energia incerta") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)


class VaultSession:
    """Sessão desbloqueada; mantém a chave em memória até `close()`."""

    def __init__(self, path: Path, salt: bytes, key: bytes, snapshot: VaultSnapshot, fingerprint=None):
        self._path = path
        self._salt = salt
        self._key = key
        self._snapshot = snapshot
        self._fingerprint = fingerprint if fingerprint is not None else _fingerprint(path)
        self._closed = False

    def _ensure_open(self):
        """Impede operações após o encerramento explícito da sessão."""
        if self._closed:
            raise RuntimeError("Sessão fechada")

    @property
    def snapshot(self) -> VaultSnapshot:
        """Retorna o snapshot atual; falha se a sessão estiver fechada."""
        self._ensure_open()
        return self._snapshot

    @property
    def path(self) -> Path:
        """Retorna o caminho do arquivo associado à sessão desbloqueada."""
        self._ensure_open()
        return self._path

    def save(self, snapshot: VaultSnapshot) -> None:
        """Persiste o snapshot com a chave atual, rejeitando revisões obsoletas."""
        self._store(snapshot, self._salt, self._key)

    def change_password(self, current_password: str, new_password: str) -> None:
        """Confere a senha atual e recriptografa com salt e chave novos.

        Senha atual errada levanta AuthenticationError e senha nova inválida, ValueError,
        ambas antes de gravar. A conferência fica aqui para valer mesmo com a sessão já
        desbloqueada. Cópias anteriores do arquivo continuam abrindo com a senha antiga.
        """
        self._ensure_open()
        if not password_matches(current_password, self._salt, self._key):
            raise AuthenticationError("Senha atual incorreta")
        salt, key = new_key(new_password)
        self._store(self._snapshot, salt, key)

    def export_backup(self, destination) -> Path:
        """Exporta uma cópia CPV1 idêntica sem sobrescrever arquivos existentes."""
        self._ensure_open()
        target = _canonical(destination)
        if target == self._path:
            raise ValueError("O backup precisa ter um caminho diferente do cofre")
        descriptor = _lock(self._path)
        try:
            if _fingerprint(self._path) != self._fingerprint:
                raise ConcurrentModificationError("O cofre foi alterado por outra sessão")
            _copy_ciphertext_new(self._path, target, self._fingerprint)
            if _fingerprint(self._path) != self._fingerprint:
                _remove_published_copy(target)
                raise ConcurrentModificationError("O cofre mudou durante a cópia de segurança")
            return target
        finally:
            os.close(descriptor)

    def _store(self, snapshot: VaultSnapshot, salt: bytes, key: bytes):
        """Serializa gravações, verifica concorrência e mantém estado pós-falha coerente."""
        self._ensure_open()
        descriptor = _lock(self._path)
        try:
            if _fingerprint(self._path) != self._fingerprint:
                raise ConcurrentModificationError("O cofre foi alterado por outra sessão")
            _write_atomic(self._path, snapshot, salt, key, create=False)
            self._snapshot = snapshot
            self._salt = salt
            self._key = key
            self._fingerprint = _fingerprint(self._path)
        except DurabilityUncertainError:
            self._snapshot = snapshot
            self._salt = salt
            self._key = key
            self._fingerprint = _fingerprint(self._path)
            raise
        finally:
            os.close(descriptor)

    def close(self):
        """Remove referências internas a snapshot, salt e chave da sessão."""
        self._salt = None
        self._key = None
        self._snapshot = None
        self._closed = True


def create_vault(path, password: str, snapshot: VaultSnapshot) -> VaultSession:
    """Cria um cofre novo sem sobrescrever destino e retorna sessão desbloqueada."""
    target = _canonical(path)
    if not target.parent.is_dir():
        raise FileNotFoundError(target.parent)
    if target.exists():
        raise FileExistsError(target)
    descriptor = _lock(target)
    try:
        salt, key = new_key(password)
        _write_atomic(target, snapshot, salt, key, create=True)
        fingerprint = _fingerprint(target)
        return VaultSession(target, salt, key, snapshot, fingerprint)
    finally:
        os.close(descriptor)


def open_vault(path, password: str) -> VaultSession:
    """Autentica e carrega um cofre inteiro antes de retornar uma sessão."""
    target = _canonical(path)
    descriptor = _lock(target)
    try:
        original_fingerprint = _fingerprint(target)
        snapshot, key, salt = decrypt_file(str(target), password)
        fingerprint = _fingerprint(target)
        if fingerprint != original_fingerprint:
            raise ConcurrentModificationError("O cofre foi alterado durante a abertura")
        return VaultSession(target, salt, key, snapshot, fingerprint)
    finally:
        os.close(descriptor)


def restore_backup(source, destination, password: str) -> VaultSession:
    """Valida um backup e restaura os bytes CPV1 para um arquivo novo."""
    backup = _canonical(source)
    target = _canonical(destination)
    if backup == target:
        raise ValueError("O destino da restauração precisa ser um arquivo novo")
    descriptor = _lock(backup)
    try:
        original_fingerprint = _fingerprint(backup)
        snapshot, key, salt = decrypt_file(str(backup), password)
        if _fingerprint(backup) != original_fingerprint:
            raise ConcurrentModificationError("O backup mudou durante a validação")
        _copy_ciphertext_new(backup, target, original_fingerprint)
        if _fingerprint(backup) != original_fingerprint:
            _remove_published_copy(target)
            raise ConcurrentModificationError("O backup mudou durante a restauração")
        return VaultSession(target, salt, key, snapshot, original_fingerprint)
    finally:
        os.close(descriptor)
