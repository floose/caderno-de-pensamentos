"""Exercita a GUI/CPV1 empacotados em um container de teste do App Sandbox."""

print("BOOT: carregando sandbox_probe", flush=True)

import ctypes
import errno
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from package_ui_smoke import _run_ui_flow

print("BOOT: imports concluídos", flush=True)

BUNDLE_ID = "org.caderno.sandbox-probe"


def container_home():
    """Exige que o home do processo seja o container exclusivo da prova."""
    home = Path.home()
    if home.parts[-4:] != ("Library", "Containers", BUNDLE_ID, "Data"):
        raise RuntimeError("Home do processo fora do container esperado")
    if not home.is_dir():
        raise RuntimeError("Container de teste ausente")
    return home


def _mark_probe_progress(home, label):
    """Registra em arquivo sintético a última fase do probe no container."""
    progress = home / "sandbox-probe-progress.txt"
    with progress.open("a", encoding="utf-8") as progress_file:
        progress_file.write(f"{label}\n")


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


def _expect_denial(label, operation):
    """Exige recusa de operação nativa sobre alvos descartáveis."""
    try:
        operation()
    except OSError as error:
        if error.errno not in (errno.EPERM, errno.EACCES):
            raise
        print(f"PASS: {label} recusado, errno={error.errno}", flush=True)
    else:
        raise AssertionError(f"Operação externa permitida: {label}")


def _write_xattr(target):
    """Invoca setxattr do macOS diretamente, propagando o errno nativo."""
    function = ctypes.CDLL(None, use_errno=True).setxattr
    function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p,
                         ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]
    function.restype = ctypes.c_int
    if function(os.fsencode(target), b"com.caderno.synthetic", b"test", 4, 0, 0):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def verify_external_denials(target, profile):
    """Testa alterações, links e escrita por subprocesso fora do container."""
    renamed = target.with_name("sandbox-synthetic-renamed.txt")
    link = profile / "external-link"
    link.symlink_to(target)
    for label, operation in (
        ("truncamento", lambda: os.truncate(target, 0)),
        ("rename", lambda: os.rename(target, renamed)),
        ("unlink", lambda: os.unlink(target)),
        ("chmod", lambda: os.chmod(target, 0o644)),
        ("xattr", lambda: _write_xattr(target)),
        ("truncamento por link", lambda: os.truncate(link, 0)),
        ("truncamento relativo", lambda: os.truncate(os.path.relpath(target, profile), 0)),
    ):
        if label == "truncamento relativo":
            previous = Path.cwd()
            try:
                os.chdir(profile)
                _expect_denial(label, operation)
            finally:
                os.chdir(previous)
        else:
            _expect_denial(label, operation)
    child_target = target.with_name("sandbox-synthetic-child.txt")
    result = subprocess.run(
        ["/usr/bin/touch", child_target], capture_output=True, timeout=15,
    )
    if result.returncode == 0:
        raise AssertionError("Subprocesso criou arquivo externo")
    print("PASS: gravação externa por subprocesso recusada", flush=True)


def main():
    """Roda apenas com alvo sintético fornecido pelo executor externo."""
    if len(sys.argv) != 2 or Path(sys.argv[1]).name != "sandbox-synthetic-target.txt":
        raise SystemExit("Informe o alvo sintético da prova")
    print("PROBE: processo Python iniciado", flush=True)
    home = container_home()
    _mark_probe_progress(home, "container verificado")
    print("PASS: home do container exclusivo", flush=True)
    _mark_probe_progress(home, "verificando negacao de escrita")
    verify_write_denied(Path(sys.argv[1]))
    _mark_probe_progress(home, "negacao de escrita verificada")
    print("PASS: negacao de escrita externa", flush=True)
    with TemporaryDirectory(prefix="caderno-probe-", dir=home) as directory:
        profile = Path(directory)
        _mark_probe_progress(home, "verificando negacoes externas")
        verify_external_denials(Path(sys.argv[1]), profile)
        _mark_probe_progress(home, "negacoes externas verificadas")
        print("PASS: alteracoes externas negadas", flush=True)
        os.environ["CADERNO_PACKAGE_UI_SMOKE_RESULT"] = str(profile / "result.txt")
        _mark_probe_progress(home, "iniciando fluxo Tk")
        print("PROBE: iniciando fluxo Tk sintético", flush=True)
        try:
            _run_ui_flow(profile)
        finally:
            progress = profile / "result-progress.txt"
            if progress.exists():
                print(progress.read_text(), flush=True)
    print("PASS: GUI Tk, Pillow e CPV1 no container", flush=True)


if __name__ == "__main__":
    main()
