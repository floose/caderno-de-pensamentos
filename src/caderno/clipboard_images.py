"""Leitura sob demanda de representações de imagem do clipboard do macOS."""

from __future__ import annotations

import sys

from .image_attachments import MAX_IMAGE_BYTES


def read_clipboard_image_data() -> bytes | None:
    """Retorna PNG/TIFF do clipboard, sem executar processos ou criar arquivos.

    A leitura acontece somente após ação explícita de colar. Dados acima do
    limite individual de anexo são recusados antes de copiá-los para Python.
    """
    if sys.platform != "darwin":
        raise NotImplementedError("O clipboard de imagem está disponível apenas no macOS")
    from AppKit import NSPasteboard, NSPasteboardTypePNG, NSPasteboardTypeTIFF

    return _read_pasteboard_data(
        NSPasteboard.generalPasteboard(), (NSPasteboardTypePNG, NSPasteboardTypeTIFF),
    )


def _read_pasteboard_data(pasteboard, image_types: tuple[str, ...]) -> bytes | None:
    """Lê o primeiro tipo raster compatível em ordem de preferência e dentro do limite."""
    available = pasteboard.types() or ()
    for image_type in image_types:
        if image_type not in available:
            continue
        data = pasteboard.dataForType_(image_type)
        if data is None:
            continue
        if data.length() > MAX_IMAGE_BYTES:
            raise ValueError("Imagem copiada excede o limite individual")
        return bytes(data)
    return None
