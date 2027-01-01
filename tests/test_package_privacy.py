"""Garante que o pacote não leve caminhos da máquina onde foi montado."""

import importlib.util
from pathlib import Path
import zipfile

SPEC = importlib.util.spec_from_file_location(
    "package_privacy", Path(__file__).parents[1] / "scripts/package_privacy.py")
privacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(privacy)
HOME = Path("/Users/pessoa-sintetica")


def test_install_record_is_removed_and_package_becomes_clean(tmp_path):
    record = tmp_path / "pynacl.dist-info/direct_url.json"
    record.parent.mkdir()
    record.write_text(f'{{"url": "file://{HOME}/projeto/pacote.whl"}}')
    assert privacy.find_personal_paths(privacy.package_contents(tmp_path), [HOME]) == [
        "pynacl.dist-info/direct_url.json"]
    assert privacy.remove_install_records(tmp_path) == 1
    assert privacy.find_personal_paths(privacy.package_contents(tmp_path), [HOME]) == []


def test_personal_path_is_found_inside_compressed_zip_and_symlink(tmp_path):
    with zipfile.ZipFile(tmp_path / "base.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("modulo.pyc", f"{HOME}/projeto/modulo.py " * 20)
    (tmp_path / "atalho").symlink_to(HOME / "biblioteca")
    (tmp_path / "terceiro.so").write_bytes(b"/Users/runner/work")
    assert privacy.find_personal_paths(privacy.package_contents(tmp_path), [HOME]) == [
        "atalho", "base.zip:modulo.pyc"]
