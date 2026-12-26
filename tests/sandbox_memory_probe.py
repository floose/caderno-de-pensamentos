"""Ensaio prolongado da GUI e CPV1, executado em um bundle de teste sandboxed."""

import ctypes
import gc
from io import BytesIO
import json
import os
from pathlib import Path
import resource
import struct
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
import tracemalloc

from PIL import Image

from capacity_scenario import PASSWORD, text_snapshot
from caderno import ui
from caderno.vault import VaultAttachment, VaultSnapshot, create_vault, open_vault

BUNDLE_ID = "org.caderno.memory-probe"


def resident_bytes():
    """Obtém o RSS atual do próprio processo via proc_pidinfo no macOS."""
    function = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pidinfo
    function.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
    function.restype = ctypes.c_int
    buffer = ctypes.create_string_buffer(96)  # struct proc_taskinfo
    if function(os.getpid(), 4, 0, buffer, len(buffer)) != len(buffer):
        raise OSError("proc_pidinfo não retornou o RSS do processo")
    return struct.unpack_from("=Q", buffer.raw, 8)[0]


def synthetic_snapshot(size):
    """Produz texto e uma imagem pequena, com margem para editar e salvar."""
    base = text_snapshot(size * 1_000_000 - 4096)
    document = base.document
    entry = document["entries"][-1]
    with BytesIO() as data:
        Image.new("RGB", (8, 8), "green").save(data, format="PNG")
        image = VaultAttachment("synthetic-image", "synthetic.png", "image/png", data.getvalue())
    entry["attachments"].append(image.id)
    document["attachments"].append({
        "id": image.id, "entry_id": entry["id"], "filename": image.name, "media_type": image.media_type,
    })
    return VaultSnapshot(document, (image,))


def prepare_vaults(profile, sizes):
    """Cria os cofres sintéticos requeridos e fecha as sessões de preparação."""
    paths = {}
    for size in sorted(set(sizes)):
        path = profile / f"synthetic-{size}.cpv"
        create_vault(path, PASSWORD, synthetic_snapshot(size)).close()
        paths[size] = path
    return paths


def sample(cycle, size, root):
    """Mede memória após coleta, sem incluir texto ou caminhos no relatório."""
    gc.collect()
    return {
        "cycle": cycle, "size_mb": size,
        "rss": resident_bytes(), "python_current": tracemalloc.get_traced_memory()[0],
        "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "images": len(root.image_names()),
        "commands": len(root.tk.splitlist(root.tk.call("info", "commands"))),
    }


def compare_allocations(before):
    """Relata variação por módulo após o aquecimento, sem caminhos absolutos."""
    snapshot = tracemalloc.take_snapshot()
    changes = []
    for item in snapshot.compare_to(before, "lineno")[:10]:
        frame = item.traceback[0]
        changes.append({
            "module": Path(frame.filename).name, "line": frame.lineno,
            "bytes": item.size_diff, "blocks": item.count_diff,
        })
    print(json.dumps({"allocation_delta_20_to_100": changes}), flush=True)


def exercise_cycle(app, path):
    """Abre, edita, visualiza, salva e fecha a base usando widgets Tk reais."""
    app._activate(open_vault(path, PASSWORD))
    app.root.update()
    assert app.active_entry_id == "capacity-active"
    assert app.attachment_photo_refs
    app.toggle_body_preview()
    app.toggle_body_preview()
    app.body_editor.insert("end-1c", "a")
    assert app.save_entry()
    assert app.close_vault()
    app.root.update()
    assert app.session is None and not app.attachment_photo_refs


def run(profile, diagnostic=False):
    """Executa 100 ciclos ou interrompe para medição nativa em quatro pontos estáveis."""
    os.environ["CADERNO_CONFIG_DIR"] = str(profile)
    os.environ["CADERNO_UI_TEST_PROFILE"] = str(profile)
    sizes = [1] * 20 if diagnostic else ([1, 10, 50, 100] + [1, 1, 1, 10] * 4) * 5
    paths = prepare_vaults(profile, sizes)
    root = tk.Tk()
    root.withdraw()
    app = ui.CadernoApp(root)
    tracemalloc.start(1)
    started = time.monotonic()
    try:
        for cycle, size in enumerate([0, *sizes]):
            if cycle:
                exercise_cycle(app, paths[size])
            print(json.dumps(sample(cycle, size, root)), flush=True)
            if diagnostic and cycle in (0, 1, 10, 20):
                time.sleep(10)
            elif cycle == 20:
                baseline = tracemalloc.take_snapshot()
            elif cycle == 100:
                compare_allocations(baseline)
    finally:
        if app.session is not None:
            app.session.close()
        root.destroy()
        tracemalloc.stop()
    print(json.dumps({"status": "PASS", "seconds": time.monotonic() - started}), flush=True)


if __name__ == "__main__":
    home = Path.home()
    if home.parts[-4:] != ("Library", "Containers", BUNDLE_ID, "Data"):
        raise SystemExit("Container exclusivo de teste requerido")
    with TemporaryDirectory(prefix="caderno-memory-", dir=home) as directory:
        run(Path(directory), diagnostic=sys.argv[1:] == ["--diagnostico"])
