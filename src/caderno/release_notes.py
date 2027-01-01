"""Separa, no CHANGELOG, as novidades exibidas no app dos detalhes técnicos do projeto."""

import argparse
from pathlib import Path
import re

TECHNICAL_HEADING = "### Detalhes técnicos"
PACKAGED_NOTES = Path(__file__).with_name("assets") / "novidades.md"
SOURCE_CHANGELOG = Path(__file__).resolve().parents[2] / "CHANGELOG.md"
_VERSION_HEADING = re.compile(r"^## (?=\d)", re.MULTILINE)


def public_notes(changelog: str, version: str) -> str:
    """Devolve as novidades de todas as versões, sem os detalhes técnicos.

    Levanta ValueError se `version` não for a primeira do arquivo ou não tiver novidades,
    para que um pacote nunca saia com o texto de outra versão.
    """
    sections = [section.partition(TECHNICAL_HEADING)[0].strip()
                for section in _VERSION_HEADING.split(changelog)[1:]]
    heading, _, body = sections[0].partition("\n") if sections else ("", "", "")
    if heading.split(" ")[0] != version or not body.strip():
        raise ValueError(f"O CHANGELOG precisa começar com as novidades da versão {version}")
    return "\n\n".join(f"## {section}" for section in sections) + "\n"


def load_release_notes(version: str) -> str:
    """Lê as novidades do pacote ou, na fonte, do CHANGELOG. Levanta OSError ou ValueError."""
    path = PACKAGED_NOTES if PACKAGED_NOTES.is_file() else SOURCE_CHANGELOG
    return public_notes(path.read_text(encoding="utf-8"), version)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    notes = public_notes(SOURCE_CHANGELOG.read_text(encoding="utf-8"), args.version)
    args.output.write_text(notes, encoding="utf-8")


if __name__ == "__main__":
    main()
