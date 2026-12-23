# Memória do projeto — Caderno de Pensamentos

Ponto de entrada para novas sessões. Antes de agir, leia `AGENTS.md`, as instruções da tarefa e confira Git/código. Atualizada em 2026-12-23.

## Produto e regras

- Aplicativo offline para macOS Apple Silicon (`arm64`, macOS 14+ como alvo), Python/Tkinter e distribuição `.app` PyInstaller. Cofre CPV1 local, Argon2id e XChaCha20-Poly1305 secretstream via PyNaCl/libsodium.
- Uso pessoal em um Mac e publicação planejada do código no GitHub. O projeto não será um produto comercial nem tem publicação na App Store como objetivo. A assinatura necessária ao App Sandbox local será validada no pacote. Notarização, requisitos da loja e distribuição ampla ficam fora do escopo atual.
- Limite confirmado: 100.000.000 bytes úteis de títulos/corpos UTF-8 e imagens, reserva estrutural de 10 MiB, até 256 anexos e 8 MiB por imagem. Formato e contratos na decisão de arquitetura.
- Escopo do MVP: criar/abrir/fechar cofres, notas, coleções, hashtags, favoritos, busca/filtros/ordenação/calendário, modo de foco, Markdown com fórmulas literais, imagens e backup/restauração. MathText, sincronização, colagem e backup automático ficam adiados.
- Responder em português. Qualquer commit, merge, rebase ou push exige autorização explícita. Preservar alterações locais e dados particulares. Usar exclusivamente fixtures sintéticas. Manter `src/caderno/vault/` independente da UI e atualizar `testar_ui.command` em mudanças de interface.
- **Dados pessoais ainda dependem do aceite global**, incluindo proteção dos arquivos do sistema, robustez, auditoria de dependências/gravações nativas, revisão independente, aceite físico e instalação limpa. Fechamento libera referências ao cofre, sem garantia de zeroização física.
- Decisão de fechamento do MVP em 2026-12-23: o usuário considera o CPV1 suficientemente robusto para o seu uso pessoal. Preservar algoritmos, formato, parâmetros, compatibilidade e regras atuais de senha. Priorizar a integração do App Sandbox ao aplicativo principal e uma auditoria independente do código criptográfico gerado com IA por dois agentes (um auditor técnico e um cético). Corrigir achados concretos conforme a sua gravidade. Ajustes estéticos da UI, atalhos adicionais de copiar/colar e otimizações opcionais ficam para depois do fechamento do MVP.

## Documentos vigentes

- [`AGENTS.md`](AGENTS.md) — regras obrigatórias de colaboração, implementação e segurança.
- [`Plano_do_projeto.md`](Plano_do_projeto.md) — escopo funcional, TODO de integridade do sistema e critérios de aceite.
- [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md) — especificação CPV1.
- [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md) — testes, medições e histórico do cofre.
- [`RELATORIO_MVP_2026-12-22.md`](RELATORIO_MVP_2026-12-22.md) — relatório da execução noturna, pacote e evidências.

A auditoria de 2026-11-04 (baseline `47fa106`) é histórica. Seu relatório foi arquivado fora do checkout e permanece recuperável por `git show f3be2c0:REVISAO_SOL_HIGH.md`. A correção do defeito de capacidade foi revisada e validada, MathText retirado e as lacunas de eventos Tk tratadas. Consultar os planos para evidência e histórico.

## Checkpoint do MVP — noite de 2026-12-22, consolidado em 2026-12-23

- Branch `feature/ui-vault-integration`. Suíte final **292 testes aprovados em 411,35 s, zero falhas, erros ou skips**, com backend real (120 de cofre/capacidade/recuperação e 172 de UI e componentes). Revalidada em 2026-12-23 após o arquivamento, **292 aprovados em 405,85 s**. Regressões de streams autenticados inválidos e concorrência de processos, seis checkpoints SIGKILL e falhas de persistência aprovados.
- PASS em sessão, integrado fonte/empacotado, launcher oficial `--integrado`, inicialização da fonte com última base, alerta real de limite e probes empacotados de 100 MB úteis de texto/imagens. Todas as janelas de teste foram fechadas. Auditoria Python com zero gravações externas observadas e zero marcadores pesquisados em plaintext. I/O nativo e resolução de `dir_fd` permanecem fora dessa cobertura.
- Candidata: `build/macos-arm64/mvp-20261222/dist/Caderno.app`, ZIP `build/macos-arm64/mvp-20261222/Caderno-MVP-arm64.zip`. Identificação da fonte `35c74006e6c856e058e50f79219275c72ccc1738c56dd4fbdb074a6bc40d9bf0`. Onze módulos equivalentes à fonte, 87 binários arm64 e extração conferida. Logs locais em `build/auditoria/mvp-20261222/`.
- O protótipo web anterior, revisão histórica, materiais privados e intermediários regeneráveis foram arquivados em `../Lixo/caderno-de-pensamentos-2026-12-23/`. Pacote candidato, probes, logs de auditoria e fontes/testes vigentes foram preservados. Materiais privados continuam fora do Git.

