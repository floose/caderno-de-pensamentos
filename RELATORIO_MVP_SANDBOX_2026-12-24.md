# Relatório de integração do App Sandbox — 2026-12-24

## Escopo e pacote

Trabalho para fechar o MVP de uso pessoal, conforme `MEMORIA_DO_PROJETO.md`. A prova inicial e o planejamento foram consolidados no commit `7ff31cb`. A candidata principal está em `build/macos-arm64/mvp-sandbox-20261224/dist/Caderno.app`, identificador `org.caderno.pensamentos`. O manifesto identifica a fonte por `1aa8dc69bb3e4f474740d6822ba1a4fcfb0bcf804079b782361c02d769cae168`. A build registra o HEAD `7ff31cb` e inclui mudanças locais posteriores, identificadas pelos hashes da fonte.

- A distribuição `Caderno-MVP-arm64.zip` tem 21.944.535 bytes e SHA-256 `65e06eb39a430c96bc3c09dc0b22c7c9c8a01146c465895a3c8dc618e96190e8`.
- A extração foi conferida com 366 arquivos regulares idênticos e 76 links preservados. Os dois bundles passaram em `codesign --verify --deep --strict`. O principal extraído iniciou em perfil sintético sem variáveis do ambiente Python de desenvolvimento. Seu processo foi encerrado automaticamente.
- Os entitlements do aplicativo são `com.apple.security.app-sandbox` e `com.apple.security.files.user-selected.read-write`. Cofres privados ficam em `Cofres` no container; preferências usam o container. A escolha de pasta pelo painel nativo do macOS concede acesso à pasta e seus descendentes, necessário para publicação atômica no mesmo diretório. A última pasta externa é solicitada novamente na reabertura automática após reiniciar, sem armazenar um bookmark persistente de autorização. A importação de imagem pede a seleção do arquivo individual. O entitlement concede leitura e escrita sobre a seleção. O importador usa somente leitura. A seleção do Caderno recusa caminhos de sistema, bibliotecas, bundles, pastas ocultas e symlinks. Para uso pessoal, escolher uma pasta dedicada aos cofres e backups.
- Referência técnica: [acesso a arquivos pelo App Sandbox](https://developer.apple.com/documentation/security/accessing-files-from-the-macos-app-sandbox).

## Auditoria criptográfica independente

O auditor técnico e o cético revisaram a baseline `7ff31cb` separadamente. Confirmaram a adequação de Argon2id e XChaCha20-Poly1305 secretstream, cabeçalho CPV1, autenticação integral, temporários cifrados e backup/restauração. A política de senha e os parâmetros criptográficos permanecem os vigentes.

| Gravidade atribuída | Achado confirmado | Correção e revalidação |
|---|---|---|
| Alta | Locks distintos para aliases de caixa/Unicode no APFS, permitindo que duas sessões reportassem gravação bem-sucedida e uma revisão fosse perdida. | Lock estável por dispositivo/inode do diretório e basename normalizado NFD, casefold, NFC. Duas sessões passaram a serializar a gravação, com uma revisão autenticável e erro de concorrência na outra. O cético confirmou aliases gregos e firmlinks, inclusive após replace. |
| Média | Descritor residual se flock falha. | Fechamento explícito do descritor ao propagar a falha. Regressão adicional confirmou ausência de descritor residual quando o diretório do cofre desaparece. |
| Média/baixa | Um escritor externo não cooperante pode modificar e reverter a origem durante a cópia, sem mudar os fingerprints anterior e posterior. | Leitura limitada de arquivo regular, com hash dos bytes copiados comparado ao fingerprint esperado antes de publicar. Probes de backup e restauração recusaram a cópia alterada, sem destino ou temporários residuais. |

O auditor técnico passou cinco testes de referência e seis de revalidação. O cético passou oito testes iniciais, seis de revalidação de backup/lock e sete finais, além de probes independentes de salt, cabeçalhos, aliases e falhas. Os pareceres finais são favoráveis ao CPV1 no modelo de uso pessoal/cooperante. Permanecem as limitações já documentadas de rollback, escritores externos não cooperantes e ausência de garantia de sobrescrita física de segredos no runtime Python/Tk.

### Regressão de primeira abertura do lock — 2026-12-24

A falha intermitente da primeira suíte foi reproduzida no APFS com dois processos disputando a criação do mesmo lock. Em 300 pares houve 280 falhas de abertura com `ENOENT` fora do ambiente restrito do executor. A falha ocorria antes da gravação. A criação agora usa `O_CREAT | O_EXCL`, reabrindo o lock já publicado somente diante de `EEXIST`, com proteção contra symlinks em ambas as operações. O teste de regressão falhou antes da correção. A repetição com dois processos e 300 pares de abertura após a correção produziu 300 locks e zero falhas, e duas threads disputaram 50 nomes e observaram o mesmo inode em cada par.

O auditor técnico revalidou a correção da primeira abertura com sete casos e verificou a rejeição de links. O cético aprovou oito casos e 600 aquisições concorrentes por quatro processos, sem sobreposição ou descritor residual. Ambos conferiram a fonte da candidata. A serialização exige um diretório de locks comum. O cético confirmou que dois diretórios temporários distintos permitem locks independentes. Feche outras versões do Caderno e ferramentas de linha de comando antes de editar um mesmo cofre no pacote sandboxed.

Diagnóstico das falhas de persistência e testes de regressão em `src/caderno/vault/api.py` e `tests/test_vault_lock_integrity.py`. Referências duráveis: `_open_lock_file`, `_lock`, `_copy_ciphertext_new` e `_copy_verified_bytes`.

## Contenção e funcionalidade

| Ensaio | Resultado |
|---|---|
| Assinatura e entitlements do pacote principal e da prova | PASS |
| Home do container exclusivo | PASS |
| Abertura para escrita, truncamento, rename, unlink e chmod fora do container | PASS, recusados pelo macOS com EPERM |
| setxattr nativo, truncamento por symlink e caminho relativo | PASS, recusados com EPERM |
| Tentativa de criar arquivo externo por subprocesso | PASS, recusada |
| Bytes, modo, atributos e listagem do alvo sintético após os ensaios | PASS |
| Roundtrip empacotado, troca de senha, backup/restauração | PASS |
| GUI empacotada no container, notas, imagens, Markdown, busca, coleção, backup/restauração e encerramento | PASS |
| Inicialização do bundle principal extraído, em perfil sintético | PASS |
| GUI integrada da fonte com auditoria de eventos Python | PASS, zero escritas externas observadas e zero arquivos com os marcadores de conteúdo em claro pesquisados |
| Autorização real da pasta externa, escolha de imagem e conferência no Monitor de Atividade | Pendente de aceite físico |

O ensaio integrado do container usa `CadernoSandboxProbe.app` com os mesmos dois entitlements do produto e substitui a escolha interativa de caminhos por arquivos sintéticos. O ensaio do executável de distribuição verificou assinatura, inicialização e permanência da janela. A autorização externa depende do painel nativo e deve ser confirmada na versão distribuída. A auditoria Python da fonte não cobre a resolução de `dir_fd` nem todas as bibliotecas nativas.

A observação global via `fs_usage` não foi executada porque o utilitário requer autorização administrativa e não havia autenticação disponível. Os ensaios de chamadas nativas e subprocesso foram realizados pela aplicação como usuário comum, usando somente alvos sintéticos. A cobertura de I/O nativo corresponde às operações ensaiadas. A seleção de uma pasta concede acesso de leitura e escrita pelo macOS a toda a subárvore. A validação de caminhos do aplicativo é adicional ao grant do sistema. O acesso permitido a uma seleção persiste na sessão do processo e pode ser mais amplo que o arquivo efetivamente editado.

### Dependências

Consulta aos 16 pins Python via [API OSV](https://google.github.io/osv.dev/post-v1-querybatch/), com verificação TLS, encontrou um aviso moderado em Pillow 13.0.0, [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). O defeito afeta operações de divisão/módulo inteiros em ImageMath. O Caderno utiliza Pillow para decodificar formatos raster permitidos, criar miniaturas e converter cores, sem utilizar ImageMath. O aviso não apresenta versão corrigida à data da consulta. Os outros 15 pins não retornaram avisos. `pip check` passou. A análise não cobre toda vulnerabilidade desconhecida ou todos os componentes nativos do macOS.

### Inventário de arquivos e acessos

| Componente | Rotas e operações |
|---|---|
| PyInstaller, Tk, Pillow e PyNaCl | Leitura dos módulos, recursos e bibliotecas empacotadas e das bibliotecas de sistema necessárias. Os dados CPV1 e o processamento de imagens usam os buffers do processo. |
| CPV1 e backups | Cofres e destinos escolhidos, temporário privado no diretório de destino, link exclusivo para criação, substituição atômica no salvamento e sincronização do diretório. A autorização da pasta permite publicar no mesmo volume. |
| Locks e preferências | Locks em área temporária privada do perfil de execução. Preferências gravadas no container com caminho da última base em JSON, sem senha. O nome desse arquivo de cofre pode revelar metadados. |
| Imagens | Leitura limitada do arquivo escolhido no painel nativo. O conteúdo é incorporado ao snapshot cifrado. |
| Processo auxiliar | O controle usa um filho para comprovar a recusa de criação de arquivo sintético. O fluxo funcional offline opera sem shell para gerenciar cofres. |

## Testes de robustez e memória

O primeiro ensaio, com a fonte de 23 de dezembro, alternou 1, 10, 50 e 100 MB úteis em 100 ciclos no mesmo processo sandboxed, com widgets Tk reais, edição, imagens, preview, gravação e fechamento. Mediu RSS atual por proc_pidinfo, pico via getrusage e alocação Python via tracemalloc após coleta. **100 ciclos concluídos e janela destruída em 563,73 s** (65 com 1 MB, 25 com 10 MB, cinco com 50 MB e cinco com 100 MB). O tempo inclui o ciclo de UI, sob carga concomitante dos ensaios, e exclui a preparação dos cofres.

| Ciclo | RSS pós-fechamento (MiB) | Python rastreado (KiB) |
|---:|---:|---:|
| 20 | 642,23 | 651,69 |
| 40 | 283,56 | 664,92 |
| 60 | 229,59 | 671,42 |
| 80 | 312,16 | 674,91 |
| 100 | 230,44 | 677,90 |

O pico residente foi de 1.493,16 MiB. O RSS variou e terminou abaixo do primeiro bloco; as alocações Python cresceram aproximadamente 26 KiB entre os ciclos 20 e 100, com incrementos decrescentes. As sessões e referências de imagens foram liberadas em cada fechamento. A medição fornece evidência de ausência de crescimento importante e cumulativo no cenário, com retenção residual pequena a investigar se crescer em ensaios posteriores.

`leaks` e `vmmap` foram utilizados no bundle principal recém-aberto (cinco blocos e 1.760 bytes identificados) e no processo de memória em dois momentos durante o ensaio (22 blocos e 27.632 bytes em ambas as medições, com os mesmos blocos e endereços). A maior parte do acréscimo refere-se a objetos nativos de fonte NSCTFont. Não foi observado aumento desses vazamentos entre as duas medições do mesmo processo. A ausência absoluta de vazamentos nativos não foi demonstrada; esses resíduos são uma limitação concreta do aceite e devem constar no parecer. O ensaio de 100 ciclos foi concluído; o teste de permanência de até oito horas não foi executado.

### Segunda bateria com o núcleo final — 2026-12-24

A prova separada de memória foi reconstruída com a fonte que integra a candidata final e os mesmos dois entitlements, em container descartável de teste. Foram concluídos mais **100 ciclos em 288,16 s**, com a mesma distribuição de tamanhos. O pico de RSS foi de 1.344,48 MiB. A janela foi destruída e o processo saiu normalmente.

| Ciclo | RSS pós-fechamento (MiB) | Python rastreado (KiB) |
|---:|---:|---:|
| 20 | 251,19 | 653,26 |
| 40 | 250,50 | 669,93 |
| 60 | 245,62 | 677,39 |
| 80 | 246,47 | 680,30 |
| 100 | 230,20 | 683,22 |

A contagem permaneceu em 5 imagens Tcl e 231 comandos Tk após todos os fechamentos. Entre os ciclos 20 e 100, a variação do Python foi de 29,96 KiB. As maiores diferenças rastreadas incluíram formatação de datas, decodificação JSON, renderização Markdown e Pillow. As medições com `leaks` nos ciclos 1, 20 e 80 mostraram 16 blocos e 16.960 bytes. A amostra do ciclo 96 indicou 31 blocos e 28.944 bytes. Como o processo continuava trabalhando durante a coleta, fizemos um ensaio complementar com pausas após o fechamento. A medição do RSS ocorre após a coleta de objetos Python. O RSS inclui o alocador do processo e os componentes nativos.

### Diagnóstico com pausas após cada medição selecionada

O modo `--diagnostico` de `tests/sandbox_memory_probe.py` executou 20 ciclos adicionais de 1 MB em 84,83 s com pausas de dez segundos após coleta nos ciclos 0, 1, 10 e 20. A ferramenta `leaks` com histórico de pilhas registrou cinco blocos (1.776 bytes) antes da primeira abertura e **24 blocos (17.952 bytes) em cada medição nos ciclos 1, 10 e 20**. As pilhas mostram chamadas Tk de criação e medida de fontes (`Tk_AllocFontFromObj`, `Tk_MeasureChars`) seguidas por CoreText e cache de glifos. Outros blocos alcançam inicialização de eventos e runtime Python. O controle independente de Tk simples reproduziu somente o patamar inicial.

**Parecer em 2026-12-24:** as operações repetidas concluíram com liberação da sessão e sem aumento do número de comandos e imagens. Em repouso, as alocações nativas residuais permaneceram constantes nas três medições após a primeira abertura. O requisito estrito de zero vazamentos detectados permanece em aberto. As amostras durante atividade e as realizadas em repouso foram colhidas em execuções com instrumentação e tamanhos diferentes. O ensaio de oito horas e o rastreio global de I/O permanecem pendentes.

A análise de pilhas usa o rastreamento de alocações nativas apenas no bundle de diagnóstico. Isso altera a instrumentação, então os totais de execuções distintas são apresentados separadamente. No ciclo 0 o controle com Tk, sem importar nenhuma função do Caderno, já apresentava resíduos próximos aos de inicialização do pacote principal. A pilha das alocações extras de fonte do editor inclui o ciclo de configuração de widgets e medição de texto (`Tk_AllocFontFromObj`, `Tk_MeasureChars`, `CTFontCreateWithFontDescriptor`, `TFont::InitASCIIDataCache`). A estabilidade das medições em repouso indica um custo da inicialização desse fluxo gráfico, ainda classificado como vazamento por `leaks`. O mapa de alocação Python registra o maior incremento em `ui.py` na formatação de datas, além de alocações de JSON, Markdown e Pillow.

### Controle de inicialização em Tk

O teste `tests/sandbox_tk_control.py` utiliza somente Tk e fontes nativas. Compilado com PyInstaller como `org.caderno.tk-control` e assinado com `scripts/sandbox_app.entitlements`, repetiu 100 vezes o ciclo de criar, renderizar e destruir um campo de texto. Em 0, 10 e 100 ciclos, `leaks` detectou os mesmos cinco blocos e 1.760 bytes. A tentativa de exibir novamente a janela em toda iteração excedeu o tempo do observador e o executor a fechou. O controle final exibiu brevemente a janela nos ciclos 1, 10 e 100 e foi encerrado automaticamente.

## Regressões

A primeira execução completa da suíte registrou 307 casos aprovados e dois reprovados. Um caso correspondia à regra anterior que vedava o seletor nativo, modificada pela integração do sandbox. Foi atualizado para testar a nova regra e a preservação do fluxo da fonte. O outro caso foi uma falha de abertura do lock num subprocesso durante a execução concorrente. A repetição focada passou seis testes, incluindo concorrência real. A suíte de 23 de dezembro passou em seguida nos 312 casos com o backend real, em 805,89 s. O ensaio adicional de concorrência em 24 de dezembro permitiu reproduzir e corrigir a falha intermitente do lock. Na candidata corrigida, **318 testes passaram em 419,70 s, sem erros, falhas ou skips**. O grupo inclui os casos do seletor de imagens, reautorização na reabertura e primeira criação de lock concorrente.

## Reprodução e aceite local

O pacote é assinado localmente para testes em Apple Silicon e ainda depende de aceite para dados pessoais. O painel nativo é usado antes do diálogo de nomes do Caderno em operações sobre cofres e backups. A permissão de pasta pode alcançar mais de um arquivo, inclusive subdiretórios. Para reduzir a exposição, prefira uma pasta dedicada. As imagens importadas usam seleção individual e leitura pelo Caderno. O seletor interativo da prova empacotada é substituído por rotas sintéticas no container. Essa automação cobre o editor, a cifra e a persistência interna. O teste externo em uma pasta efetivamente escolhida permanece pendente.

Execute na raiz do repositório, com o ambiente de desenvolvimento instalado:

```sh
CADERNO_BUILD_DIR=build/macos-arm64/mvp-sandbox-20261224 scripts/build_macos_app.command --build-only
CADERNO_SANDBOX_BUILD_DIR=build/macos-arm64/mvp-sandbox-20261224/ui-smoke .venv/bin/python -B scripts/run_sandbox_probe.py --mvp
PYTHONPATH=src .venv/bin/python -B -m pytest -q -ra
./testar_ui.command --sandbox
```

Para o último comando, siga este roteiro:

1. O Terminal indicará a pasta sintética. Abra o Monitor de Atividade e confira a coluna Sandbox do processo Caderno. Ao criar uma base, autorize somente a pasta indicada. Escolher outra pasta deve gerar a recusa do perfil sintético. Cancele o seletor para confirmar que a sessão é preservada.
2. Escolha um nome de teste terminado em `.cpv`, defina uma senha exclusivamente sintética e crie uma nota. Anexe `amostra.png` pelo seletor nativo de arquivo. Verifique a miniatura após salvar, fechar e reabrir o cofre. Exporte o backup e restaure para outro nome na mesma pasta. Confira as duas bases. Feche a janela do Caderno.
3. Para testar o reinício no mesmo perfil, rode os comandos abaixo na raiz do projeto e cole o caminho sintético impresso na primeira etapa. O aplicativo deve solicitar a pasta externa antes do desbloqueio. Cancelar deve manter a base fechada. Reabra manualmente, confirme o conteúdo sintético e feche todas as janelas de teste.

```sh
printf 'Perfil sintético da primeira etapa: '
read -r perfil
CADERNO_UI_TEST_PROFILE="$perfil" \
CADERNO_CONFIG_DIR="$HOME/Library/Containers/org.caderno.pensamentos/Data/$(basename "$perfil")" \
build/macos-arm64/mvp-sandbox-20261224/dist/Caderno.app/Contents/MacOS/Caderno
```

O launcher cria um perfil diferente em cada execução. Guarde o caminho apenas durante o ensaio. A instalação limpa em outro ambiente, a inspeção física do painel e a conferência visual do Monitor de Atividade seguem em aberto. Guardar as cópias em locais separados e testar a restauração antes da migração de dados pessoais.

### Evidências locais

Os logs em `build/auditoria/` ficam fora do versionamento. O relatório consolida somente métricas e alvos sintéticos sanitizados.

- Build e regressões: `mvp-sandbox-rebuild-20261224.log`, `mvp-sandbox-20261224-package.json`, `mvp-sandbox-20261224-gui.log`, `mvp-sandbox-20261224-pytest.log` e `mvp-sandbox-source-ui.writes.json`.
- Falhas iniciais e resolução: `mvp-sandbox-pytest.log`, `mvp-sandbox-concurrency-retry.log`, `mvp-sandbox-final-pytest.log`, `mvp-race-before.log` e `mvp-sandbox-concurrency-stress.log`.
- Memória: `mvp-memory-run.jsonl`, `mvp-memory-final-20261224.jsonl`, `mvp-memory-diagnostic-run.jsonl`, `mvp-memory-diagnostic-*-leaks.log`, `mvp-memory-final-*-leaks.log`, `mvp-memory-final-*-vmmap.log`, `mvp-memory-final-20-sample.log`, `mvp-tk-control-mapped-*-leaks.log` e referências da inicialização.
- Dependências e observação de I/O: `mvp-sandbox-osv-response.json` e `mvp-sandbox-fs-usage.log`. A primeira consulta OSV via Python falhou na verificação de certificados. A repetição com o cliente TLS do sistema foi concluída e preservou a validação de certificado.

### Reprodução das medições de memória

Monte somente na área de provas, a partir da raiz do projeto. O observador externo usa `leaks <pid>` e `vmmap -summary <pid>` no PID deste processo, em terminais separados. Use `--diagnostico` para observar em repouso e execute sem argumentos para a bateria de 100 ciclos. Os dois modos fecham o processo e a janela no final.

```sh
WORK=build/macos-arm64/ensaio-memoria
.venv/bin/python -B -m PyInstaller --onedir --windowed --name CadernoMemoryProbe \
  --osx-bundle-identifier org.caderno.memory-probe --paths "$PWD/src" --paths "$PWD/scripts" \
  --add-data "$PWD/src/caderno/assets/icon.png:caderno/assets" --collect-all nacl --collect-all cffi \
  --exclude-module numpy --exclude-module matplotlib --distpath "$WORK/dist" \
  --workpath "$WORK/work" --specpath "$WORK/spec" tests/sandbox_memory_probe.py
codesign --force --sign - --entitlements scripts/sandbox_app.entitlements "$WORK/dist/CadernoMemoryProbe.app"
codesign --verify --deep --strict "$WORK/dist/CadernoMemoryProbe.app"
MallocStackLogging=1 "$WORK/dist/CadernoMemoryProbe.app/Contents/MacOS/CadernoMemoryProbe" --diagnostico
```

## Conclusão em 2026-12-24

A candidata assinada está pronta para testes locais com dados sintéticos. Os dois agentes aprovaram a persistência CPV1 corrigida, e todos os 318 testes passaram. A liberação de dados particulares permanece condicionada à avaliação dos resíduos nativos, dos limites de monitoramento e do aceite físico documentado. Os ajustes estéticos ficam para a etapa posterior.
