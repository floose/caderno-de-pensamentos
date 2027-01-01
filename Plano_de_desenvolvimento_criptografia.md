# Plano de desenvolvimento do banco criptografado

**Branch de origem do núcleo:** `feature/vault-encryption`. **Branch atual de integração:** `feature/ui-vault-integration`.
**Estado:** núcleo CPV1 e backup/restauração cifrados implementados; o backend real passou em round-trip com fixtures sintéticas e a UI na branch de integração usa sua fachada. Os probes PyInstaller arm64 passaram, incluindo troca de senha, cópia idêntica de ciphertext e restauração autenticada. Aceite físico completo do bundle principal, instalação limpa e outros gates de segurança continuam pendentes antes de dados pessoais.

Este é o roteiro de execução do núcleo criptográfico e das suas revisões. A especificação técnica única está em [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md). O plano cobre o armazenamento local de textos e imagens e a função que protege o arquivo inteiro com senha. O checkpoint de 2026-12-22, com 292 testes aprovados, tem relatório próprio. A candidata de 24 de dezembro é `mvp-sandbox-20261224`. A [integração do App Sandbox](RELATORIO_MVP_SANDBOX_2026-12-24.md) reúne 318 testes aprovados, os pareceres dos dois agentes e as pendências de aceite da GUI e memória. A implementação preservou CPV1, a política de senha e a separação entre o cofre e a interface.

## Auditoria criptográfica para fechamento do MVP

**Decisão de 2026-12-23:** o usuário considera a criptografia atual suficientemente robusta para uso pessoal. Manter CPV1, Argon2id, XChaCha20-Poly1305 secretstream, parâmetros da KDF, limites, compatibilidade e regras de senha vigentes. O trabalho criptográfico desta etapa consiste em verificar a implementação gerada com IA, identificar defeitos concretos e resolver os achados relevantes. O foco da implementação do MVP é a integração do App Sandbox. Ajustes estéticos da UI ficam para depois do fechamento.

### Evidência preliminar

- 20 testes selecionados de `tests/test_vault.py` passaram em 173,32 s, com 44 outros casos desmarcados. Cinco testes de `tests/test_ui_session_cleanup.py` passaram em 25,48 s. Os testes utilizaram PyNaCl real.
- Ensaio sintético adicional confirmou salt distinto para dois cofres criados, manutenção do salt e renovação do cabeçalho secretstream em 20 salvamentos consecutivos, renovação de ambos na troca de senha e reabertura autenticada.
- Confirmados o cabeçalho CPV1 versionado de 65 bytes, Argon2id com memória de 256 MiB e três passagens, paralelismo 1, salt de 16 bytes e chave de 32 bytes. A autenticação, o marcador final e o EOF são verificados antes de publicar o snapshot. O processo de salvamento grava frames cifrados e os backups copiam ciphertext. A revisão não reproduziu defeito criptográfico crítico. Liberar referências da chave e do plaintext continua diferente de garantir sua sobrescrita física.
- Logs locais em `build/auditoria/crypto-review-20261223.log` e `build/auditoria/session-cleanup-review-20261223.log`. A evidência preliminar complementa a suíte completa de 294 testes; a auditoria independente posterior está consolidada a seguir.

### Roteiro dos dois agentes

- [x] Fixar a versão analisada pelo hash do commit e pela identificação do conteúdo local, incluindo alterações ainda fora de commit. Entregar a mesma versão aos dois agentes, com acesso à especificação, ao código, aos testes e às evidências.
- [x] **Agente 1 — auditor técnico.** Comparar `src/caderno/vault/`, os pontos de integração da UI e o empacotamento criptográfico com a especificação CPV1 e a documentação das bibliotecas. Conferir KDF, geração de salt, inicialização dos streams, autenticação integral, tratamento de erros, buffers sensíveis, persistência atômica, backup/restauração, limites de recursos e dependências usadas. Identificar falhas, testes insuficientes e proteções cuja complexidade não se justifique pelo uso pessoal.
- [x] **Agente 2 — cético.** Produzir uma revisão independente antes de consultar as conclusões do primeiro agente. Tentar refutar as garantias por análise de código e testes sintéticos com backend real, incluindo corrupção, truncamento, adulteração, falhas de persistência e concorrência. Verificar se algum caminho expõe trecho do plaintext, credencial ou sessão antes da autenticação integral.
- [x] Consolidar divergências e pareceres, com arquivo/linha, gravidade, evidência reproduzível, impacto e correção proposta para cada achado. Somente alterações justificadas por achados concretos entram na etapa. Achados críticos/altos confirmados precisam ser resolvidos e revalidados antes do fechamento; registrar os demais conforme impacto e custo.
- [x] Reexecutar regressões com PyNaCl e conferir o runtime empacotado. Fluxos automatizados no container de prova, assinatura e inicialização do pacote principal aprovados. No aplicativo principal, o painel de autorização externa continua pendente de aceite físico.

