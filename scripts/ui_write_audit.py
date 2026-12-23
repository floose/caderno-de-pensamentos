"""Audita gravações Python de um perfil sintético; não rastreia I/O de bibliotecas nativas."""

import json
import os
from pathlib import Path
import sys
import tempfile
from contextlib import contextmanager

MARKERS = (b"synthetic-close-draft", "Conteúdo sintético do smoke test.".encode("utf-8"))


class SyntheticWriteAudit:
    """Registra destinos e procura marcadores nas publicações, remoções e arquivos finais.

    Somente o perfil temporário fornecido é inspecionado. O hook fica inativo
    após finish(); sys.addaudithook não oferece remoção de hooks Python.
    A ausência dos marcadores selecionados não comprova ausência de todo plaintext.
    """

    def __init__(self, profile, allowed_reports=()):
        self.profile = Path(profile).resolve()
        self.allowed_reports = {Path(path).resolve() for path in allowed_reports}
        self.writes = set()
        self.external_writes = set()
        self.plaintext_files = set()
        self.relative_open_names = set()
        self.active = True
        sys.addaudithook(self._record)

    def _record(self, event, args):
        if not self.active:
            return
        if event == "open":
            _name, _mode, flags = args
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                if isinstance(_name, (str, bytes)) and not Path(os.fsdecode(_name)).is_absolute():
                    self.relative_open_names.add(os.fsdecode(_name))
                self._destination(args[0])
        elif event in {"os.rename", "os.link"}:
            self._inspect(args[0])
            self._destination(args[1])
        elif event == "os.remove":
            self._inspect(args[0])

    def _path(self, value):
        if not isinstance(value, (str, bytes, os.PathLike)):
            return None
        return Path(os.fsdecode(value)).resolve()

    def _destination(self, value):
        path = self._path(value)
        if path is None or path in self.allowed_reports:
            return
        if path.is_relative_to(self.profile):
            self.writes.add(path)
        else:
            self.external_writes.add(path)

    def _inspect(self, value):
        path = self._path(value)
        if path is None or not path.is_relative_to(self.profile) or path.is_symlink() or not path.is_file():
            return
        # A cauda preserva marcadores que cruzam a fronteira dos blocos de leitura.
        tail = b""
        overlap = max(map(len, MARKERS)) - 1
        with path.open("rb") as source:
            while block := source.read(65536):
                sample = tail + block
                if any(marker in sample for marker in MARKERS):
                    self.plaintext_files.add(path)
                tail = sample[-overlap:]

    def finish(self):
        """Encerra a coleta e retorna evidência sanitizada, sem caminhos absolutos."""
        try:
            for path in set(self.writes) | set(self.profile.rglob("*")):
                self._inspect(path)
            return {
                "status": "FAIL" if self.external_writes or self.plaintext_files else "PASS",
                "written_files": sorted(path.relative_to(self.profile).as_posix() for path in self.writes),
                "outside_profile_write_count": len(self.external_writes),
                "relative_open_names": sorted(self.relative_open_names),
                "plaintext_marker_files": sorted(path.relative_to(self.profile).as_posix()
                                               for path in self.plaintext_files),
                "scope": "Python events and selected markers; native I/O and dir_fd path resolution not traced",
            }
        finally:
            self.active = False


def write_report(audit, result_path):
    result = audit.finish()
    result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    assert result["status"] == "PASS", "Auditoria de gravações sintéticas falhou; confira o relatório"


@contextmanager
def isolated_write_profile(profile, allowed_reports):
    """Fixa cwd e temporários do ensaio no perfil; restaura o processo ao sair.

    O lock CPV1 abre nomes relativos com dir_fd. Esses nomes ficam explícitos
    no relatório, e a varredura final inclui os arquivos reais do perfil inteiro.
    """
    previous_directory = Path.cwd()
    previous_tempdir = tempfile.tempdir
    audit = None
    try:
        os.chdir(profile)
        tempfile.tempdir = str(profile)
        audit = SyntheticWriteAudit(profile, allowed_reports)
        yield audit
    finally:
        if audit is not None:
            audit.active = False
        tempfile.tempdir = previous_tempdir
        os.chdir(previous_directory)
