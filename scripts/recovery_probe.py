"""Ensaia SIGKILL em gravações CPV1 reais usando apenas conteúdo sintético."""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

from caderno.vault import VaultAttachment, VaultSnapshot, create_vault, open_vault
from caderno.vault import api, codec

PASSWORD = "synthetic-recovery-password"
TEXT_MARKER = "synthetic-recovery-private-body-marker"
IMAGE_MARKER = b"synthetic-recovery-private-image-marker"
STAGES = ("frame", "before-publish", "after-publish")


def synthetic_snapshot(revision):
    """Cria texto e PNG sintéticos com marcadores pesquisáveis, sem arquivos em claro."""
    image = BytesIO()
    Image.new("RGB", (4, 4), "green").save(image, format="PNG")
    attachment = VaultAttachment("image", "synthetic.png", "image/png", image.getvalue() + IMAGE_MARKER)
    document = {
        "schema_version": 1,
        "collections": [{"id": "collection", "name": "Sintética"}],
        "attachments": [{"id": "image", "entry_id": "entry", "filename": "synthetic.png",
                         "media_type": "image/png"}],
        "entries": [{"id": "entry", "title": "Nota sintética", "body_markdown": TEXT_MARKER + revision,
                     "collection_id": "collection", "tags": [], "favorite": False,
                     "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z",
                     "published_at": None, "attachments": ["image"]}],
    }
    return VaultSnapshot(document, (attachment,))


def _kill_worker():
    os.kill(os.getpid(), signal.SIGKILL)


def _install_crash(stage, operation):
    """Interrompe somente o subprocesso, após produzir ciphertext real."""
    if stage == "frame":
        original = codec._write_frame

        def write_frame(output, *args):
            original(output, *args)
            output.flush()
            _kill_worker()

        codec._write_frame = write_frame
    else:
        name = "link" if operation == "create" else "replace"
        original = getattr(api.os, name)

        def publish(*args, **kwargs):
            if stage == "before-publish":
                _kill_worker()
            original(*args, **kwargs)
            _kill_worker()

        setattr(api.os, name, publish)


def _worker(path, operation, stage):
    session = open_vault(path, PASSWORD) if operation == "save" else None
    _install_crash(stage, operation)
    snapshot = synthetic_snapshot("new")
    if session is None:
        create_vault(path, PASSWORD, snapshot)
    else:
        session.save(snapshot)
    raise AssertionError("O checkpoint não interrompeu o subprocesso")


def _assert_private_ciphertext(path):
    raw = path.read_bytes()
    assert raw.startswith(codec.MAGIC)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    for marker in (PASSWORD.encode(), TEXT_MARKER.encode(), IMAGE_MARKER):
        assert marker not in raw


def _exercise_case(directory, operation, stage):
    folder = directory / f"{operation}-{stage}"
    folder.mkdir(mode=0o700)
    path = folder / "synthetic.cpv"
    if operation == "save":
        create_vault(path, PASSWORD, synthetic_snapshot("old")).close()
    previous_bytes = path.read_bytes() if path.exists() else None
    process = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker", str(path),
         "--operation", operation, "--stage", stage],
        capture_output=True, timeout=30,
    )
    assert process.returncode == -signal.SIGKILL, process.stderr.decode(errors="replace")
    published = stage == "after-publish"
    if published or operation == "save":
        expected = synthetic_snapshot("new" if published else "old")
        reopened = open_vault(path, PASSWORD)
        try:
            assert reopened.snapshot == expected
        finally:
            reopened.close()
        _assert_private_ciphertext(path)
    else:
        assert not path.exists()
    if operation == "save" and not published:
        assert path.read_bytes() == previous_bytes
    residues = list(folder.glob(".cpvault-*"))
    for residue in residues:
        _assert_private_ciphertext(residue)
    assert bool(residues) == (not published or operation == "create")
    return {"operation": operation, "stage": stage, "status": "PASS",
            "authenticated_revision": "new" if published else "old" if operation == "save" else "absent",
            "encrypted_private_residues": len(residues)}


def run_probe():
    """Confere publicação, reabertura e resíduos; não simula corte físico de energia."""
    with TemporaryDirectory(prefix="caderno-recovery-") as temporary:
        root = Path(temporary).resolve()
        cases = [_exercise_case(root, operation, stage)
                 for operation in ("create", "save") for stage in STAGES]
    return {"status": "PASS", "cases": cases, "physical_power_loss_tested": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--operation", choices=("create", "save"))
    parser.add_argument("--stage", choices=STAGES)
    args = parser.parse_args()
    if args.worker is not None:
        _worker(args.worker, args.operation, args.stage)
        return
    result = run_probe()
    if args.result:
        args.result.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
