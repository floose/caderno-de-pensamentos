"""Entry point de pacote que mantém o contexto do módulo `caderno`."""

from caderno.__main__ import main
from caderno.sandbox import container_home, default_vault_directory


if __name__ == "__main__":
    home = container_home()
    if home is None:
        raise SystemExit("O Caderno empacotado requer o container do App Sandbox.")
    default_vault_directory(home)
    main()
