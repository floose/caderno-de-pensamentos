# Relatório de funcionalidade e validação — MVP do Caderno de Pensamentos

**Sessão noturna de 22 de dezembro de 2026.** Trabalho na branch `feature/ui-vault-integration`, sobre o HEAD `40a5ab0`, com as alterações locais acumuladas preservadas. A aplicação está empacotada para macOS Apple Silicon e foi submetida a ensaios automatizados com dados exclusivamente sintéticos.

## Entrega

| Artefato | Local |
|---|---|
| Aplicativo | [`Caderno.app`](build/macos-arm64/mvp-20261222/dist/Caderno.app) |
| Distribuição ZIP | [`Caderno-MVP-arm64.zip`](build/macos-arm64/mvp-20261222/Caderno-MVP-arm64.zip) |
| Identificação da build | [`build-manifest.json`](build/macos-arm64/mvp-20261222/build-manifest.json) |
| Evidências dos testes | [`build/auditoria/mvp-20261222/`](build/auditoria/mvp-20261222/) |

O ZIP tem 20.846.888 bytes. SHA-256 `1ca4c86ffc78d7cea731de1ec1e31cad98cdf00a116c005d8c53f158356f3f5c`. Identificador da fonte `35c74006e6c856e058e50f79219275c72ccc1738c56dd4fbdb074a6bc40d9bf0`.

**Parecer:** versão candidata ao MVP para avaliação sintética. Os ensaios automatizados na fonte e no runtime empacotado passaram, e a suíte final ampliada aprovou todos os 292 testes. O aceite físico, a instalação limpa e a revisão global de segurança permanecem necessários antes do uso com dados particulares.

## Testes de criptografia e abertura de cofre

A implementação utiliza o backend real PyNaCl 1.6.2/libsodium com Argon2id e XChaCha20-Poly1305 secretstream, conforme a [decisão de arquitetura CPV1](Decisao_de_arquitetura_cofre.md). O formato, o perfil KDF e os limites vigentes foram preservados nesta sessão.

### Resultados automatizados

- Suíte inicial completa: **287 aprovados em 377,14 s**, sem falhas, erros ou skips. Evidência em `pytest.xml` e `pytest.log`.
- Cinco regressões acrescentadas: quatro variantes de stream malformado e concorrência de dois processos. **5 aprovados em 35,14 s**. Evidência em `crypto-new-regressions.xml` e `crypto-new-regressions.log`.
- Suíte final ampliada: **292 aprovados em 411,35 s**, sem falhas, erros ou skips. São 120 casos de cofre, capacidade e recuperação (64 em `test_vault.py`, 50 em `test_vault_capacity.py`, 6 em `test_vault_recovery.py`) e 172 casos de UI, Markdown, anexos, preferências e auditoria. Evidência em `pytest-final.xml` e `pytest-final.log`.

Reprodução na raiz do repositório, com as dependências fixadas da `.venv` e os casos sintéticos já versionados:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -m pytest -q -ra
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -m pytest -q -ra \
  tests/test_vault.py tests/test_vault_capacity.py tests/test_vault_recovery.py
