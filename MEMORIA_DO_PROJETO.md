# Memória do projeto — Caderno de Pensamentos

Ponto de entrada para novas sessões. Antes de agir, leia `AGENTS.md`, as instruções da tarefa e confira Git/código. Atualizada em 2026-12-23.

## Produto e regras

- Aplicativo offline para macOS Apple Silicon (`arm64`, macOS 14+ como alvo), Python/Tkinter e distribuição `.app` PyInstaller. Cofre CPV1 local, Argon2id e XChaCha20-Poly1305 secretstream via PyNaCl/libsodium.
- Limite confirmado: 100.000.000 bytes úteis de títulos/corpos UTF-8 e imagens, reserva estrutural de 10 MiB, até 256 anexos e 8 MiB por imagem. Formato e contratos na decisão de arquitetura.
- Escopo do MVP: criar/abrir/fechar cofres, notas, coleções, hashtags, favoritos, busca/filtros/ordenação/calendário, modo de foco, Markdown com fórmulas literais, imagens e backup/restauração. MathText, sincronização, colagem e backup automático ficam adiados.
- Responder em português. Qualquer commit, merge, rebase ou push exige autorização explícita. Preservar alterações locais e dados particulares. Usar exclusivamente fixtures sintéticas. Manter `src/caderno/vault/` independente da UI e atualizar `testar_ui.command` em mudanças de interface.
- **Dados pessoais ainda dependem do aceite global**, incluindo proteção dos arquivos do sistema, robustez, auditoria de dependências/gravações nativas, revisão independente, aceite físico e instalação limpa. Fechamento libera referências ao cofre, sem garantia de zeroização física.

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

## Próximo trabalho autorizado para planejamento

**TODO: integridade de segurança e impacto no macOS, sem máquina virtual.** Requisito do usuário: Caderno, bibliotecas nativas e subprocessos devem preservar arquivos e bibliotecas do sistema e de outros aplicativos. A candidata atual ainda não possui App Sandbox. Avaliar uma build experimental com App Sandbox, permissões mínimas, controle de caminhos e armazenamento autorizado, testes de bloqueio por chamadas nativas com arquivos sintéticos, monitoramento de I/O, testes de memória/robustez e revisão cética. Plano e critérios em [`Plano_do_projeto.md`](Plano_do_projeto.md#todo--integridade-de-segurança-e-impacto-no-macos). A implementação da rotina ainda está pendente. Não elevar privilégios do aplicativo nem alterar arquivos reais do sistema nos ensaios.

## Retomada prática

- `./testar_ui.command`: testes focados e janela sintética restrita. `--sessao`, `--integrado` e `--limite` exercitam sessão, fluxo completo e capacidade. Fechar todas as janelas de teste; registrar falhas e continuar tarefas recuperáveis. Consultar o usuário diante de problema grave que exija decisão.
- `PYTHONPATH=src .venv/bin/python -m pytest -q -ra`: suíte completa com backend real.
- `CADERNO_BUILD_DIR=build/macos-arm64/<nome> scripts/build_macos_app.command --build-only`: reconstrução isolada (sem GUI). O modo padrão inclui smoke empacotado. A identidade depende de hashes da fonte e dos pins; o manifesto registra também o HEAD na build. Evidências locais ficam em `build/`, ignorado pelo Git.
