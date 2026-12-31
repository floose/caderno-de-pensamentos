"""Cenários sintéticos reproduzíveis para o limite útil e a janela de alerta."""

import argparse
import os
from pathlib import Path
from tempfile import mkdtemp

from caderno.preferences import save_last_vault
from caderno.vault import VaultAttachment, VaultSnapshot, create_vault
from caderno.vault.codec import MAX_ATTACHMENT, MAX_CONTENT_BYTES

PASSWORD = "synthetic-capacity-password"


def _entry(identifier, title, body="", *, active=False):
    """Cria metadados fictícios; nenhuma data ou identidade vem do usuário."""
    timestamp = "2026-11-14T12:00:00Z" if active else "2026-11-14T11:00:00Z"
    return {
        "id": identifier, "title": title, "body_markdown": body,
        "collection_id": "capacity-collection", "tags": [], "favorite": False,
        "created_at": timestamp, "updated_at": timestamp, "published_at": None,
        "attachments": [],
    }


def _document(entries):
    return {"schema_version": 1, "collections": [
        {"id": "capacity-collection", "name": "Capacidade sintética"},
    ], "entries": entries, "attachments": []}


def text_snapshot(content_bytes: int) -> VaultSnapshot:
    """Devolve caderno com tamanho útil exato, principalmente texto, e nota ativa pequena.

    Requer de 4096 a 100.000.001 bytes; as notas respeitam o limite individual
    do schema. Não cria arquivos e não usa dados particulares.
    """
    if not 4096 <= content_bytes <= MAX_CONTENT_BYTES + 1:
        raise ValueError("Tamanho fora do cenário sintético")
    entries = [_entry(f"capacity-{index}", f"Texto sintético {index}") for index in range(20)]
    entries.append(_entry("capacity-active", "Edite para testar o limite", "Rascunho sintético.", active=True))
    fixed = sum(len(item[field].encode("utf-8")) for item in entries for field in ("title", "body_markdown"))
    size, remainder = divmod(content_bytes - fixed, 20)
    for index, entry in enumerate(entries[:-1]):
        entry["body_markdown"] = "a" * (size + (index < remainder))
    return VaultSnapshot(_document(entries))


def image_snapshot(content_bytes: int) -> VaultSnapshot:
    """Devolve tamanho útil exato com PNGs sintéticos preenchidos, até 8 MiB cada."""
    entry = _entry("capacity-active", "Imagens sintéticas", "Edite esta nota.", active=True)
    remaining = content_bytes - len(entry["title"].encode()) - len(entry["body_markdown"].encode())
    if not 4096 <= content_bytes <= MAX_CONTENT_BYTES + 1:
        raise ValueError("Tamanho fora do cenário sintético")
    resources = Path(__file__).resolve().parent
    pixel_path = resources / "fixtures/pixel.png"
    if not pixel_path.is_file():
        pixel_path = resources.parent / "tests/fixtures/pixel.png"
    pixel = pixel_path.read_bytes()
    document, attachments = _document([entry]), []
    while remaining:
        size = min(MAX_ATTACHMENT, remaining)
        data = (pixel + b"\0" * size)[:size]
        identifier, name = f"capacity-image-{len(attachments)}", f"synthetic-{len(attachments)}.png"
        attachments.append(VaultAttachment(identifier, name, "image/png", data))
        entry["attachments"].append(identifier)
        document["attachments"].append({
            "id": identifier, "entry_id": entry["id"], "filename": name, "media_type": "image/png",
        })
        remaining -= size
    return VaultSnapshot(document, attachments)


def prepare_profile(profile: Path) -> Path:
    """Cria cofre novo próximo do teto apenas no perfil sintético, sem sobrescrever.

    Grava preferências isoladas para abrir a nota pequena. A senha é pública e
    sintética. Propaga falhas de criação; nunca acessa um cofre do usuário.
    """
    if profile.is_symlink() or not profile.is_dir():
        raise ValueError("Perfil sintético precisa ser uma pasta sem symlink")
    target = Path(mkdtemp(prefix="capacity-", dir=profile)) / "synthetic-capacity.cpv"
    snapshot = text_snapshot(MAX_CONTENT_BYTES - 256)
    session = create_vault(target, PASSWORD, snapshot)
    session.close()
    os.environ["CADERNO_CONFIG_DIR"] = str(profile)
    save_last_vault(target)
    return target


def main():
    """Prepara o cenário opt-in chamado por testar_ui.command --limite."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, type=Path)
    args = parser.parse_args()
    target = prepare_profile(args.profile)
    print(f"Caderno sintético próximo de 100 MB: {target}")
    print(f"Senha sintética: {PASSWORD}")
    print("Na nota ativa, acrescente 300 letras e use ⌘S: o alerta deve recusar sem apagar o rascunho.")
    print("Remova essas letras e use ⌘S: o salvamento deve funcionar.")


if __name__ == "__main__":
    main()