```

| Cenário | Evidência | Resultado |
|---|---|---|
| Criação, abertura com senha correta, salvamento e reabertura de texto e imagem | `tests/test_vault.py` e probe empacotado | Aprovado |
| Senha incorreta, antiga após troca e correta após troca de senha | Suíte real e `build.log` | Aprovado |
| Adulteração do ciphertext/salt, truncamento, bytes extras e marcador final ausente | `tests/test_vault.py` | Rejeitados, sem sessão publicada |
| Schema inválido autenticado, frames duplicados/reordenados e final autenticado não vazio | `stream-adversarial.json` e novas regressões da API | Rejeitados na abertura e restauração, sem publicação |
| Perfil KDF inválido e arquivo acima do teto | `tests/test_vault.py` | Rejeitados antes do trabalho criptográfico previsto |
| Exportação e restauração de backup, senha antiga da cópia e destino existente | Suíte real, probe empacotado e ensaios Tk | Aprovado |
| Falhas de I/O antes/depois da publicação e seis checkpoints de `SIGKILL` | `tests/test_vault_recovery.py` | Revisão autenticável preservada, temporários privados cifrados |
| Duas sessões de gravação e dois processos cooperantes concorrentes | `tests/test_vault.py` e nova regressão em `tests/test_vault_recovery.py` | Aprovado, uma revisão vence e a sessão obsoleta é recusada |
| Fronteiras de 100.000.000 bytes úteis, reserva de estrutura e rejeição do excedente | `tests/test_vault_capacity.py` | Aprovado |
| Preferências locais e arquivos temporários | Testes de permissões e marcadores selecionados | Aprovado dentro da cobertura ensaiada |

O probe empacotado confirmou o ciclo CPV1, a troca de senha e a restauração. O benchmark Argon2id no runtime empacotado registrou mediana de 2,2101 s em três amostras e pico residente de 311.427.072 bytes para o processo inteiro. Esses valores são observações do ambiente de teste com o perfil de 256 MiB e três passagens.

### Volume útil no runtime empacotado

Os dois probes abaixo foram executados separadamente, fora do checkout e sem `PYTHONPATH` ou `PYTHONHOME`. Ambos criaram, salvaram e reabriram um cofre com exatamente 100.000.000 bytes úteis e recusaram a tentativa de gravar 100.000.001 bytes, preservando o arquivo anterior.

| Conteúdo sintético | Criar | Salvar | Abrir | Recusar excesso | Pico RSS do processo |
|---|---:|---:|---:|---:|---:|
| Texto | 4,46 s | 1,83 s | 4,12 s | 0,12 s | 1,13 GB |
| Imagens | 3,74 s | 1,59 s | 3,74 s | 0,04 s | 0,46 GB |

Evidências em `capacity-packaged-text.json` e `capacity-packaged-images.json`. Os tempos são amostras únicas. O pico inclui runtime, fixtures e verificações, e os PNGs preenchidos exercitam os bytes armazenados, sem caracterizar o custo de renderização de imagens grandes na UI.

## Testes gráficos e de funcionalidade

Os ensaios usam widgets Tk reais, callbacks e eventos programados, com encerramento das próprias janelas ao terminar. As interações físicas por teclado e mouse ainda devem ser realizadas no aceite da versão candidata.

O ponto de entrada oficial `./testar_ui.command --integrado` foi executado adicionalmente e obteve **172 testes focados aprovados em 124,88 s**, seguido de PASS do fluxo Tk e da auditoria Python. Evidências em `launcher-integrated.log`, `launcher-integrated-validation.json` e `launcher-integrated.writes.json`.

| Fluxo | Fonte | Runtime empacotado |
|---|---|---|
| Criação e seleção de cofre, cancelar seletor, senha correta/incorreta | Aprovado | Aprovado |
| Criação, edição, salvamento, reabertura e exclusão de nota/anexos | Aprovado | Aprovado |
| Coleções, hashtags, favoritos, busca, filtros, ordenação e calendário | Aprovado | Aprovado |
| Visualização Markdown, código e fórmula literal | Aprovado | Aprovado |
| Modo expandido, Enter numérico, cancelamento e preservação do rascunho | Aprovado | Aprovado |
| Fechar/trocar base e liberar referências à sessão anterior | Aprovado no ensaio dedicado e integrado | Aprovado no fluxo integrado de fechamento |
| Fechamento por janela, menu Aqua e evento `⌘Q`, cada um com Salvar/Descartar/Cancelar | 9 combinações aprovadas | 9 combinações aprovadas |
| Backup, restauração e confirmação de exclusão | Aprovado | Aprovado |
| Alerta de capacidade de 100 MB, preservação do arquivo/editor e nova tentativa | Aprovado | Aprovado |
| Inicialização com última base presente, senha errada, cancelamento, arquivo movido e ausência de preferência | Aprovado em probe dedicado | Aceite físico da inicialização ainda pendente |

O ensaio de sessão registrou `PASS` para cancelamento, troca efetiva, destruição dos widgets antigos, liberação de miniaturas/rótulos e reabertura da fonte Markdown. O alerta real de limite ficou visível nos dois runtimes, recusou o excesso, manteve o rascunho e permitiu reabrir após nova tentativa. No cenário de última base movida, o aviso de base não localizada apareceu, a seleção manual abriu o arquivo movido e o novo caminho foi salvo. O JSON de preferências continha exclusivamente o caminho da base sintética, com permissão restrita.

Evidências individuais em `session-ui.json`, `source-validation.json`, `packaged-validation.json`, `capacity-validation.json`, `capacity-packaged-validation.json` e `startup-validation.json`.

### Privacidade

Nos dois ensaios integrados, a auditoria Python registrou 49 destinos de gravação por execução, zero gravações observadas fora do perfil e zero arquivos contendo os marcadores de conteúdo pesquisados. Relatórios `source-ui.writes.json` e `packaged-ui.writes.json`. O ensaio abrange eventos Python, publicações, remoções e varredura de arquivos sintéticos. I/O nativo e resolução de nomes relativos por `dir_fd` continuam fora da cobertura. A limpeza de sessão libera referências da aplicação, sem garantia de zeroização física da memória.

## Empacotamento e extração

- Build PyInstaller arm64 e probes de cofre, KDF e GUI aprovados.
- Onze módulos do aplicativo no PYZ comparados aos code objects compilados da fonte, todos equivalentes.
- 87 binários nativos conferidos quanto à arquitetura arm64 e referências dinâmicas. Nenhuma referência nativa externa inesperada na inspeção. Matplotlib, NumPy e pyparsing ausentes do conjunto de módulos da aplicação.
- Manifesto incorporado ao bundle conferido, 16 pins verificados e `pip check` sem requisitos quebrados.
- ZIP extraído fora do checkout. 365 arquivos regulares, hashes, modos e destinos de symlinks coincidiram. A assinatura ad hoc foi verificada antes e depois da extração.
- O executável principal extraído permaneceu iniciado durante 12 segundos em perfil sintético e foi encerrado pelo executor. O smoke empacotado separado percorreu a UI real. O ensaio de inicialização observou o processo e não mede a visibilidade física da janela principal.

Evidências em `build.log`, `bundle-verification.json`, `zip.json`, `extraction.json`, `extracted-validation.json` e `extracted-startup.log`.

## Falhas encontradas e mudanças realizadas nesta sessão

| Ocorrência | Tratamento | Resultado |
|---|---|---|
| Build com `CADERNO_BUILD_DIR` relativo falhou ao resolver o manifesto dentro do diretório de spec do PyInstaller | Canonicalizei o diretório de saída após criá-lo em `scripts/build_macos_app.command` | Repetição da build com caminho relativo aprovada. Log original preservado em `build-relative-path-failure.log` |
| Lacunas da revisão anterior quanto a streams autenticados malformados e dois processos cooperantes | Acrescentei regressões em `tests/test_vault.py` e `tests/test_vault_recovery.py`, usando backend real | Cinco novos testes aprovados |
| Probe auxiliar de 100 MB composto de imagens falhou ao carregar o PNG sintético, ausente da compilação manual | Recompilação do probe com `--add-data "$PWD/tests/fixtures/pixel.png:fixtures"` | Falha de preparação da fixture registrada em `capacity-packaged-images-fixture-failure.log`; ambos os cenários de volume passaram após recompilar |

Os executores locais de teste e inspeção, seus relatórios e logs ficam no diretório de auditoria ignorado pelo Git, incluindo `run_ui.py`, `verify_bundle.py` e `startup_probe.py`. O executor gráfico limita a duração e encerra apenas os grupos de processos iniciados para os ensaios. Não houve alteração de comportamento da interface nem alteração do núcleo criptográfico nesta sessão. O script `testar_ui.command` continua sendo o ponto de entrada dos roteiros gráficos do projeto.

Todos os processos de ensaio gráfico foram concluídos, incluindo a execução adicional pelo launcher oficial. As janelas Tk foram destruídas ao finalizar; o executável extraído foi encerrado pelo executor após a observação de inicialização. Nenhum teste ficou aguardando interação do usuário.

## Limites e próximos critérios de aceite

- O piloto com dados particulares exige revisão independente do pacote e da integração, aceite físico e instalação limpa sem dependências de desenvolvimento. A inspeção nativa e a extração local são evidências específicas desses ambientes, e a auditoria de vulnerabilidades das dependências continua pendente.
- A recuperação foi ensaiada com falhas de I/O e interrupção de processos. A resistência a um corte físico de energia ainda não foi ensaiada.
- A troca de senha está disponível e aprovada no núcleo, enquanto a interface para solicitar essa operação continua fora da versão atual. A senha perdida impede a recuperação; cópias antigas usam a senha vigente em sua criação.
- A acessibilidade precisa de aceite físico. O MVP mantém o escopo offline, individual, arquivo local, até 100 MB úteis, fórmulas literais e backup manual cifrado.

## Reprodução e aceite pessoal

Para repetir o ciclo com o código-fonte, use os perfis sintéticos de `./testar_ui.command`, `./testar_ui.command --sessao`, `./testar_ui.command --integrado` e `./testar_ui.command --limite`, conforme as instruções do [plano do projeto](Plano_do_projeto.md#ponto-único-para-testar-a-ui-macos). Depois de concluir o aceite físico, feche o aplicativo e confirme que os resultados correspondem ao roteiro.

Para o aceite físico da candidata empacotada, a partir da raiz do repositório, inicie o bundle em um perfil novo e restrito:

```sh
CADERNO_ACCEPTANCE_PROFILE=$(mktemp -d /private/tmp/caderno-mvp-aceite.XXXXXX)
[ -d "$CADERNO_ACCEPTANCE_PROFILE" ] || exit 1
CADERNO_CONFIG_DIR="$CADERNO_ACCEPTANCE_PROFILE/config" \
  CADERNO_UI_TEST_PROFILE="$CADERNO_ACCEPTANCE_PROFILE" \
  build/macos-arm64/mvp-20261222/dist/Caderno.app/Contents/MacOS/Caderno
