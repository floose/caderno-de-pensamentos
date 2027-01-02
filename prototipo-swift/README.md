# Caderno 2.0 (Swift)

Versão nativa do Caderno de Pensamentos, com os recursos da 1.4.7. Está em teste, na `2.0.0-beta.1`: faça um backup antes de abrir uma base importante. As novidades ficam no [CHANGELOG](CHANGELOG.md).

**Requisito eliminatório:** abrir todos os cofres `.cpv` antigos. O formato e a proteção da senha não mudam.

## Partes

| Parte | Função |
|---|---|
| `Sources/CSodium` | Ligação com a libsodium |
| `Sources/Cofre` | Formato CPV1, gravação e senha; não depende da tela |
| `Sources/Nucleo` | Regras das notas, filtros, rascunhos e fluxos |
| `Sources/Interface` | Telas, menus e janela |
| `Sources/CofrePonte`, `Sources/Ensaio` | Programas de teste; não entram no aplicativo |

Cada camada só importa a de baixo: `Interface` → `Nucleo` → `Cofre` → libsodium. As telas recebem do núcleo os tipos da nota e não têm acesso ao cofre. Uma melhoria na criptografia fica só em `Sources/Cofre`, onde também estão os limites do formato. `ArchitectureTests` falha se alguma camada importar o que não deve.

Abrir, criar e salvar acontecem fora da tela principal. O que for digitado durante uma gravação continua no rascunho.

## Compilar e testar

Bastam as ferramentas de linha de comando da Apple e o ambiente `.venv` do projeto. Na raiz do projeto:

```sh
prototipo-swift/scripts/build_libsodium.command        # uma vez
prototipo-swift/testar_ui.command --sem-janela         # testes automáticos
.venv/bin/python prototipo-swift/scripts/verificar_compatibilidade.py
.venv/bin/python prototipo-swift/scripts/provar_sandbox.py
prototipo-swift/testar_ui.command                      # testes, roteiro e janela real
prototipo-swift/scripts/montar_app.command             # build/swift/Caderno Swift.app
prototipo-swift/testar_ui.command --app                # roteiro no aplicativo montado
```

## Ícone

`macos/icone.png` mostra a Hipátia em branco sobre o azul do macOS, nas mesmas proporções do ícone da versão em Python. Para alterar as cores, edite `scripts/gerar_icone.swift` e rode:

```sh
swift prototipo-swift/scripts/gerar_icone.swift src/caderno/assets/icon.png prototipo-swift/macos/icone.png
```

## Diferenças em relação à 1.4.7 em Python

- Um único seletor do macOS escolhe ou cria a base. Não há mais a etapa de autorizar a pasta: o acesso vale só para o arquivo.
- Modo escuro, conforme a aparência do sistema.
- Títulos em ordem alfabética consideram os acentos.
- Identificador e preferências próprios: os dois aplicativos convivem no mesmo Mac.
- Não edite a mesma base nos dois ao mesmo tempo. Em aplicativos empacotados, a trava não é compartilhada; a conferência de revisão recusa a gravação se o arquivo tiver mudado.
