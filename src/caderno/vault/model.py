"""Immutable in-memory snapshot model for vault contents."""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class VaultAttachment:
    """Anexo imutável armazenado em bytes e associado por ID ao documento."""
    id: str
    name: str
    media_type: str
    data: bytes


@dataclass(frozen=True, slots=True, init=False)
class VaultSnapshot:
    """Cópia imutável do documento JSON e dos anexos de uma revisão do cofre.

    O documento fica como árvore somente leitura. Os textos, imutáveis, são
    compartilhados com as cópias devolvidas, sem duplicar o conteúdo na memória.
    """
    _document: Mapping[str, Any]
    attachments: tuple[VaultAttachment, ...]

    def __init__(self, document: Mapping[str, Any], attachments=()):
        """Copia entradas mutáveis; valores fora do JSON levantam TypeError ou ValueError."""
        frozen_attachments = tuple(_freeze_attachment(item) for item in attachments)
        frozen_document = _freeze(dict(document))
        ids = [a.id for a in frozen_attachments]
        if len(set(ids)) != len(ids):
            raise ValueError("IDs de anexo duplicados")
        object.__setattr__(self, "_document", frozen_document)
        object.__setattr__(self, "attachments", frozen_attachments)

    @property
    def document(self) -> dict[str, Any]:
        """Devolve uma cópia nova para impedir mutação do estado interno."""
        return _thaw(self._document)


def _freeze(value):
    """Copia um valor JSON para estruturas somente leitura, recusando outros tipos."""
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("O documento não aceita números não finitos")
        return value
    if isinstance(value, dict):
        if not all(type(key) is str for key in value):
            raise TypeError("As chaves do documento precisam ser textos")
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    raise TypeError("O documento aceita somente valores JSON")


def _thaw(value):
    """Devolve dicts e listas novos a partir da árvore somente leitura."""
    if isinstance(value, MappingProxyType):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def _freeze_attachment(item) -> VaultAttachment:
    if not isinstance(item, VaultAttachment):
        raise TypeError("Anexos precisam ser VaultAttachment")
    if not all(isinstance(value, str) for value in (item.id, item.name, item.media_type)):
        raise TypeError("ID, nome e MIME type do anexo precisam ser textos")
    if not isinstance(item.data, (bytes, bytearray, memoryview)):
        raise TypeError("Dados do anexo precisam ser bytes ou bytes-like")
    return VaultAttachment(item.id, item.name, item.media_type, bytes(item.data))

class VaultError(Exception):
    """Base exception for vault operations."""


class CapacityExceededError(VaultError, ValueError):
    """Recusa capacidade excedida sem publicar uma gravação.

    ``reason`` identifica o orçamento excedido. ``actual_bytes`` e
    ``limit_bytes`` medem somente esse orçamento; ambos são None para
    ``items``, a quantidade de valores do documento. A mensagem não contém conteúdo ou credenciais.
    """

    def __init__(self, reason: str, *, actual_bytes: int | None = None, limit_bytes: int | None = None):
        messages = {
            "content": "Os textos e imagens do cofre excedem o limite permitido.",
            "structure": "A estrutura do cofre excede o limite permitido.",
            "manifest": "O manifesto do cofre excede o limite permitido.",
            "items": "O cofre excede a quantidade de itens internos permitida.",
            "attachment": "Os anexos excedem os limites permitidos.",
            "plaintext": "O conteúdo serializado do cofre excede o limite permitido.",
            "file": "O arquivo cifrado do cofre excede o limite permitido.",
        }
        if reason not in messages:
            raise ValueError("Motivo de capacidade desconhecido")
        self.reason = reason
        self.actual_bytes = actual_bytes
        self.limit_bytes = limit_bytes
        super().__init__(messages[reason])


class InvalidVaultError(VaultError):
    """O arquivo ou seu conteúdo não corresponde a uma estrutura CPV1 válida."""
    pass


class AuthenticationError(VaultError):
    """Senha incorreta ou dados autenticados ausentes, alterados ou malformados."""
    pass


class ConcurrentModificationError(VaultError):
    """O arquivo mudou desde a abertura e não pode ser sobrescrito por esta sessão."""
    pass


class DurabilityUncertainError(VaultError):
    """A substituição ocorreu, mas a persistência da entrada de diretório é incerta."""
    pass