```

Use uma senha e conteúdo exclusivamente sintéticos, crie e reabra o cofre, teste senha incorreta e correta, anexos, o calendário, a restauração e as opções de fechamento. Confirme que Cancelar mantém a edição, Salvar persiste e Descartar preserva a versão anterior. Retorne à janela inicial e feche o aplicativo no fim.

Para reconstruir o mesmo pacote, execute `CADERNO_BUILD_DIR=build/macos-arm64/mvp-20261222 scripts/build_macos_app.command --build-only` a partir da raiz. A reconstrução substitui os artefatos dessa pasta, portanto preserve o ZIP entregue se desejar comparar versões. O modo sem `--build-only` também executa o smoke gráfico empacotado.

Os commits, merges e pushes continuam sujeitos à autorização explícita. Os arquivos particulares e as alterações locais anteriores foram preservados.

## Consolidação do checkpoint — 2026-12-23

O usuário autorizou consolidar o MVP validado na noite de 22 de dezembro, incluindo este relatório e os testes. O identificador da fonte e o SHA-256 do ZIP referem-se à build efetivamente ensaiada. Seu manifesto preserva o HEAD anterior à consolidação, que era `40a5ab0`. A limpeza e atualização documental posteriores não alteram a fonte empacotada. Os artefatos e logs permanecem locais e ignorados pelo Git. O próximo trabalho está registrado no [TODO de integridade de segurança e impacto no macOS](Plano_do_projeto.md#todo--integridade-de-segurança-e-impacto-no-macos), ainda pendente de implementação e validação.

A suíte completa foi reexecutada após a organização, com backend real: **292 testes aprovados em 405,85 s**, sem falhas, erros ou skips. Evidências em `build/auditoria/mvp-20261222/pytest-checkpoint-20261223.xml` e `pytest-checkpoint-20261223.log`. A identidade da fonte e o SHA-256 do pacote continuaram correspondendo à build da noite anterior. O protótipo web obsoleto, a revisão histórica e outros 27 itens locais dispensáveis foram arquivados em `../Lixo/caderno-de-pensamentos-2026-12-23/`, sem exclusão definitiva. Foram preservados os artefatos executáveis e as evidências de validação.
