from pathlib import Path
import os

import pytest
from PIL import Image

from caderno.image_attachments import (
    MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS, load_image_attachment, thumbnail_for_bytes,
)

FIXTURE = Path(__file__).parent / "fixtures" / "pixel.png"


def test_load_image_attachment_keeps_only_basename_and_uses_detected_type(tmp_path):
    source = tmp_path / "chosen.png"
    source.write_bytes(FIXTURE.read_bytes())

    loaded = load_image_attachment(source)

    assert loaded.attachment.name == "chosen.png"
    assert loaded.attachment.media_type == "image/png"
    assert loaded.attachment.data == FIXTURE.read_bytes()
    assert loaded.thumbnail.size == (1, 1)


def test_rejects_mime_extension_spoof_and_non_image_bytes(tmp_path):
    source = tmp_path / "image.png"
    source.write_text("não é imagem", encoding="utf-8")

    with pytest.raises(ValueError):
        load_image_attachment(source)


def test_rejects_oversized_file_before_reading_contents(tmp_path):
    source = tmp_path / "oversized.png"
    with source.open("wb") as stream:
        stream.truncate(MAX_IMAGE_BYTES + 1)

    with pytest.raises(ValueError):
        load_image_attachment(source)


def test_rejects_symlink_and_fifo_without_following_or_blocking(tmp_path):
    source = tmp_path / "real.png"
    source.write_bytes(FIXTURE.read_bytes())
    alias = tmp_path / "alias.png"
    alias.symlink_to(source)
    fifo = tmp_path / "pipe.png"
    os.mkfifo(fifo)

    with pytest.raises((OSError, ValueError)):
        load_image_attachment(alias)
    with pytest.raises((OSError, ValueError)):
        load_image_attachment(fifo)


def test_rejects_image_dimensions_before_decoding_pixels(tmp_path):
    source = tmp_path / "too-wide.png"
    Image.new("RGB", (8001, 1), "black").save(source, format="PNG")

    with pytest.raises(ValueError):
        load_image_attachment(source)


def test_rejects_pixel_count_above_conservative_decode_limit(tmp_path):
    source = tmp_path / "too-many-pixels.png"
    Image.new("RGB", (4000, MAX_IMAGE_PIXELS // 4000 + 1), "black").save(
        source, format="PNG",
    )

    with pytest.raises(ValueError):
        load_image_attachment(source)


def test_stored_image_thumbnail_is_bounded_and_in_memory():
    thumbnail = thumbnail_for_bytes(FIXTURE.read_bytes())

    assert thumbnail.size == (1, 1)
