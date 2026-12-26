"""Identifica a fonte exata e as dependências usadas numa build local."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess


def build_manifest(root):
    """Retorna hashes de caminhos relativos, commit e pins; não registra caminhos pessoais."""
    files = [root / "requirements.txt", root / "testar_ui.command"]
    files += [path for folder in ("src", "scripts") for path in (root / folder).rglob("*")
              if path.suffix in {".py", ".command", ".png", ".entitlements"}]
    hashes = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(files)}
    packages = {}
    for line in (root / "requirements.txt").read_text().splitlines():
        if "==" in line and not line.startswith("#"):
            name, expected = line.split("==", 1)
            actual = importlib.metadata.version(name)
            if actual != expected:
                raise ValueError(f"Dependência diverge do pin: {name}")
            packages[name] = actual
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    identity = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return {"source_id": identity, "git_commit": commit, "source_hashes": hashes, "packages": packages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    manifest = build_manifest(Path(__file__).resolve().parents[1])
    if args.verify:
        assert json.loads(args.output.read_text()) == manifest, "A fonte mudou durante a build"
    else:
        args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Fonte identificada: {manifest['source_id']}")


if __name__ == "__main__":
    main()
