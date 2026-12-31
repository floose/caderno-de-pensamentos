"""Executa a prova assinada em um alvo sintético, com prazo e controles externos."""

import argparse
import ctypes
import json
import os
from pathlib import Path
import plistlib
import stat
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

CONTAINER_ID = "org.caderno.sandbox-probe"
CRASH_REPORT_WAIT_SECONDS = 10
NOT_RUN_EXIT_CODE = 75  # EX_TEMPFAIL: ambiente impede a prova; não é reprovação.
NOT_RUN_MESSAGE = (
    "NÃO EXECUTADO: este processo já está em um sandbox, e o macOS encerra um app "
    "com App Sandbox iniciado nessa condição. Rode o comando pelo Terminal.app."
)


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


def running_in_sandbox():
    """Informa se este processo já está em um sandbox do macOS.

    `sandbox_check` é uma API privada: sem ela, retorna False e a prova segue.
    """
    try:
        check = ctypes.CDLL(None).sandbox_check
    except (AttributeError, OSError):
        return False
    check.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    check.restype = ctypes.c_int
    return check(os.getpid(), None, 0) == 1


def _recent_crash_reports(started_at):
    """Lista os relatórios .ips do probe gravados a partir desta execução."""
    folders = (
        Path.home() / "Library/Logs/DiagnosticReports",
        Path("/Library/Logs/DiagnosticReports"),
    )
    return [path for folder in folders if folder.is_dir()
            for path in folder.glob("CadernoSandboxProbe*.ips")
            if path.stat().st_mtime >= started_at - 5]


def _frame_label(frame, images):
    """Resolve biblioteca e símbolo de um frame pelo índice em `usedImages`."""
    index = frame.get("imageIndex")
    image = images[index] if isinstance(index, int) and 0 <= index < len(images) else {}
    return f"{image.get('name', '?')}!{frame.get('symbol', '?')}"


def crash_summary(started_at, wait_seconds=0):
    """Resume exceção e frames do relatório recente sem expor o relatório inteiro.

    O macOS grava o .ips de forma assíncrona; `wait_seconds` limita a espera.
    O arquivo tem uma linha JSON de cabeçalho seguida do JSON com o relatório.
    """
    deadline = time.monotonic() + wait_seconds
    while not (reports := _recent_crash_reports(started_at)):
        if time.monotonic() >= deadline:
            return "nenhum relatório .ips recente encontrado"
        time.sleep(0.5)
    report = max(reports, key=lambda path: path.stat().st_mtime)
    try:
        _header, _separator, body = report.read_text(encoding="utf-8").partition("\n")
        data = json.loads(body)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return f"não foi possível ler o relatório recente ({type(error).__name__})"
    thread_index = data.get("faultingThread")
    threads = data.get("threads", [])
    frames = threads[thread_index].get("frames", []) if isinstance(thread_index, int) \
        and thread_index < len(threads) else []
    images = data.get("usedImages", [])
    lines = [f"exceção: {data.get('exception', {})}",
             f"término: {data.get('termination', {})}", "frames:"]
    lines.extend(f"  {_frame_label(frame, images)}" for frame in frames[:16])
    return "\n".join(lines)


def report_failure(result, started_at):
    """Exibe saída, último checkpoint Tk e resumo do crash do probe."""
    print(f"Probe terminou com código {result.returncode}.", flush=True)
    # Só um encerramento por sinal (código negativo) gera relatório de crash.
    wait_seconds = CRASH_REPORT_WAIT_SECONDS if result.returncode < 0 else 0
    for label, output in (("stdout", result.stdout), ("stderr", result.stderr)):
        if output:
            print(f"--- {label} ---\n{output[-12000:]}", flush=True)
    try:
        progress = latest_progress(started_at)
    except OSError as error:
        progress = f"não foi possível ler checkpoint ({error.__class__.__name__})"
    print(f"--- checkpoint ---\n{progress}", flush=True)
    print(f"--- crash report ---\n{crash_summary(started_at, wait_seconds)}", flush=True)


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
    if running_in_sandbox():
        print(NOT_RUN_MESSAGE, file=sys.stderr, flush=True)
        raise SystemExit(NOT_RUN_EXIT_CODE)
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