### Parecer de 2026-12-24

Ambos os agentes aprovaram a persistência corrigida na fonte `mvp-sandbox-20261224`, sob o modelo de escritores cooperantes com diretório de locks comum. A análise cobriu aliases do APFS, primeira abertura concorrente, falhas de descritores e validação da revisão durante a cópia. O agente técnico aprovou sete testes finais; o cético aprovou oito e uma prova adicional de 600 aquisições concorrentes, sem sobreposição. A serialização pode divergir entre versões com diretórios temporários distintos. Fechar a versão antiga e quaisquer ferramentas externas antes de editar um mesmo cofre no Caderno. Detalhes, gravidade e limites no [relatório](RELATORIO_MVP_SANDBOX_2026-12-24.md).

## Histórico da recuperação e validação anterior — 2026-12-04

O hash da fachada limita o tamanho antes da leitura e também durante a leitura, protegendo a abertura/restauração contra arquivos acima do teto e crescimento após stat. A cifra, o formato e os orçamentos úteis/estruturais não foram alterados.

`tests/test_vault_recovery.py` passou com backend real: falhas de escrita de frame, fsync de arquivo, replace e fsync de diretório preservaram uma revisão autenticável e o estado correspondente da sessão. O probe `PYTHONPATH=src .venv/bin/python scripts/recovery_probe.py` passou seis checkpoints de SIGKILL em criação/salvamento. Antes de publicar, o destino anterior permaneceu intacto ou a criação ficou ausente; depois de publicar, a revisão nova reabriu. Resíduos eram ciphertext com permissão 0600, sem os marcadores sintéticos selecionados. Isso não comprova resistência a corte físico de energia.

A suíte do checkpoint passou 285 testes em 437,14 s, sem skips/xfails; o harness de auditoria ajustado depois passou 101 focados. O relatório final de 2026-12-04, `build/auditoria/events-final-pytest.xml`, registra **287 testes, zero falhas, erros ou skips, em 444,88 s**, com PyNaCl real. A retomada de 2026-12-22 confirmou a coleta dos mesmos 287 casos por módulo e nome, os 16 pins instalados e a correspondência do identificador de fonte atual com o da última build (hashes de `src/`, scripts, launcher e requirements; não inclui os testes). A suíte não foi executada novamente nessa retomada.

A reconstrução final `events-mvp` terminou com os probes sem GUI aprovados, conforme `events-build.log`. A inspeção em `events-build-verification.json` registra equivalência dos 11 módulos do aplicativo, 87 binários com arm64, ausência dos módulos retirados e nenhuma referência nativa externa inesperada. `events-extraction.json` registra PASS para 365 arquivos regulares, preservação dos symlinks e assinatura ad hoc verificada, com abertura gráfica ainda pendente. Em 2026-12-22, a pasta de build e o bundle extraído estavam ausentes; é necessário reconstruir e repetir essas verificações. Relatórios preservados em `build/auditoria/`.

O integrado preparado registra gravações Python e pesquisa marcadores no perfil sintético, inclusive antes de publicar/remover temporários e na varredura final. A cobertura se limita aos eventos Python e marcadores selecionados; I/O nativo e resolução de dir_fd ficam fora da observação. O relatório final gráfico ainda está ausente. Instalação limpa, interação física, auditoria de vulnerabilidades das dependências, revisão independente e piloto permanecem pendentes.

## Validação noturna da versão candidata — 2026-12-22

Os resultados e links dos artefatos estão no [`RELATORIO_MVP_2026-12-22.md`](RELATORIO_MVP_2026-12-22.md). A suíte inicial passou 287 testes. A suíte final ampliada passou **292 testes em 411,35 s**, com 120 casos de cofre/capacidade/recuperação e backend PyNaCl real, sem falhas, erros ou skips. Os quatro probes adversariais da revisão anterior foram repetidos e transformados em regressões da abertura e restauração: schema inválido autenticado, frames duplicados e reordenados e `TAG_FINAL` autenticado não vazio. Nenhum caso publica sessão ou destino. Uma regressão adicional com dois processos cooperantes concorrendo pelo mesmo arquivo confirmou que somente uma revisão é publicada e a sessão obsoleta é recusada. Os testes de falhas de I/O e interrupção por SIGKILL foram reexecutados na suíte completa.

