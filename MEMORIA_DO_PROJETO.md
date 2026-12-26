# Memória do projeto — Caderno de Pensamentos

Ponto de entrada para novas sessões. Antes de agir, leia `AGENTS.md`, as instruções da tarefa e confira Git/código. Atualizada em 2026-12-24.

## Produto e regras

- Aplicativo offline para macOS Apple Silicon (`arm64`, macOS 14+ como alvo), Python/Tkinter e distribuição `.app` PyInstaller. Cofre CPV1 local, Argon2id e XChaCha20-Poly1305 secretstream via PyNaCl/libsodium.
- Uso pessoal em um Mac e publicação planejada do código no GitHub. O projeto não será um produto comercial nem tem publicação na App Store como objetivo. A assinatura necessária ao App Sandbox local será validada no pacote. Notarização, requisitos da loja e distribuição ampla ficam fora do escopo atual.
- Limite confirmado: 100.000.000 bytes úteis de títulos/corpos UTF-8 e imagens, reserva estrutural de 10 MiB, até 256 anexos e 8 MiB por imagem. Formato e contratos na decisão de arquitetura.
- Escopo do MVP: criar/abrir/fechar cofres, notas, coleções, hashtags, favoritos, busca/filtros/ordenação/calendário, modo de foco, Markdown com fórmulas literais, imagens e backup/restauração. MathText, sincronização, colagem e backup automático ficam adiados.
- Responder em português. Qualquer commit, merge, rebase ou push exige autorização explícita. Preservar alterações locais e dados particulares. Usar exclusivamente fixtures sintéticas. Manter `src/caderno/vault/` independente da UI e atualizar `testar_ui.command` em mudanças de interface.
- **Dados pessoais ainda dependem do aceite global**, incluindo proteção dos arquivos do sistema, robustez, auditoria de dependências/gravações nativas, revisão independente, aceite físico e instalação limpa. Fechamento libera referências ao cofre, sem garantia de zeroização física.
- Decisão de fechamento do MVP em 2026-12-23: o usuário considera o CPV1 suficientemente robusto para o seu uso pessoal. Preservar algoritmos, formato, parâmetros, compatibilidade e regras atuais de senha. Priorizar a integração do App Sandbox ao aplicativo principal e uma auditoria independente do código criptográfico gerado com IA por dois agentes (um auditor técnico e um cético). Corrigir achados concretos conforme a sua gravidade. Ajustes estéticos da UI, atalhos adicionais de copiar/colar e otimizações opcionais ficam para depois do fechamento do MVP.

## Documentos vigentes

- [`RELATORIO_MVP_SANDBOX_2026-12-24.md`](RELATORIO_MVP_SANDBOX_2026-12-24.md) — candidata sandboxed vigente, auditoria, memória, validação do ZIP e aceite físico.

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

## Candidata do MVP com App Sandbox — 2026-12-24

A candidata atual é [`Caderno.app`](build/macos-arm64/mvp-sandbox-20261224/dist/Caderno.app). O [relatório de integração](RELATORIO_MVP_SANDBOX_2026-12-24.md) identifica o ZIP, a assinatura e os resultados reproduzíveis. A baseline das mudanças é `7ff31cb`. A candidata visual anterior `mvp-transparent-20261223` (294 testes) tinha assinatura ad hoc sem App Sandbox.

