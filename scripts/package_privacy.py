"""Retira do app os registros locais do pip e recusa caminhos pessoais no pacote."""

import argparse
from pathlib import Path
import zipfile

from PyInstaller.archive.readers import CArchiveReader


def remove_install_records(app):
    """Apaga `direct_url.json`, que guarda o caminho local de wheels instaladas por arquivo."""
    records = list(app.rglob("direct_url.json"))
    for record in records:
        record.unlink(missing_ok=True)
    return len(records)


def _archive_contents(executable):
    """Percorre o arquivo do PyInstaller, cujos módulos comprimidos escapam a uma busca direta."""
    archive = CArchiveReader(str(executable))
    for name in archive.toc:
        if name.endswith(".pyz"):
            modules = archive.open_embedded_archive(name)
            for module in modules.toc:
                yield f"{executable.name}:{module}", modules.extract(module, raw=True) or b""
        else:
            yield f"{executable.name}:{name}", archive.extract(name)


def package_contents(app, executable=None):
    """Produz nome relativo e bytes de cada arquivo, inclusive dentro de ZIPs e do executável."""
    for path in sorted(app.rglob("*")):
        if path.is_symlink():
            yield path.relative_to(app).as_posix(), str(path.readlink()).encode()
        elif path.is_file():
            yield path.relative_to(app).as_posix(), path.read_bytes()
            if path.suffix == ".zip":
                with zipfile.ZipFile(path) as archive:
                    for name in archive.namelist():
                        yield f"{path.name}:{name}", archive.read(name)
    if executable is not None:
        yield from _archive_contents(executable)


def find_personal_paths(contents, personal_paths):
    """Lista os nomes que contêm um dos caminhos, sem repetir o caminho encontrado."""
    needles = [str(path).encode() for path in personal_paths]
    return [name for name, data in contents if any(needle in data for needle in needles)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    app = parser.parse_args().app
    removed = remove_install_records(app)
    personal = (Path.home(), Path(__file__).resolve().parents[1])
    found = find_personal_paths(package_contents(app, app / "Contents/MacOS/Caderno"), personal)
    if found:
        raise SystemExit("Caminho pessoal no pacote: " + ", ".join(found))
    print(f"Privacidade do pacote: nenhum caminho pessoal; {removed} registro(s) do pip retirado(s).")


if __name__ == "__main__":
    main()
