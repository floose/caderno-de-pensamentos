"""Cruza cofres entre o app em Python e o cofre em Swift, só com dados sintéticos.

Uso, na raiz do projeto:
    .venv/bin/python prototipo-swift/scripts/verificar_compatibilidade.py

Recria cofres com cada revisão histórica do código de cofre guardada no Git e exige
que o Swift leia todos com conteúdo idêntico. Depois confere o sentido inverso.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "prototipo-swift"
FIXTURES = ROOT / "tests/fixtures"
PASSWORD = unicodedata.normalize("NFC", "sênha sintética")
sys.path.insert(0, str(ROOT / "src"))

from caderno.vault import api  # noqa: E402
from caderno.vault.model import VaultAttachment, VaultSnapshot  # noqa: E402

HISTORIC = """
import json, sys
from pathlib import Path
from caderno.vault.api import create_vault
from caderno.vault.model import VaultAttachment, VaultSnapshot
document = json.loads(Path(sys.argv[2]).read_text())
pixel = Path(sys.argv[3]).read_bytes()
items = [VaultAttachment(a["id"], a["filename"], a["media_type"], pixel) for a in document["attachments"]]
create_vault(Path(sys.argv[1]), sys.stdin.read(), VaultSnapshot(document, items)).close()
"""


def bridge(command: str, *paths: Path, passwords=(PASSWORD,)) -> tuple[bool, str]:
    """Roda a ferramenta Swift; devolve sucesso e saída."""
    done = subprocess.run(
        [PACKAGE / ".build/release/CofrePonte", command, *paths],
        input="\n".join(passwords), capture_output=True, text=True, check=False,
    )
    return done.returncode == 0, done.stdout


def describe(snapshot: VaultSnapshot) -> dict:
    document = snapshot.document
    del document["schema_version"]
    document["binaries"] = [
        [item.id, item.name, item.media_type, hashlib.sha256(item.data).hexdigest()]
        for item in snapshot.attachments
    ]
    return document


def example() -> VaultSnapshot:
    document = json.loads((FIXTURES / "cofre_exemplo.json").read_text())
    pixel = (FIXTURES / "pixel.png").read_bytes()
    return VaultSnapshot(document, [
        VaultAttachment(item["id"], item["filename"], item["media_type"], pixel)
        for item in document["attachments"]
    ])


def synthetic(images: int, image_size: int, body: str = "texto") -> VaultSnapshot:
    """Documento com muitas imagens, acentos combinados, emoji e escapes de JSON."""
    date = "2026-01-02T03:04:05Z"
    ids = [f"img-{number}" for number in range(images)]
    entry = {
        "id": "nota", "title": "Ação e\u0301 \U0001f469\u200d\U0001f4bb", "body_markdown": body,
        "collection_id": "c", "tags": ["é", "e\u0301"], "created_at": date, "updated_at": "2026-01-02T03:04:05.678+00:00",
        "published_at": date, "favorite": True, "attachments": ids,
    }
    document = {
        "schema_version": 1, "collections": [{"id": "c", "name": 'aspas " barra \\ / tab\t'}],
        "attachments": [{"id": i, "entry_id": "nota", "filename": f"{i}.png", "media_type": "image/png"} for i in ids],
        "entries": [entry],
    }
    data = [VaultAttachment(i, f"{i}.png", "image/png", os.urandom(image_size)) for i in ids]
    return VaultSnapshot(document, data)


class Report:
    def __init__(self):
        self.failures = 0

    def check(self, label: str, passed: bool):
        self.failures += not passed
        print(f"{'OK   ' if passed else 'FALHA'} {label}", flush=True)


def check_reading(report: Report, label: str, path: Path, expected: VaultSnapshot, password: str):
    passed, output = bridge("ler", path, passwords=(password,))
    report.check(label, passed and json.loads(output) == describe(expected))


def check_history(report: Report, folder: Path):
    """Grava com o código de cada commit que tocou o cofre e lê com o Swift."""
    log = subprocess.run(
        ["git", "log", "--all", "--format=%h", "--", "src/caderno/vault"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()
    commits = [c for c in log if subprocess.run(
        ["git", "cat-file", "-e", f"{c}:src/caderno/vault/api.py"], cwd=ROOT, capture_output=True, check=False,
    ).returncode == 0]
    report.check(f"{len(commits)} revisões históricas encontradas", bool(commits))
    for commit in commits:
        tree = folder / commit
        archive = subprocess.run(["git", "archive", commit, "src"], cwd=ROOT, capture_output=True, check=True)
        tarfile.open(fileobj=io.BytesIO(archive.stdout)).extractall(tree, filter="data")
        path = folder / f"{commit}.cpv"
        made = subprocess.run(
            [sys.executable, "-c", HISTORIC, path, FIXTURES / "cofre_exemplo.json", FIXTURES / "pixel.png"],
            input=PASSWORD, text=True, env={**os.environ, "PYTHONPATH": str(tree / "src")},
            capture_output=True, check=False,
        )
        if made.returncode:
            report.check(f"revisão {commit}: não foi possível gerar o cofre", False)
            continue
        check_reading(report, f"Swift lê cofre da revisão {commit}", path, example(),
                      unicodedata.normalize("NFD", PASSWORD))


def check_round_trip(report: Report, folder: Path, label: str, snapshot: VaultSnapshot):
    """Python grava, Swift lê e regrava, Python confere."""
    original, copy = folder / f"{label}.cpv", folder / f"{label}-swift.cpv"
    api.create_vault(original, PASSWORD, snapshot).close()
    check_reading(report, f"{label}: Swift lê o do Python", original, snapshot, PASSWORD)
    created, _ = bridge("recriar", original, copy)
    report.check(f"{label}: Python lê o criado pelo Swift",
                 created and describe(api.open_vault(copy, PASSWORD).snapshot) == describe(snapshot))
    saved, _ = bridge("salvar", original)
    report.check(f"{label}: Python lê o salvo pelo Swift",
                 saved and describe(api.open_vault(original, PASSWORD).snapshot) == describe(snapshot))


def check_manifest_bytes(report: Report, folder: Path):
    """O JSON precisa ser idêntico byte a byte, pois define a contagem dos limites."""
    snapshot = synthetic(3, 10, "".join(map(chr, range(1, 300))) + "\U0001f469")
    path, copy = folder / "json.cpv", folder / "json-swift.cpv"
    api.create_vault(path, PASSWORD, snapshot).close()
    passed, _ = bridge("recriar", path, copy)
    report.check("arquivo criado pelo Swift tem o mesmo tamanho", passed and path.stat().st_size == copy.stat().st_size)


def check_operations(report: Report, folder: Path):
    path, backup, restored = (folder / name for name in ("op.cpv", "op-backup.cpv", "op-restaurado.cpv"))
    api.create_vault(path, PASSWORD, example()).close()
    report.check("backup do Swift é idêntico", bridge("backup", path, backup)[0]
                 and backup.read_bytes() == path.read_bytes())
    report.check("backup não sobrescreve", "fileExists" in bridge("backup", path, backup)[1])
    report.check("restauração do Swift abre no Python", bridge("restaurar", backup, restored)[0]
                 and describe(api.open_vault(restored, PASSWORD).snapshot) == describe(example()))
    changed, _ = bridge("trocar", path, passwords=(PASSWORD, "outra sênha"))
    report.check("troca de senha do Swift vale no Python", changed
                 and describe(api.open_vault(path, "outra sênha").snapshot) == describe(example()))
    report.check("senha antiga deixa de abrir", "authentication" in bridge("ler", path)[1])


def check_damage(report: Report, folder: Path):
    """Nenhum byte alterado, removido ou acrescentado pode passar."""
    data = (FIXTURES / "cofre_referencia.cpv").read_bytes()
    path = folder / "dano.cpv"
    variants = {f"byte {position} alterado": data[:position] + bytes([data[position] ^ 1]) + data[position + 1:]
                for position in (0, 8, 15, 20, 30, 50, 65, 68, 80, len(data) // 2, len(data) - 1)}
    variants |= {"truncado": data[:-1], "sem marca final": data[:-21], "byte a mais": data + b"\0", "vazio": b""}
    for label, damaged in variants.items():
        path.write_bytes(damaged)
        passed, output = bridge("ler", path, passwords=("sênha de referência",))
        report.check(f"recusa {label}", not passed and ("authentication" in output or "invalidVault" in output))


def main() -> int:
    subprocess.run(["swift", "build", "-c", "release", "--product", "CofrePonte"], cwd=PACKAGE, check=True)
    report = Report()
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name).resolve()
        reference = folder / "referencia.cpv"
        reference.write_bytes((FIXTURES / "cofre_referencia.cpv").read_bytes())
        for form in ("NFC", "NFD"):
            check_reading(report, f"Swift lê o cofre de referência da 1.4.3 ({form})", reference, example(),
                          unicodedata.normalize(form, "sênha de referência"))
        check_history(report, folder)
        check_round_trip(report, folder, "acentos e escapes", synthetic(2, 70_000, 'a\n\t"\\\u0001\u007f e\u0301 \u2028 fim'))
        check_round_trip(report, folder, "700 imagens", synthetic(700, 2_000))
        check_round_trip(report, folder, "quase 100 MB", synthetic(13, 7_600_000, "é" * 300_000))
        check_manifest_bytes(report, folder)
        check_operations(report, folder)
        check_damage(report, folder)
    print("TUDO COMPATÍVEL" if not report.failures else f"{report.failures} FALHA(S)")
    return bool(report.failures)


if __name__ == "__main__":
    raise SystemExit(main())
