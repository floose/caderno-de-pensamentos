"""Exercita a GUI/CPV1 empacotados em um container de teste do App Sandbox."""

import errno
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from package_ui_smoke import _run_ui_flow

BUNDLE_ID = "org.caderno.sandbox-probe"


def container_home():
    """Exige que o home do processo seja o container exclusivo da prova."""
    home = Path.home()
    if home.parts[-4:] != ("Library", "Containers", BUNDLE_ID, "Data"):
        raise RuntimeError("Home do processo fora do container esperado")
    if not home.is_dir():
        raise RuntimeError("Container de teste ausente")
    return home


def verify_write_denied(target):
    """Verifica recusa de abertura para escrita, sem truncar ou tocar nos bytes."""
    try:
        descriptor = os.open(target, os.O_WRONLY)
    except OSError as error:
        if error.errno not in (errno.EPERM, errno.EACCES):
            raise
        print(f"PASS: abertura externa para escrita recusada, errno={error.errno}", flush=True)
    else:
        os.close(descriptor)
        raise AssertionError("Abertura externa para escrita permitida")


def main():
    """Roda apenas com alvo sintético fornecido pelo executor externo."""
    if len(sys.argv) != 2 or Path(sys.argv[1]).name != "sandbox-synthetic-target.txt":
        raise SystemExit("Informe o alvo sintético da prova")
    home = container_home()
    print("PASS: home do container exclusivo", flush=True)
    verify_write_denied(Path(sys.argv[1]))
    with TemporaryDirectory(prefix="caderno-probe-", dir=home) as directory:
        profile = Path(directory)
        os.environ["CADERNO_PACKAGE_UI_SMOKE_RESULT"] = str(profile / "result.txt")
        try:
            _run_ui_flow(profile)
        finally:
            progress = profile / "result-progress.txt"
            if progress.exists():
                print(progress.read_text(), flush=True)
    print("PASS: GUI Tk, Pillow e CPV1 no container", flush=True)


if __name__ == "__main__":
    main()
