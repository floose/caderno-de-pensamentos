"""Leitura limitada e validação de imagens anexadas pelo usuário."""

from __future__ import annotations

from dataclasses import dataclass
import io
import os
from pathlib import Path
import stat
import warnings
from uuid import uuid4

from PIL import Image, ImageOps

from .vault import VaultAttachment

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_DIMENSION = 8_000
MAX_IMAGE_PIXELS = 12_000_000
THUMBNAIL_SIZE = (256, 256)
SUPPORTED_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif", "WEBP": "image/webp"}


@dataclass(frozen=True)
class LoadedImageAttachment:
    """Anexo validado e miniatura em memória, sem caminho de origem."""

    attachment: VaultAttachment
    thumbnail: Image.Image


def load_image_attachment(path: Path) -> LoadedImageAttachment:
    """Lê uma imagem raster regular dentro dos limites e deriva MIME do decoder.

    Recusa symlinks, arquivos especiais, conteúdo acima de 8 MiB, formatos
    desconhecidos/corrompidos e dimensões que excedam os limites locais.
    Nunca persiste caminho; erros são reportados como ValueError genérico.
    """
    try:
        data, name = _read_regular_file(path)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                media_type, image = _decode_image(source)
        attachment = VaultAttachment(str(uuid4()), name, media_type, data)
        return LoadedImageAttachment(attachment, image.copy())
    except (OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Não foi possível validar a imagem selecionada") from exc


def thumbnail_for_bytes(data: bytes) -> Image.Image:
    """Decodifica bytes armazenados para exibição local, sem gravar cache."""
    return preview_for_bytes(data, THUMBNAIL_SIZE)


def preview_for_bytes(data: bytes, max_size: tuple[int, int]) -> Image.Image:
    """Retorna o primeiro quadro orientado em memória, sem ampliar nem alterar a origem.

    O tamanho em pixels limita a visualização. Bytes inválidos ou acima dos
    limites do anexo geram ValueError antes de qualquer exibição.
    """
    if len(data) > MAX_IMAGE_BYTES or min(max_size) < 1:
        raise ValueError("Imagem ou tamanho de visualização inválido")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                _, image = _decode_image(source, max_size)
                return image
    except (OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Imagem armazenada inválida") from exc


def _decode_image(source: Image.Image, max_size=THUMBNAIL_SIZE) -> tuple[str, Image.Image]:
    """Valida formato e dimensões antes de decodificar e ajusta o quadro à área disponível."""
    media_type = SUPPORTED_FORMATS.get(source.format)
    if media_type is None:
        raise ValueError("Formato de imagem não suportado")
    _validate_dimensions(*source.size)
    source.seek(0)
    source.load()
    image = ImageOps.exif_transpose(source).convert("RGBA")
    image.thumbnail(max_size, Image.Resampling.LANCZOS)
    return media_type, image


def _read_regular_file(path: Path) -> tuple[bytes, str]:
    """Lê no máximo limite+1 bytes de um arquivo regular sem seguir symlinks."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_IMAGE_BYTES:
            raise ValueError("Arquivo inválido ou grande demais")
        chunks = bytearray()
        while len(chunks) <= MAX_IMAGE_BYTES:
            block = os.read(descriptor, min(65536, MAX_IMAGE_BYTES + 1 - len(chunks)))
            if not block:
                break
            chunks.extend(block)
        if len(chunks) > MAX_IMAGE_BYTES:
            raise ValueError("Arquivo grande demais")
        return bytes(chunks), Path(path).name
    finally:
        os.close(descriptor)


def _validate_dimensions(width: int, height: int) -> None:
    """Impõe limites antes de decodificar pixels comprimidos."""
    if (width < 1 or height < 1 or width > MAX_IMAGE_DIMENSION
            or height > MAX_IMAGE_DIMENSION or width * height > MAX_IMAGE_PIXELS):
        raise ValueError("Dimensões de imagem excedem o limite")