O probe empacotado da candidata `mvp-20261222` aprovou criação, abertura, edição, troca de senha e backup/restauração. Argon2id no runtime empacotado teve mediana de 2,2101 s em três amostras e pico residente de 311.427.072 bytes do processo. O alerta de capacidade do cofre foi aprovado com Tk real tanto na fonte quanto no runtime empacotado; reabertura e preservação do arquivo e do rascunho foram verificadas. Os ensaios de UI fonte/empacotado passaram, inclusive autenticação, calendário, fechamento protegido e auditoria Python de gravações. Os dois relatórios de auditoria registraram zero destinos externos observados e zero arquivos com os marcadores pesquisados. A inspeção global de I/O nativo e resolução de `dir_fd`, instalação limpa, auditoria de vulnerabilidades e aceite físico continuam pendentes.

Os probes de capacidade empacotados foram repetidos fora do checkout, com texto e imagens a 100.000.000 bytes úteis e recusa do excesso de um byte, preservando o arquivo anterior. A abertura levou 4,12 s para texto e 3,74 s para imagens, com pico RSS do processo de 1,13 GB e 0,46 GB, respectivamente. Amostras únicas com fixtures sintéticas, sem promessa de tempo/memória da UI. A primeira compilação manual do probe de imagens omitiu `tests/fixtures/pixel.png`; a recompilação com `--add-data "$PWD/tests/fixtures/pixel.png:fixtures"` corrigiu o ensaio. Logs e medições estão no relatório da sessão.

O formato, a KDF, a cifra e os orçamentos CPV1 permanecem iguais. A única correção de comportamento desta sessão foi no script de empacotamento para normalizar o diretório de build relativo. A revisão independente global e a aprovação para dados particulares ainda não ocorreram.

## Limite útil e alerta antes da gravação — 2026-11-14

O usuário definiu **100.000.000 bytes úteis**, somando títulos/corpos UTF-8 e bytes originais das imagens. Estrutura e expansão JSON têm reserva separada de 10 MiB; o teto físico defensivo é 110.521.252 bytes. A reserva preserva todos os cofres antes válidos, cujo plaintext total cabia em 10 MiB; há regressão com manifesto canônico legado de 8 MiB. Permanecem 256 anexos e 8 MiB por imagem. A especificação atual está na decisão de arquitetura.

A API prepara/valida uma vez, antes de criar temporário. A UI distingue excesso útil, estrutural e de anexos, mostra os bytes exatos e bloqueia sem oferecer sobrescrita. Falha preserva o arquivo, a sessão e o editor; reduzir o conteúdo permite tentar novamente. Formato CPV1, Argon2id e secretstream permanecem iguais.

**Validação da fonte:** 263 testes passaram em 323,60 s, sem skips/xfails, com PyNaCl real. Cobrem 100 MB úteis de texto e imagens, recusa de 100.000.001 bytes, orçamentos UTF-8/estrutura, preservação/retry e compatibilidade legada. O caso direto de parser com whitespace valida bytes originais; não é, isoladamente, um teste de autenticação. Relatório local: `build/auditoria/100mb-final-pytest.xml`.

**Janela reproduzível:** `./testar_ui.command --limite` cria um cofre sintético próximo do teto, sem sobrescrever outro. A nota ativa é pequena; acrescente 300 letras e use `⌘S`: o alerta deve manter o rascunho e o arquivo anterior. Remova o excesso, faça uma edição pequena e salve novamente. A senha sintética é impressa pelo roteiro. O launcher normal não gera o arquivo grande.

**Build isolada:** `build/macos-arm64/capacity-100mb/dist/Caderno.app`; seus módulos de cofre/UI foram comparados à fonte. Ela não substitui a build padrão antiga. O probe empacotado abriu janela e alerta Tk reais: textos e botão visíveis (altura ajustada para 299 px), recusa preservando arquivo/rascunho, nova tentativa abaixo do teto salva e reaberta. A sessão foi ativada pela API no harness; não houve digitação física nem aceite completo do fluxo de senha/calendário.

**Medições consolidadas em 2026-11-15:** processos separados, sem carga de testes/build concorrente, com 100 MB úteis. Cada cenário criou, salvou, abriu e recusou 100.000.001 bytes sem alterar o arquivo. O runtime empacotado foi executado fora do checkout, sem `PYTHONPATH` apontando para a fonte.

| Runtime / conteúdo sintético | Criar | Salvar | Abrir | Pico RSS do processo |
|---|---:|---:|---:|---:|
| Fonte / texto | 4,70 s | 2,87 s | 5,93 s | 1,17 GB |
| Fonte / imagens | 5,24 s | 2,04 s | 5,12 s | 0,45 GB |
| Empacotado / texto | 4,53 s | 1,79 s | 5,66 s | 1,23 GB |
| Empacotado / imagens | 6,16 s | 2,29 s | 5,73 s | 0,47 GB |

