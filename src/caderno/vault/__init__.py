"""Offline encrypted vault API (CPV1)."""

from .api import VaultSession, create_vault, open_vault, restore_backup
from .model import (
    AuthenticationError, CapacityExceededError, DurabilityUncertainError, VaultAttachment, VaultSnapshot,
)

__all__ = [
    "AuthenticationError", "CapacityExceededError", "DurabilityUncertainError", "VaultAttachment",
    "VaultSession", "VaultSnapshot",
    "create_vault", "open_vault", "restore_backup",
]
