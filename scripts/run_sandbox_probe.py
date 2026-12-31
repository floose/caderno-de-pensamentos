"""Executa a prova assinada em um alvo sintético, com prazo e controles externos."""

import argparse
import json
import os
from pathlib import Path
import plistlib
import stat
import subprocess
import time
from tempfile import TemporaryDirectory

CONTAINER_ID = "org.caderno.sandbox-probe"


def latest_progress(started_at):
    """Retorna os checkpoints recentes do fluxo Tk no container da prova."""
    root = Path.home() / "Library/Containers" / CONTAINER_ID / "Data"
    candidates = list(root.glob("caderno-probe-*/result-progress.txt"))
    candidates.append(root / "sandbox-probe-progress.txt")
    recent = [path for path in candidates if path.is_file()
              and path.stat().st_mtime >= started_at - 5]
    if not recent:
        return "nenhum checkpoint do fluxo Tk encontrado"
    return max(recent, key=lambda path: path.stat().st_mtime).read_text(encoding="utf-8")


def crash_summary(started_at):
    """Resume exceção e frames do relatório recente sem expor o relatório inteiro."""
    folders = (
        Path.home() / "Library/Logs/DiagnosticReports",
        Path("/Library/Logs/DiagnosticReports"),
    )
    reports = [path for folder in folders if folder.is_dir()
               for path in folder.glob("CadernoSandboxProbe*.ips")
               if path.stat().st_mtime >= started_at - 5]
    if not reports:
        return "nenhum relatório .ips recente encontrado"
    report = max(reports, key=lambda path: path.stat().st_mtime)
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return f"não foi possível ler o relatório recente ({type(error).__name__})"
    exception = data.get("exception", {})
    termination = data.get("termination", {})
    thread_index = data.get("faultingThread")
    threads = data.get("threads", [])
    frames = threads[thread_index].get("frames", []) if isinstance(thread_index, int) \
        and thread_index < len(threads) else []
    lines = [f"exceção: {exception}", f"término: {termination}", "frames:"]
    lines.extend(
        f"  {frame.get('imageName', '?')}!{frame.get('symbol', '?')}"
        for frame in frames[:16]
    )
    return "\n".join(lines)


def report_failure(result, started_at):
    """Exibe saída, último checkpoint Tk e resumo do crash do probe."""
    print(f"Probe terminou com código {result.returncode}.", flush=True)
    for label, output in (("stdout", result.stdout), ("stderr", result.stderr)):
        if output:
            print(f"--- {label} ---\n{output[-12000:]}", flush=True)
    try:
        progress = latest_progress(started_at)
    except OSError as error:
        progress = f"não foi possível ler checkpoint ({error.__class__.__name__})"
    print(f"--- checkpoint ---\n{progress}", flush=True)
    print(f"--- crash report ---\n{crash_summary(started_at)}", flush=True)


def _timeout_output(value):
    """Normaliza bytes/texto capturados pela exceção de timeout do subprocesso."""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value or ""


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
    started_at = time.time()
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
            result = subprocess.run(
                [executable, target], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=180,
            )
        except subprocess.TimeoutExpired as error:
            result = subprocess.CompletedProcess(
                error.cmd, 124,
                _timeout_output(error.stdout),
                _timeout_output(error.stderr) + "\nprobe excedeu 180 segundos\n",
            )
        finally:
            if (target.read_bytes() != content or stat.S_IMODE(target.stat().st_mode) != 0o600
                    or subprocess.check_output(["/usr/bin/xattr", target]) != attributes
                    or len(list(Path(directory).iterdir())) != 1):
                raise AssertionError("Integridade do alvo externo violada")
        if result.returncode:
            report_failure(result, started_at)
            raise RuntimeError("Probe do App Sandbox falhou; diagnóstico acima.")
        if result.stdout:
            print(result.stdout, end="", flush=True)
        if result.stderr:
            print(result.stderr, end="", flush=True)
        print("PASS: alvo externo preservado (conteúdo e permissões)", flush=True)


if __name__ == "__main__":
    main()