São amostras únicas do ambiente testado; RSS inclui runtime, fixtures e verificações, não apenas a cifra nem a RAM normal da UI. Não extrapolar para outros Macs. Os PNGs sintéticos têm preenchimento para exercitar bytes armazenados, não custo de decodificação de imagens grandes. Resultados locais: `build/auditoria/100mb-{source,packaged}-{text,images}.json` e `100mb-packaged-ui.json` no mesmo diretório.

Reprodução na fonte: `PYTHONPATH=src .venv/bin/python scripts/package_capacity_probe.py --check text` (ou `images`/`ui`). No probe empacotado: `build/macos-arm64/capacity-100mb/probe-dist/CadernoCapacityProbe/CadernoCapacityProbe --check text` (ou `images`/`ui`). O cético concordou com a implementação específica de capacidade/alerta; **a aprovação global do MVP para dados pessoais permanece pendente**.

## Histórico da auditoria posterior — 2026-11-04

No baseline `47fa106`, a dupla desenvolvedor/cético (GPT 6.1 Sol High) executou a suíte completa: **209 testes passaram sem skips/xfails**, com backend real. Apesar disso, confirmou um defeito alto no núcleo: o escritor não verifica a soma de plaintext que o leitor limita a 10 MiB e pode substituir um arquivo válido por um cofre que não reabre. A coordenação repetiu a reprodução com texto e PNG sintéticos. As avaliações anteriores sem achados altos são registros históricos, superados por essa evidência. **Uso com dados particulares reprovado naquele checkpoint.** Relatório histórico arquivado e recuperável por `git show f3be2c0:REVISAO_SOL_HIGH.md`.

## Correção de capacidade CPV1 — 2026-11-08

- O usuário autorizou a correção e confirmou não ter criado/salvado cofres com a versão local de 100 MB. O patch anterior foi preservado em `build/auditoria/`; os limites documentados de 10 MiB de plaintext, 14 MiB de arquivo e 8 MiB de manifesto/anexos agregados foram restaurados.
- A preparação comum valida os bytes efetivamente serializados e o arquivo completo, incluindo frames e `TAG_FINAL`, antes de escrever. Excesso mantém arquivo, snapshot, fingerprint e material de chave anteriores; o parser limita os bytes originais, sem reserializar JSON. Formato, perfil KDF e UI permanecem iguais.
- Três regressões falharam como esperado no pacote isolado do baseline `47fa106`. `tests/test_vault_capacity.py` acrescenta 36 casos: reprodução com texto + PNG, fronteiras ±1 byte, UTF-8/escapes, limites de anexos, frames, preservação/retry, troca de senha e backup/restauração.
- O candidato revisado passou **245 testes em 280,24 s**, sem skips/xfails, com PyNaCl real. Os módulos Python aplicados à fonte foram conferidos contra esse candidato; após aplicação, os **36 testes de capacidade passaram em 69,50 s** na fonte principal. `git diff --check`, sintaxe e limite de 50 linhas por função alterada passaram. Relatórios locais: `build/auditoria/cpv1-candidato-pytest.xml` e `cpv1-fonte-regressoes.xml` no mesmo diretório.
- O cético concordou com a correção do achado alto específico. **Uso privado continuava reprovado naquele checkpoint:** MathText, eventos Tk, smoke/build atuais, aceite físico e demais gates globais estavam pendentes. MathText foi posteriormente retirado do MVP; os demais gates continuam. Esta etapa não os valida.

## Checagem histórica e retomada do MVP — 2026-11-08

A fonte atual passou **245 testes em 279,75 s**, sem skips/xfails, com PyNaCl real. O módulo extraído do `.app` existente ainda reproduz o defeito antigo de escrita/leitura; esse probe usou o backend instalado, não a janela/runtime completo do pacote. Confirmou-se também retenção de anexos/rótulos/cache matemático após Fechar base, em probe sem GUI; não houve demonstração de plaintext em disco ou exfiltração. Evidências locais em `build/auditoria/checagem-criterios-criptografia.md`.

