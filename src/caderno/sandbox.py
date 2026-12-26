"""Caminhos autorizáveis pelo seletor nativo do aplicativo macOS."""

from pathlib import Path

BUNDLE_ID = "org.caderno.pensamentos"


def container_home() -> Path | None:
    """Identifica o home do container da aplicação principal."""
    home = Path.home()
    if home.parts[-4:] == ("Library", "Containers", BUNDLE_ID, "Data"):
        return home
    return None


def default_vault_directory(home: Path) -> Path:
    """Cria o diretório privado de cofres dentro do container próprio."""
    directory = home / "Cofres"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise OSError("Diretório de cofres inválido")
    return directory


def allowed_path(path: Path, home: Path) -> bool:
    """Restringe destinos à pasta privada de cofres e pastas pessoais comuns.

    O seletor nativo concede acesso pelo macOS. Esta validação adicional
    recusa caminhos de sistema, bibliotecas, bundles e componentes com links.
    """
    try:
        candidate = Path(path).absolute()
        resolved = candidate.resolve(strict=False)
        if candidate != resolved:
            return False
        private = home / "Cofres"
        if candidate.is_relative_to(private):
            relative = candidate.relative_to(private)
        else:
            user_home = home.parents[3]
            relative = candidate.relative_to(user_home)
            if not relative.parts or relative.parts[0].casefold() in {"library", "applications"}:
                return False
        return all(
            not part.startswith(".") and Path(part).suffix.casefold()
            not in {".app", ".framework", ".bundle", ".plugin", ".kext"}
            for part in relative.parts
        )
    except (OSError, RuntimeError, ValueError):
        return False
