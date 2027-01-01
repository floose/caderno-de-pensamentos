"""Prova que o cofre funciona no App Sandbox com acesso só aos arquivos escolhidos.

Uso, na raiz do projeto, depois de compilar com `swift build -c release`:
    .venv/bin/python prototipo-swift/scripts/provar_sandbox.py

Não abre janelas. Empacota a ferramenta de teste com as permissões do aplicativo e
entrega a ela a permissão que o seletor do sistema concederia a cada arquivo.
"""

from __future__ import annotations

import ctypes
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE.parent / "src"))

from caderno.vault import api  # noqa: E402
from caderno.vault.model import VaultSnapshot  # noqa: E402

PASSWORD = "senha sintética"
SANDBOX = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
SANDBOX.sandbox_extension_issue_file.restype = ctypes.c_char_p
SANDBOX.sandbox_extension_issue_file.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32)


def permission(path: Path) -> str:
    token = SANDBOX.sandbox_extension_issue_file(b"com.apple.app-sandbox.read-write", os.fsencode(path), 0)
    if token is None:
        raise OSError(f"Permissão de teste não emitida para {path.name}")
    return token.decode()


def build_app(folder: Path) -> Path:
    """Monta um pacote mínimo: o App Sandbox exige um identificador."""
    contents = folder / "Prova.app/Contents"
    executable = contents / "MacOS/Prova"
    executable.parent.mkdir(parents=True)
    shutil.copy2(PACKAGE / ".build/release/CofrePonte", executable)
    (contents / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleIdentifier": "org.caderno.pensamentos.swift.prova", "CFBundleExecutable": "Prova",
        "CFBundlePackageType": "APPL", "CFBundleName": "Prova",
    }))
    subprocess.run(
        ["codesign", "--force", "--sign", "-", "--entitlements", PACKAGE / "macos/Caderno.entitlements", contents.parent],
        check=True, capture_output=True,
    )
    return executable


def main() -> int:
    failures = 0
    # Documentos sintéticos fora das áreas temporárias, que o App Sandbox trata à parte.
    with tempfile.TemporaryDirectory() as build, tempfile.TemporaryDirectory(dir=PACKAGE / ".build") as name:
        executable, folder = build_app(Path(build).resolve()), Path(name).resolve()
        base, created, backup = (folder / f"{item}.cpv" for item in ("base", "criada", "backup"))
        document = {"schema_version": 1, "collections": [{"id": "c", "name": "Geral"}], "attachments": [], "entries": []}
        api.create_vault(base, PASSWORD, VaultSnapshot(document)).close()

        def run(label: str, command: str, paths: list[Path], allowed: list[Path], expected=True):
            nonlocal failures
            result = subprocess.run(
                [executable, command, *paths], input=f"{PASSWORD}\n{PASSWORD} nova", text=True, capture_output=True,
                env={**os.environ, "CADERNO_TESTE_PERMISSOES": "\n".join(map(permission, allowed))}, check=False, timeout=30,
            )
            passed = (result.returncode == 0) == expected
            failures += not passed
            print(f"{'OK   ' if passed else 'FALHA'} {label} {'' if passed else result.stdout + result.stderr}")

        run("sem permissão, o arquivo fica inacessível", "ler", [base], [], expected=False)
        run("abre com permissão só no arquivo", "ler", [base], [base])
        run("salva sem acesso à pasta", "salvar", [base], [base])
        run("salva de novo depois da troca do arquivo", "salvar", [base], [base])
        run("cria arquivo novo", "recriar", [base, created], [base, created])
        run("não sobrescreve arquivo existente", "recriar", [base, created], [base, created], expected=False)
        run("exporta backup", "backup", [base, backup], [base, backup])
        run("troca a senha", "trocar", [base], [base])
        api.open_vault(base, f"{PASSWORD} nova").close()
        api.open_vault(created, PASSWORD).close()
        leftovers = sorted(item.name for item in folder.iterdir())
        if leftovers != ["backup.cpv", "base.cpv", "criada.cpv"]:
            failures += 1
            print("FALHA sobraram temporários:", leftovers)
    print("SANDBOX APROVADO" if not failures else f"{failures} FALHA(S)")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