O consenso para o MVP está em [`Plano_do_projeto.md`](Plano_do_projeto.md#sequência-para-mvp-com-dados-reais): **limpar sessão → estabilizar Tk → validar recuperação → auditar gravações/dependências → validar pacote/instalação → piloto com backup restaurado**. Posteriormente, o usuário retirou MathText e renderização/listagem de funções matemáticas do MVP; fórmulas passam a ser somente texto literal. A limpeza da sessão foi implementada na mesma etapa; passou a suíte de 268 testes na fonte e a inspeção da build isolada `session-mvp`. O roteiro Tk real `./testar_ui.command --sessao` continua sem PASS por interrupções da execução gráfica. Concluir esse ensaio e depois estabilizar eventos Tk e fechamento. Uso particular continua reprovado até cumprir os critérios de liberação; o registro inicial desta sequência era documental; as evidências novas estão no plano do projeto.

**Validação para os commits — 2026-11-14:** a suíte completa passou novamente com **245 testes em 280,84 s**, sem skips/xfails, com PyNaCl real, em cópia exata do índice preparado para o commit de correção. Código, 36 regressões e contrato foram validados juntos; memória e plano do MVP ficam em commit documental separado. Relatório local: `build/auditoria/commits-20261114-pytest.xml`. Essa validação não recompila nem aprova o `.app` existente.

## Resumo em linguagem simples

O programa organiza textos e imagens num arquivo e usa uma biblioteca pronta para cifrar o conteúdo e detectar alterações. A UI já se comunica com o núcleo por sua fachada pública; falta concluir a validação do ciclo integrado no `.app` atual.

PyNaCl 1.6.2 fornece o backend real; o checkpoint de 100 MB úteis acima substitui os limites do protótipo anterior. Enquanto o caderno está aberto, conteúdo e chave existem em memória. Os probes históricos de Argon2id e UI empacotada não validam automaticamente a build nova nem os critérios globais do MVP.

**Estado atual:** o núcleo, o backup byte a byte e a restauração para arquivo novo foram testados no runtime Python e na build arm64 deste Mac. O probe empacotado exercita backup feito antes de troca de senha, senha antiga, destino novo e preservação dos bytes. Falhas de persistência no app, instalação limpa e auditoria completa de gravação em claro continuam gates antes de dados pessoais.

**Nota da integração (2026-11-04):** este plano registra a validação do núcleo CPV1; não atesta o código mais recente da UI. Na branch `feature/ui-vault-integration`, o calendário foi implementado, passaram os 9 testes focados e depois a suíte completa de 209 testes, mas o smoke empacotado ainda não foi concluído. A build principal é anterior a essa alteração; reconstruir e validar novamente antes de usar dados particulares.

## Critério de validação do núcleo

O critério do núcleo é comprovar que uma fixture sintética de textos e imagem pode ser criada, aberta, editada, salva e reaberta como um único arquivo criptografado, e que senha errada, adulteração, truncamento e falha de gravação não entregam conteúdo parcial nem destroem uma versão válida. Esse critério passou no backend Python e nos probes da build atual arm64 com PyNaCl real e fixtures sintéticas. A janela principal foi iniciada em perfil temporário; cliques e digitação física no bundle principal ainda não foram exercitados.

## Limites de trabalho

- O limite original da etapa isolada era `src/caderno/vault/` e seus testes na branch `feature/vault-encryption`. A integração de UI foi autorizada posteriormente na branch `feature/ui-vault-integration`; o núcleo continua independente de Tkinter. A correção de capacidade foi autorizada e concluída; a memória do projeto registra o escopo e as próximas etapas.
- Manter a API independente da interface: `create_vault`, `open_vault` e `VaultSession`.
- Usar apenas conteúdo sintético de `tests/fixtures/`; nunca adicionar dados pessoais, senha, chave, plaintext de usuário ou cofre descriptografado ao repositório.
- Não implementar primitivas criptográficas próprias; mudanças de formato ou parâmetros devem ser registradas e criticadas antes de codificar.
- Não fazer commit, merge, rebase ou push sem autorização explícita.

## Etapas de desenvolvimento

### 1. Validar o caminho criptográfico real

- [x] Disponibilizar PyNaCl 1.6.2/libsodium no ambiente e confirmar as APIs por meio dos testes criptográficos reais.
- [x] Executar round-trip real das fixtures: criar e abrir o arquivo e comparar documento e bytes das imagens.
- [x] Conferir ausência de títulos, corpos, nomes de imagens e prefixos de bytes das imagens no ciphertext.
- [x] Testar rejeição de senha errada.
- [x] Testar em cofre real alteração do salt autenticado e de byte de ciphertext, truncamento, remoção integral do frame final, bytes extras e perfil KDF desconhecido; falhas autenticadas/estruturais não constroem sessão nem publicam snapshot.
- [x] Medir o pico de memória do processo no cenário de um milhão de palavras em Mac arm64.
- [x] Medir tempo e memória do Argon2id no runtime Mac arm64 disponível com `scripts/benchmark_argon2id.py`.
- [x] Medir no runtime PyInstaller atual: Argon2id MODERATE, 3 amostras, mediana 2,1689 s (2,1514–2,1776 s); pico RSS do processo 311.033.856 B, incluindo o runtime e não isolado da KDF. Medição repetida em 2026-10-31.
- [ ] Avaliar desempenho e memória em Macs mais lentos suportados quando houver alvo de distribuição.

**Saída da etapa:** round-trip, pico do processo, testes reais de falhas e benchmark inicial do Argon2id concluídos. O runtime PyInstaller arm64 também passou no probe de criação/abertura/salvamento e troca de senha, e o bundle principal iniciou em perfil sintético. Permanecem pendentes a interação física com o bundle principal e a avaliação em Macs mais lentos.

### 2. Fechar o contrato dos dados

- [x] Usar as fixtures existentes para documentar e validar o schema v1: coleções, textos, tags, datas UTC, favoritos e anexos.
- [x] Validar campos obrigatórios, tipos, IDs únicos, referências entre texto/coleção/anexo, datas e limites antes de persistir ou publicar um snapshot lido.
- [x] Garantir compatibilidade com imagens binárias sem Base64 e validar nome, MIME type, tamanho por anexo e agregado.
- [x] Adicionar testes para schema válido, campos/tipos inválidos, referências quebradas, IDs duplicados, datas, metadados binários divergentes, versão futura, JSON duplicado, entrada bytes-like e lista larga adversarial.

**Saída da etapa:** a camada de persistência recebe e devolve um snapshot coerente; JSON malformado ou schema inválido nunca vira estado parcialmente carregado. As duas fixtures existentes passam pelo schema sem migração.

`VaultSnapshot` exige texto nos metadados dos anexos e bytes/bytearray/memoryview nos dados; não faz coerção silenciosa com `str()`/`bytes()` de tipos arbitrários. Dados mutáveis bytes-like são copiados. O teste de complexidade rejeita a cardinalidade prevista antes de enfileirar a lista larga.

### 3. Fechar criação, salvamento e troca de senha

- [x] Testar `create_vault` real sem sobrescrever arquivo existente e com modo `0600`; simular chegada concorrente imediatamente antes do `os.link` real e confirmar preservação do destino e limpeza do temporário.
- [x] Testar `save`/reabertura com backend real: editar texto e metadado de imagem, salvar, fechar e comparar texto e bytes da imagem após reabrir.
- [x] Testar troca de senha, senha antiga rejeitada e senha nova aceita.
- [x] Simular falha real de `os.replace` durante `session.save`: arquivo anterior e snapshot permanecem intactos, reabertura confirma o conteúdo original e `.cpvault-*` é removido.
- [x] Testar sessão fechada (incluindo ausência de KDF na troca de senha), conflito de duas sessões reais e falha de `fsync` do diretório após substituição.
- [x] Inspecionar `src/caderno/vault/` e interceptar o replace real durante `session.save`: procurar marcadores sintéticos selecionados (senha, chave, título, corpo, nome e prefixo binário) no temporário antes do replace real. A inspeção do pacote não encontrou logging de conteúdo/segredos nem escrita de preferências/keyring; o benchmark imprime apenas métricas resumidas.

**Saída da etapa:** operações persistentes têm comportamento previsível diante de falhas; salvamento só é reportado como concluído após a substituição.

### 4. Revisão independente e correções

- [x] O agente cético revisou os testes do núcleo, os deltas de schema, adulteração, persistência e benchmark; as correções foram reavaliadas.
- [x] Achados e limites remanescentes foram registrados abaixo; não havia achado crítico/alto aberto naquele checkpoint; a auditoria posterior confirmou o defeito alto de limite total descrito acima.
- [x] Revisar KDF e rejeição pré-derivação, autenticação de stream, marcadores de plaintext no temporário, schema e atomicidade. As verificações são testes de protótipo, não prova formal nem auditoria completa do aplicativo.
- [ ] Concluir revisão global da integração UI + `.app`, dependências nativas e mensagens de erro. As features Markdown e backup/restauração foram revisadas separadamente pelo cético; aceite físico completo do app principal e instalação limpa seguem pendentes.

**Saída da etapa:** alcançada para o núcleo isolado no runtime Python testado; as revisões de Markdown e backup/restauração estão concluídas, mas o gate global de integração do `.app` permanece pendente.

### 5. Preparar integração, sem acoplar o núcleo à UI

- [x] Manter importações do pacote independentes de Tkinter/UI.
- [x] Validar offline o funcionamento do backend criptográfico pelo probe PyInstaller da build arm64 atual: criação, salvamento, reabertura, senha errada, troca e rejeição da senha antiga.
- [x] Implementar e testar a troca de senha no núcleo via `VaultSession.change_password`; desde a 1.4.5, a UI oferece **Alterar senha…**, que exige a senha atual. Registro anterior: a UI ainda não oferecia um fluxo para a pessoa solicitar essa troca.
- [ ] Manter docstrings nas APIs públicas e nas etapas criptográficas/de persistência críticas; explicitar propósito, contrato, falhas e garantias sem narrar cada linha.
- [x] Confirmar que PyNaCl/libsodium entra corretamente na prova inicial do `.app` macOS arm64.
- [x] Medir KDF e RSS máximo do processo na build atual empacotada; os resultados e limites estão registrados na etapa 1.
- [x] Integrar criar/selecionar/desbloquear base e salvar snapshots pela API; manter formato CPV1 fora da UI e mostrar mensagem genérica em qualquer falha de abertura. O probe empacotado cobre o ciclo sintético de notas pela UI.
- [x] Validar automaticamente no runtime empacotado criar/abrir/salvar/reabrir e senha errada/correta na UI; o probe de backend também cobre troca de senha. Interação física com o bundle principal continua pendente.

A UI já está integrada em fatias verticais na branch `feature/ui-vault-integration`, usando a fachada pública e fixtures sintéticas. Para o fechamento do MVP vigora o roteiro de auditoria por dois agentes acima. Dados pessoais continuam dependentes dos critérios atuais do [`Plano_do_projeto.md`](Plano_do_projeto.md).

## Papéis dos agentes

**Desenvolvedor:** nas etapas de implementação autorizadas, pode escolher detalhes internos e adicionar testes dentro dos limites da tarefa. Mudanças na especificação CPV1 exigem decisão registrada. Na auditoria de fechamento do MVP, o primeiro agente atua como auditor técnico e fornece seu parecer independente.

**Cético:** trabalha na mesma branch, mas não edita arquivos durante a revisão. Tenta refutar as garantias, testa cenários de falha e aponta lacunas mesmo quando a suíte passa.

**Ciclo:** desenvolvedor implementa um marco → cético revisa → desenvolvedor corrige → cético confirma. A coordenação relata o resultado; commit e integração continuam sob autorização da pessoa responsável.

## Estado de partida e API atual

- A fachada em `src/caderno/vault/` oferece `create_vault(path, password, snapshot)`, `open_vault(path, password)`, `restore_backup(source, destination, password)` e `VaultSession` com `snapshot`, `save`, `change_password`, `export_backup(destination)` e `close`.
- `tests/fixtures/cofre_exemplo.json` contém duas notas sintéticas para testes rápidos; `tests/fixtures/cofre_volume.json` contém cinco textos sintéticos de 5.000 palavras cada para teste de volume. `tests/fixtures/imagens/` é ignorada pelo Git e não é lida pela suíte automatizada.
- `tests/fixtures/pixel.png` é a fixture de imagem versionada usada pelo núcleo. Os testes de anexos e o smoke de UI também geram imagens sintéticas durante a execução; não usam a pasta local ignorada de imagens.
- O cenário original de 40 MB era exploratório; o requisito posterior é de 100 MB úteis e tem validação própria no checkpoint acima. As medições históricas de um milhão de palavras não devem ser extrapoladas para esse teto.
- O teste de volume cifra e reabre os cinco textos (25.000 palavras) e somente `pixel.png`; a pasta ignorada `tests/fixtures/imagens/` não participa da bateria.
- Checkpoints históricos: 190 testes após Markdown/backup; 200 testes e smoke empacotado após anexos; depois, 207 testes antes da refatoração do calendário para callbacks. A auditoria posterior passou a suíte completa de 209 testes, incluindo 9 de calendário, mas encontrou defeitos e lacunas apesar da suíte verde. O smoke empacotado permanece pendente. Detalhes e limites estão na memória. `tests/test_vault.py` inclui regressões de cópia byte a byte, autenticação da restauração, concorrência, symlinks, FIFO e durabilidade incerta.
- Escopo dessa verificação de privacidade: o teste sintético inspeciona o arquivo temporário imediatamente antes de `os.replace`, delega ao replace real e procura marcadores selecionados: senha sintética, chave em memória, título, corpo, nome de arquivo e os primeiros 32 bytes da imagem. A busca estática cobre apenas `src/caderno/vault/` e o benchmark: não há logging de conteúdo/segredos nem gravação de preferências/keyring; o benchmark imprime somente métricas resumidas. A senha só passa para derivação, chave/salt/snapshot ficam em memória e o temporário é o stream cifrado. Não é uma auditoria da UI ou da aplicação inteira.
- A bateria de volume gera as 200 notas em memória, cifra e reabre com PyNaCl real e compara o documento e o anexo PNG sintético. Isso valida amostras de teste, não o cenário hipotético de 5 milhões de palavras.
- `compileall` e `git diff --check` passaram após as mudanças de schema.
- A leitura acumula plaintext em memória até autenticar o stream completo, sob limites provisórios CPV1.
- Medição histórica do teste de um milhão de palavras: os limites daquela versão eram 8 MiB de manifesto/anexos agregados, 10 MiB de plaintext e 14 MiB de arquivo; foram substituídos pelo requisito de 100 MB úteis. O comando foi `/usr/bin/time -l env PYTHONPATH=src .venv/bin/python -m pytest -q -ra tests/test_vault.py::test_crypto_backend_roundtrips_one_million_words`: pico residente de **382.189.568 bytes (~364 MiB)** e `peak memory footprint` de **369.525.480 bytes (~352 MiB)**. Inclui runtime e dados, não é perfil isolado do `.app` nem valida o novo teto.
- O benchmark isolado está em `scripts/benchmark_argon2id.py`; uma execução anterior no Mac arm64, no runtime Python, teve cinco amostras com mediana 2,1086 s (2,0965–2,1296 s). RSS máximo do processo 289.931.264 B, baseline 21.233.664 B; o delta ~256,2 MiB é estimativa de alto nível e não uma alocação isolada da KDF. A build `.app` arm64 agora existe; os resultados atuais do runtime empacotado estão registrados acima.
- A revisão cética do núcleo encontrou lacunas médias de cobertura ponta a ponta. A execução de 2026-12-22 acrescentou regressões aprovadas para stream criptograficamente válido com schema inválido, reordenação/duplicação de frames, TAG_FINAL não vazio e concorrência de dois processos cooperantes. Os checkpoints por SIGKILL e falhas de I/O passaram novamente; ensaio de corte físico de energia segue pendente.

## Pendências sinalizadas após o teste de um milhão

- [x] Medir o pico de memória durante a criação e a abertura do cofre de um milhão de palavras no runtime Python.
- [ ] Repetir a medição do cenário de um milhão de palavras no runtime empacotado; o benchmark Argon2id já executado no bundle não cobre esse cenário de volume.
- [x] Testar salvamento real de alterações e reabertura do arquivo salvo; revisão cética sem achados bloqueadores.
- [x] Testar troca de senha real: senha nova abre o cofre, senha antiga é rejeitada e documento/anexos permanecem iguais.
- [x] Testar exportação/restauração sintética: bytes idênticos, ausência de plaintext, senha antiga, destino existente, sessão stale, symlink, FIFO, corrupção/truncamento, durabilidade incerta e callbacks de UI.
- [x] Exercitar exportação e restauração na janela Tk empacotada com perfil sintético restrito.
- [x] Testar adulteração de ciphertext/salt autenticado, cabeçalho com perfil desconhecido, truncamento, ausência do marcador final e bytes extras em arquivo cifrado real.
- [x] Medir Argon2id no Mac arm64 atual com script reproduzível.
- [x] Medir Argon2id no runtime `.app` arm64 atual: em 2026-10-31, três amostras, mediana de 2,1689 s. O RSS de pico inclui o processo inteiro, não isola a alocação da KDF.
- [ ] Avaliar o desempenho em Macs mais lentos suportados.

### Observações da revisão cética dos testes criptográficos e benchmark

- Registro da revisão anterior, superado quanto à ausência de achados altos pela auditoria Sol High: naquele checkpoint não havia achados críticos/altos abertos no núcleo isolado. O teste com spy parametriza KDF, stream, flags, opslimit e memlimit inválidos, e confirma que `_derive` não é chamado antes da rejeição.
- `InvalidVaultError` também pode surgir durante a validação de plaintext já autenticado (schema/registros/limites), não apenas antes da KDF. Essa classe não é prova nem deve ser comunicada como senha válida. A UI deve exibir mensagem genérica de falha de abertura para `InvalidVaultError` e `AuthenticationError`; ambos impedem publicação do snapshot. `AuthenticationError` não diferencia senha errada, adulteração autenticada, truncamento ou bytes extras.
- A revisão do benchmark não encontrou bloqueadores; comparações entre Macs devem incluir aquecimento e contexto térmico/energia. O script usa `resource` e é voltado a Unix/macOS.

Os registros de desempenho e pendências desta seção pertencem aos checkpoints anteriores. A liberação de dados pessoais segue os critérios atuais de fechamento do MVP descritos no plano do projeto.
