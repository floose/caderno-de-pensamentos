"""Garante que o app mostre as novidades certas e nunca os detalhes técnicos."""

import pytest

from caderno import release_notes
from caderno.ui import APP_VERSION

CHANGELOG = """# Changelog

Introdução.

## 2.0 — atual

- Recurso novo.

### Detalhes técnicos

- SHA-256: abc

## 1.0

- Primeira versão.
"""


def test_public_notes_hide_technical_details_and_introduction():
    assert release_notes.public_notes(CHANGELOG, "2.0") == (
        "## 2.0 — atual\n\n- Recurso novo.\n\n## 1.0\n\n- Primeira versão.\n")


@pytest.mark.parametrize("changelog, version", [
    (CHANGELOG, "2.1"),
    ("## 2.0 — atual\n\n### Detalhes técnicos\n\n- Build.\n", "2.0"),
    ("", "2.0"),
])
def test_public_notes_reject_missing_current_version(changelog, version):
    """Um pacote não pode sair com novidades ausentes ou de outra versão."""
    with pytest.raises(ValueError):
        release_notes.public_notes(changelog, version)


def test_project_changelog_is_ready_for_users():
    """O texto real cobre a versão do app e não vaza hashes nem caminhos de build."""
    notes = release_notes.load_release_notes(APP_VERSION)
    assert not any(term in notes for term in ("SHA-256", "build/", "commit", "Suíte"))


def test_packaged_notes_take_precedence_over_source(tmp_path, monkeypatch):
    """O arquivo empacotado, já filtrado, precisa ser aceito pelo mesmo leitor."""
    packaged = tmp_path / "novidades.md"
    packaged.write_text(release_notes.public_notes(CHANGELOG, "2.0"), encoding="utf-8")
    monkeypatch.setattr(release_notes, "PACKAGED_NOTES", packaged)
    monkeypatch.setattr(release_notes, "SOURCE_CHANGELOG", tmp_path / "ausente.md")
    assert release_notes.load_release_notes("2.0") == packaged.read_text(encoding="utf-8")
