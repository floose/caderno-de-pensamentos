"""Exportação segura de uma nota em Markdown para fora do cofre."""

from __future__ import annotations

import os
from pathlib import Path
import re


def export_markdown_note(directory: Path, title: str, body: str) -> Path:
    """Cria um Markdown novo, privado e sem sobrescrever arquivos existentes.

    O título define um nome de arquivo sanitizado; colisões recebem um sufixo
    numérico. Retorna o caminho criado. Erros de sistema são propagados ao
    chamador e nenhum arquivo preexistente é alterado.
    """
    folder = Path(directory)
    stem = _safe_stem(title)
    content = f"# {title.strip()}\n\n{body.rstrip()}\n" if body.strip() else f"# {title.strip()}\n"
    for suffix in range(10_000):
        candidate = folder / f"{stem}{f' ({suffix})' if suffix else ''}.md"
        try:
            descriptor = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
        except BaseException:
            candidate.unlink(missing_ok=True)
            raise
        return candidate
    raise FileExistsError("Não foi possível escolher um nome de exportação livre")


def _safe_stem(title: str) -> str:
    """Converte um título em nome de arquivo curto, legível e sem separadores."""
    stem = re.sub(r"[^\w .()-]+", "-", title, flags=re.UNICODE)
    stem = re.sub(r"\s+", " ", stem).strip(" .")[:120].strip(" .")
    return stem or "nota-sem-titulo"
