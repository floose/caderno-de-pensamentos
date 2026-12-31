from io import BytesIO
from pathlib import Path
import os

import pytest
from PIL import Image

from caderno.image_attachments import (
    MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS, load_clipboard_image, load_image_attachment,
    preview_for_bytes, rename_image_attachment, thumbnail_for_bytes,
)
from caderno.vault import VaultAttachment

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


def test_rename_preserves_format_identity_bytes_and_original_extension():
    original = VaultAttachment("synthetic-id", "foto.PNG", "image/png", FIXTURE.read_bytes())

    renamed = rename_image_attachment(original, "campo.png")

    assert renamed.name == "campo.PNG"
    assert renamed.id == original.id
    assert renamed.media_type == original.media_type
    assert renamed.data == original.data


@pytest.mark.parametrize("name", ["", "   ", ".png", "../campo.png", "campo\\foto.png", "campo.jpg"])
def test_rename_rejects_empty_path_and_wrong_format_suffix(name):
    original = VaultAttachment("synthetic-id", "foto.png", "image/png", FIXTURE.read_bytes())

    with pytest.raises(ValueError):
        rename_image_attachment(original, name)


def test_rename_rejects_names_over_255_characters():
    original = VaultAttachment("synthetic-id", "foto.png", "image/png", FIXTURE.read_bytes())

    with pytest.raises(ValueError):
        rename_image_attachment(original, "x" * 252 + ".png")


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


def test_preview_preserves_detail_after_source_removed_and_only_downscales(tmp_path):
    source = tmp_path / "synthetic.png"
    stripes = Image.new("L", (640, 320))
    stripes.putdata([0, 255] * (640 * 320 // 2))
    stripes.save(source)
    loaded = load_image_attachment(source)
    source.unlink()

    assert loaded.thumbnail.size == (256, 128)
    with preview_for_bytes(loaded.attachment.data, (800, 600)) as preview:
        assert preview.size == (640, 320)
        assert preview.getpixel((320, 160)) == (0, 0, 0, 255)
        assert preview.getpixel((321, 160)) == (255, 255, 255, 255)
    with preview_for_bytes(loaded.attachment.data, (320, 120)) as smaller:
        assert smaller.size == (240, 120)
    assert not list(tmp_path.iterdir())


def test_preview_honors_exif_orientation_and_first_gif_frame():
    jpeg = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (240, 120)).save(jpeg, "JPEG", exif=exif)
    with preview_for_bytes(jpeg.getvalue(), (400, 400)) as preview:
        assert preview.size == (120, 240)

    gif = BytesIO()
    first = Image.new("RGB", (4, 4), "red")
    first.save(gif, "GIF", save_all=True, append_images=[Image.new("RGB", (4, 4), "blue")])
    with preview_for_bytes(gif.getvalue(), (400, 400)) as preview:
        assert preview.getpixel((1, 1)) == (255, 0, 0, 255)


def test_preview_rejects_invalid_bytes_and_oversized_input():
    for data in (b"invalid", FIXTURE.read_bytes() + bytes(MAX_IMAGE_BYTES)):
        with pytest.raises(ValueError):
            preview_for_bytes(data, (800, 600))


@pytest.mark.parametrize("format_name", ["PNG", "TIFF"])
def test_clipboard_image_is_bounded_and_normalized_to_png(format_name):
    source = BytesIO()
    Image.new("RGB", (40, 20), "#55aa77").save(source, format=format_name)

    loaded = load_clipboard_image(source.getvalue())

    assert loaded.attachment.name == "imagem-colada.png"
    assert loaded.attachment.media_type == "image/png"
    assert loaded.attachment.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert loaded.thumbnail.size == (40, 20)


def test_clipboard_image_checks_encoded_size_and_dimensions_before_decode():
    with pytest.raises(ValueError, match="grande demais"):
        load_clipboard_image(b"x" * (MAX_IMAGE_BYTES + 1))

    oversized_dimensions = BytesIO()
    Image.new("RGB", (MAX_IMAGE_PIXELS + 1, 1)).save(oversized_dimensions, format="PNG")
    with pytest.raises(ValueError, match="Dimensões"):
        load_clipboard_image(oversized_dimensions.getvalue())