## Atualização visual do MVP — 2026-12-23

- Ícone fornecido pelo usuário em JPEG, convertido para o recurso quadrado `src/caderno/assets/icon.png`. O mesmo recurso é exibido na marca superior da interface e convertido para ICNS no empacotamento. O manifesto da build inclui o hash do recurso. A barra lateral deixou de exibir as opções estáticas Recentes, Favoritos, Configurações e a linha Todos os textos. Favoritar e filtrar notas por favorito, ordenação e coleções continuam funcionais.
- Candidata visual `build/macos-arm64/mvp-icon-20261223/dist/Caderno.app`, ZIP `build/macos-arm64/mvp-icon-20261223/Caderno-MVP-arm64.zip`. A suíte completa passou **294 testes em 432,35 s**, sem falhas, erros ou skips. Os ensaios Tk fonte/empacotado passaram, incluindo a imagem visível após reabertura, ausência das opções estáticas e auditoria Python. O pacote inclui PNG idêntico ao recurso e ICNS de 1024 × 1024 com os mesmos pixels. A extração do ZIP foi verificada (366 arquivos regulares) e o executável extraído iniciou e foi encerrado automaticamente. Evidências em `build/auditoria/mvp-icon-20261223/`; todas as janelas de teste foram fechadas. App Sandbox e aceite físico continuam pendentes.
- A pedido do usuário, foi criada uma segunda versão da marca com fundo e espaços negativos transparentes, utilizando ImageGen e preservando o rosto/cérebro como referência. O recurso vigente `src/caderno/assets/icon.png` é RGBA de 1024 × 1024. A versão branca foi preservada na build anterior e em `build/auditoria/mvp-icon-20261223/icon-opaque.png`. Nova candidata `build/macos-arm64/mvp-transparent-20261223/dist/Caderno.app` e ZIP correspondente. O ICNS contém os mesmos pixels RGBA do PNG, incluindo alpha. **294 testes aprovados em 828,66 s**, sem falhas, erros ou skips, com build/ensaios concorrentes. Ensaios Tk fonte/empacotado, auditoria Python, extração do ZIP (366 arquivos regulares) e inicialização do executável extraído passaram. Todas as janelas foram encerradas. Evidências em `build/auditoria/mvp-transparent-20261223/`.
- Atualização visual consolidada com autorização do usuário. Fonte da candidata transparente identificada por `56820d9f73b9abbd8a28739fead34772921fea2e42f8a506031873c593893216`; seu manifesto registra o HEAD `c8fc12d`, anterior à consolidação. O JPEG original permanece preservado como entrada local, e o recurso PNG efetivamente utilizado é versionado.

## Próximo trabalho — TODO de segurança e robustez

**Marco final do MVP:** integrar o App Sandbox ao bundle principal e demonstrar contenção efetiva, ausência de vazamentos de memória detectáveis nos cenários definidos e aprovação da auditoria criptográfica por dois agentes. O programa deve preservar arquivos, bibliotecas e aplicativos do sistema, inclusive nas operações de bibliotecas nativas e subprocessos. O MVP visual `mvp-transparent-20261223` (commit `3afabb1`, 294 testes aprovados) ainda não possui App Sandbox. A auditoria Python existente é parcial e a bateria prolongada de memória permanece pendente.

- [ ] 1. Prova de conceito de App Sandbox em build experimental isolada, com container próprio, permissões mínimas e verificação do sandbox efetivo. Primeiro ensaio aprovado em 2026-12-23; falta a conferência visual no Monitor de Atividade.
- [ ] 2. Comprovar bloqueio de gravações indevidas por chamadas nativas em alvos sintéticos, preservando integridade e permissões.
- [ ] 3. Integrar os fluxos do Caderno ao sandbox e auditar I/O nativo, preservando CPV1, backup, autorização explícita de arquivos e operação offline.
- [ ] 4. Testar vazamentos e robustez: 100 ciclos de abertura/fechamento, cofres de 1 a 100 MB, ensaio prolongado de até 8 h, memória Python/nativa, CPU e recursos residuais. Usar ferramentas disponíveis no macOS (`leaks`, `vmmap`, `sample`) e medir a tendência após aquecimento/fechamento.
- [ ] 5. Reexecutar regressões CPV1 e GUI (baseline de 294 testes), auditar dependências e validar a nova build, o ZIP e os fluxos físicos.
- [ ] 6. Realizar auditoria criptográfica por exatamente dois agentes, um auditor técnico e um cético independente, conforme o roteiro em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md#auditoria-criptográfica-para-fechamento-do-mvp). Resolver achados críticos/altos confirmados e consolidar os pareceres.
- [ ] 7. Produzir relatório final com os resultados da auditoria, contenção, memória, regressões e limites, conferir o pacote principal com App Sandbox e fechar o MVP. Retomar ajustes estéticos da UI depois.

