"""Executa a prova assinada em um alvo sintético, com prazo e controles externos."""

import argparse
import os
from pathlib import Path
import plistlib
import stat
import subprocess
from tempfile import TemporaryDirectory


def verify_signature(bundle, mvp=False):
    """Exige assinatura válida e os entitlements previstos para a prova."""
    subprocess.run(["codesign", "--verify", "--deep", "--strict", bundle], check=True)
    entitlements = subprocess.check_output(
        ["codesign", "-d", "--entitlements", ":-", bundle],
        stderr=subprocess.DEVNULL,
    )
    expected = {"com.apple.security.app-sandbox": True}
    if mvp:
        expected["com.apple.security.files.user-selected.read-write"] = True
    if plistlib.loads(entitlements) != expected:
        raise RuntimeError("Entitlements inesperados")


def main():
    """Executa sem privilégios administrativos e encerra o processo em timeout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mvp", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    build = Path(os.environ.get(
        "CADERNO_SANDBOX_BUILD_DIR", root / "build/macos-arm64/sandbox-probe"
    )).resolve()
    bundle = build / "dist/CadernoSandboxProbe.app"
    verify_signature(bundle, args.mvp)
    if os.geteuid() == 0:
        raise RuntimeError("Execute como usuário comum")
    with TemporaryDirectory(prefix="sandbox-external-", dir=build) as directory:
        target = Path(directory) / "sandbox-synthetic-target.txt"
        content = b"Alvo sintetico do App Sandbox"
        target.write_bytes(content)
        target.chmod(0o600)
        # Controle: o mesmo usuário possui autorização POSIX para escrever.
        with target.open("ab"):
            pass
        attributes = subprocess.check_output(["/usr/bin/xattr", target])
        executable = bundle / "Contents/MacOS/CadernoSandboxProbe"
        try:
            subprocess.run([executable, target], check=True, timeout=180)
        finally:
            if (target.read_bytes() != content or stat.S_IMODE(target.stat().st_mode) != 0o600
                    or subprocess.check_output(["/usr/bin/xattr", target]) != attributes
                    or len(list(Path(directory).iterdir())) != 1):
                raise AssertionError("Integridade do alvo externo violada")
        print("PASS: alvo externo preservado (conteúdo e permissões)", flush=True)


if __name__ == "__main__":
    main()