- [x] Prova de conceito e integração do App Sandbox ao executável principal, com assinatura ad hoc, container privado e acesso de leitura e escrita a destinos escolhidos pelo usuário. O diretório privado padrão é `Cofres` no container. Nova autorização em cada reabertura externa. Imagens recebem seletor nativo de arquivo individual. O macOS concede acesso à pasta inteira quando se autoriza uma pasta; usar uma pasta dedicada. A candidata tem dois entitlements, sem rede e sem exceções amplas.
- [x] Prova empacotada de mesma política confirmou recusas nativas e por subprocesso em alvos sintéticos, preservando bytes, modo e atributos. Abrir/criar, salvar, desbloquear, imagens, backup/restauração e encerramento passaram no container da prova. A GUI da fonte passou na auditoria Python de eventos e marcadores selecionados. O painel nativo de autorização externa ainda requer teste físico.
- [x] Dois agentes concluíram a auditoria CPV1 e aprovaram as correções de persistência. Resolvidos aliases de nome no APFS, falha de aquisição do lock, corrida de primeira abertura e integridade dos bytes copiados antes da publicação. Usar só a versão atual para editar um cofre. A coordenação de escritores pressupõe o mesmo diretório de locks privados.
- [x] Suíte final com PyNaCl real, **318 testes aprovados em 419,70 s**, sem skips. Roundtrip CPV1 empacotado, troca de senha, backup/restauração, assinatura, ZIP extraído e inicialização isolada aprovados. A consulta OSV dos 16 pins registrou um alerta de Pillow em ImageMath, sem uso identificado no produto. Evidências em `build/auditoria/`.
- [x] Duas baterias com 100 ciclos por processo e cofres de 1 a 100 MB. Na segunda, cinco imagens e 231 comandos Tk após cada fechamento. Em sessão de diagnóstico adicional com pausas, `leaks` registrou 24 blocos (17.952 bytes) após 1, 10 e 20 ciclos. O controle simples do Tk reproduziu cinco blocos iniciais. Há alocações nativas residuais associadas a fontes e inicialização de eventos. O critério estrito de ausência de vazamentos detectados permanece em aberto.
- [ ] Concluir o aceite físico pelo seletor nativo com `./testar_ui.command --sandbox` e conferir o Monitor de Atividade. Usar somente a pasta sintética exibida e o arquivo `amostra.png`. Testar recusa de outra pasta, cancelamento, imagens, backup/restauração e reabertura após reiniciar com o mesmo perfil.
- [ ] Concluir o aceite de memória e a cobertura restante de I/O nativo. O rastreio global por `fs_usage` requer autenticação administrativa do observador de testes. Permanência prolongada, simulação de disco cheio, instalação limpa e aprovação geral continuam pendentes. Usar somente fixtures sintéticas e fechar todas as janelas de teste.
- [ ] Encerrar o MVP após os critérios de aceite documentados no [plano do projeto](Plano_do_projeto.md#todo--integridade-de-segurança-e-impacto-no-macos). A etapa seguinte é a revisão estética da UI. Preservar a política de senha e o formato CPV1.

### Primeira prova de App Sandbox — 2026-12-23

- Bundle experimental separado em `build/macos-arm64/sandbox-probe/dist/CadernoSandboxProbe.app`, identificador `org.caderno.sandbox-probe`. Assinatura ad hoc verificada com `codesign --verify --deep --strict`. Único entitlement: `com.apple.security.app-sandbox=true`. SIP ativo, execução como usuário comum.
- O processo confirmou seu home no container próprio. Um alvo sintético externo, gravável pelo usuário executor, teve a abertura por `os.open(..., os.O_WRONLY)` recusada com `EPERM` (1). Conteúdo e modo do arquivo preservados. Essa primeira versão cobriu apenas essa operação e esse alvo.
- Smoke Tk/CPV1 empacotado aprovado em duas execuções, incluindo criação, salvamento, reabertura, imagens, backup/restauração e encerramento da janela. Seis testes automatizados dos controles da prova aprovados. Manifesto final conferido, fonte `718e42fce3bc21d4ebe5a3d115ffbb449df58fd2ea410edb30ca431799c1a095`. Logs locais em `build/sandbox-probe-build.log` e `build/sandbox-probe-run.log`. A integração posterior da candidata principal consta no relatório de 2026-12-24.
- Reproduzir com `./scripts/build_sandbox_probe.command` e `.venv/bin/python -B scripts/run_sandbox_probe.py` no Terminal, como usuário comum. O executor cria um alvo sintético temporário, valida a assinatura e limita o processo a 180 segundos, encerrando-o em timeout.

### Revisão criptográfica preliminar — 2026-12-23

- Confirmados Argon2id v1.3 com 256 MiB, três passagens, paralelismo 1 e chave de 256 bits, salt aleatório de 16 bytes e XChaCha20-Poly1305 secretstream. CPV1 possui cabeçalho versionado e autenticado. A leitura valida o stream completo antes de publicar uma sessão. Temporários de salvamento são cifrados e backups copiam o arquivo cifrado.
- Reexecutados 20 testes criptográficos (173,32 s, 44 desmarcados) e cinco testes de liberação de sessão (25,48 s), todos aprovados com backend real. Ensaio adicional confirmou salts distintos na criação de dois cofres, cabeçalhos secretstream distintos em 20 salvamentos consecutivos, renovação de salt/cabeçalho na troca de senha e reabertura autenticada. Logs locais dos testes em `build/auditoria/crypto-review-20261223.log` e `build/auditoria/session-cleanup-review-20261223.log`.
- A revisão preliminar não reproduziu falha criptográfica crítica. A liberação de referências em Python/Tk é testada, sem garantia de sobrescrita física dos segredos. A revisão independente posterior consta no relatório da candidata sandboxed. Preservar a política vigente de senha.

## Retomada prática

- `./testar_ui.command --sandbox`: valida os controles do sandbox e abre a versão principal assinada em perfil sintético. Selecionar somente a pasta indicada. Fechar a janela ao terminar.

- `./testar_ui.command`: testes focados e janela sintética restrita. `--sessao`, `--integrado` e `--limite` exercitam sessão, fluxo completo e capacidade. Fechar todas as janelas de teste; registrar falhas e continuar tarefas recuperáveis. Consultar o usuário diante de problema grave que exija decisão.
- `PYTHONPATH=src .venv/bin/python -m pytest -q -ra`: suíte completa com backend real.
- `CADERNO_BUILD_DIR=build/macos-arm64/<nome> scripts/build_macos_app.command --build-only`: reconstrução isolada (sem GUI). O modo padrão inclui smoke empacotado. A identidade depende de hashes da fonte e dos pins; o manifesto registra também o HEAD na build. Evidências locais ficam em `build/`, ignorado pelo Git.