Plano detalhado em [`Plano_do_projeto.md`](Plano_do_projeto.md#todo--integridade-de-segurança-e-impacto-no-macos). O trabalho ocorre no Mac atual, sem máquina virtual. Os ensaios usam exclusivamente dados/arquivos sintéticos e o Caderno roda sem privilégios administrativos. Não direcionar operações de escrita para arquivos reais do macOS.

### Primeira prova de App Sandbox — 2026-12-23

- Bundle experimental separado em `build/macos-arm64/sandbox-probe/dist/CadernoSandboxProbe.app`, identificador `org.caderno.sandbox-probe`. Assinatura ad hoc verificada com `codesign --verify --deep --strict`. Único entitlement: `com.apple.security.app-sandbox=true`. SIP ativo, execução como usuário comum.
- O processo confirmou seu home no container próprio. Um alvo sintético externo, gravável pelo usuário executor, teve a abertura por `os.open(..., os.O_WRONLY)` recusada com `EPERM` (1). Conteúdo e modo do arquivo preservados. A prova de bloqueio atual cobre apenas essa operação e esse alvo.
- Smoke Tk/CPV1 empacotado aprovado em duas execuções, incluindo criação, salvamento, reabertura, imagens, backup/restauração e encerramento da janela. Seis testes automatizados dos controles da prova aprovados. Manifesto final conferido, fonte `718e42fce3bc21d4ebe5a3d115ffbb449df58fd2ea410edb30ca431799c1a095`. Logs locais em `build/sandbox-probe-build.log` e `build/sandbox-probe-run.log`. A candidata principal continua sem App Sandbox; integração de destinos externos, demais operações de I/O, subprocessos, auditoria nativa e memória ainda pendentes.
- Reproduzir com `./scripts/build_sandbox_probe.command` e `.venv/bin/python -B scripts/run_sandbox_probe.py` no Terminal, como usuário comum. O executor cria um alvo sintético temporário, valida a assinatura e limita o processo a 180 segundos, encerrando-o em timeout.

### Revisão criptográfica preliminar — 2026-12-23

- Confirmados Argon2id v1.3 com 256 MiB, três passagens, paralelismo 1 e chave de 256 bits, salt aleatório de 16 bytes e XChaCha20-Poly1305 secretstream. CPV1 possui cabeçalho versionado e autenticado. A leitura valida o stream completo antes de publicar uma sessão. Temporários de salvamento são cifrados e backups copiam o arquivo cifrado.
- Reexecutados 20 testes criptográficos (173,32 s, 44 desmarcados) e cinco testes de liberação de sessão (25,48 s), todos aprovados com backend real. Ensaio adicional confirmou salts distintos na criação de dois cofres, cabeçalhos secretstream distintos em 20 salvamentos consecutivos, renovação de salt/cabeçalho na troca de senha e reabertura autenticada. Logs locais dos testes em `build/auditoria/crypto-review-20261223.log` e `build/auditoria/session-cleanup-review-20261223.log`.
- A revisão não reproduziu defeito criptográfico crítico. A liberação de referências em Python/Tk é testada, mas não garante sobrescrita física do plaintext ou da chave. Essa limitação permanece documentada. Não há tarefa de impor senha mais forte ou de reimplementar a criptografia. A auditoria por dois agentes ainda está pendente.

## Retomada prática

- `./testar_ui.command`: testes focados e janela sintética restrita. `--sessao`, `--integrado` e `--limite` exercitam sessão, fluxo completo e capacidade. Fechar todas as janelas de teste; registrar falhas e continuar tarefas recuperáveis. Consultar o usuário diante de problema grave que exija decisão.
- `PYTHONPATH=src .venv/bin/python -m pytest -q -ra`: suíte completa com backend real.
- `CADERNO_BUILD_DIR=build/macos-arm64/<nome> scripts/build_macos_app.command --build-only`: reconstrução isolada (sem GUI). O modo padrão inclui smoke empacotado. A identidade depende de hashes da fonte e dos pins; o manifesto registra também o HEAD na build. Evidências locais ficam em `build/`, ignorado pelo Git.
