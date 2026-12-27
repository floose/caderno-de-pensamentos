import pytest

from caderno import clipboard_images
from caderno.image_attachments import MAX_IMAGE_BYTES


class FakeData:
    def __init__(self, value):
        self.value = value
        self.copied = False

    def length(self):
        return len(self.value)

    def __bytes__(self):
        self.copied = True
        return self.value


class FakePasteboard:
    def __init__(self, types, data):
        self.available_types = types
        self.data = data
        self.requests = []

    def types(self):
        return self.available_types

    def dataForType_(self, image_type):
        self.requests.append(image_type)
        return self.data.get(image_type)


def test_pasteboard_prefers_png_and_copies_only_supported_image_data():
    png = FakeData(b"png-data")
    tiff = FakeData(b"tiff-data")
    pasteboard = FakePasteboard(("public.png", "public.tiff"), {
        "public.png": png, "public.tiff": tiff,
    })

    result = clipboard_images._read_pasteboard_data(
        pasteboard, ("public.png", "public.tiff"),
    )

    assert result == b"png-data"
    assert pasteboard.requests == ["public.png"]
    assert png.copied and not tiff.copied


def test_pasteboard_returns_none_when_clipboard_has_no_raster_image():
    pasteboard = FakePasteboard(("public.utf8-plain-text",), {})

    assert clipboard_images._read_pasteboard_data(
        pasteboard, ("public.png", "public.tiff"),
    ) is None
    assert pasteboard.requests == []


def test_pasteboard_rejects_oversized_data_before_copying_it():
    image = FakeData(b"x" * (MAX_IMAGE_BYTES + 1))
    pasteboard = FakePasteboard(("public.png",), {"public.png": image})

    with pytest.raises(ValueError, match="limite"):
        clipboard_images._read_pasteboard_data(pasteboard, ("public.png",))
    assert not image.copied


def test_system_clipboard_reader_is_macos_only(monkeypatch):
    monkeypatch.setattr(clipboard_images.sys, "platform", "linux")

    with pytest.raises(NotImplementedError):
        clipboard_images.read_clipboard_image_data()
