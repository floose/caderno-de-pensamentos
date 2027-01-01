"""Garante que a build não volte a empacotar a libsodium lenta sem aviso."""

import importlib.metadata
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

SPEC = importlib.util.spec_from_file_location(
    "build_manifest", Path(__file__).resolve().parents[1] / "scripts/build_manifest.py")
MANIFEST = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MANIFEST)


@pytest.mark.parametrize("tag, accepted", [
    ("cp313-cp313-macosx_14_0_arm64", True),
    ("cp38-abi3-macosx_10_10_universal2", False),
])
def test_manifest_accepts_only_optimized_pynacl(tmp_path, monkeypatch, tag, accepted):
    (tmp_path / "nacl").mkdir()
    (tmp_path / "nacl/_sodium.abi3.so").write_bytes(b"binario sintetico")
    package = SimpleNamespace(read_text=lambda _: f"Wheel-Version: 1.0\nTag: {tag}\n",
                              locate_file=lambda name: tmp_path / name)
    monkeypatch.setattr(importlib.metadata, "distribution", lambda _: package)
    if accepted:
        assert MANIFEST.native_sodium()["wheel_tag"] == tag
    else:
        with pytest.raises(ValueError, match="build_pynacl.command"):
            MANIFEST.native_sodium()
