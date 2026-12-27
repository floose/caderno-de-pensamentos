# Memória do projeto — Caderno de Pensamentos

Ponto de entrada para novas sessões. Antes de agir, leia `AGENTS.md`, as instruções da tarefa e confira Git/código. Atualizada em 2026-12-27.

## Régua de validação para próximas sessões

- Desenvolver com o menor conjunto de testes que cobre a mudança e suas regressões prováveis. Não repetir a bateria inteira a cada ajuste local.
- Rodar a suíte completa antes de integrar uma feature ou preparar uma versão, e quando uma mudança atravessar módulos ou afetar persistência, segurança ou contratos compartilhados.
- Manter testes automatizados onde protegem comportamento, dados e bugs reais; remover ou consolidar duplicações apenas quando a cobertura distinta continuar clara.
- Mudanças de UI continuam exigindo roteiro curto e reproduzível na janela real. `testar_ui.command` deve iniciar a UI em perfil sintético seguro; os testes automatizados focados não substituem o aceite visual.
- Registrar precisamente o escopo executado e o que ficou pendente. Um build-only ou probe do pacote não equivale a teste interativo da janela principal.

## Versão 1.3 · 2026-12-27

- Versão ativa em `src/caderno/ui.py`, rótulos e instruções do instalador apontam para 1.3. Build local em `build/v1.3/`: `Caderno-1.3-arm64.zip` e `dist/Caderno.app`. Fonte do pacote no commit `6c2af38`, identidade `71b3d5348e7f6158133737ddecfd4b917a1394b080c5a681d009d2198f0eb8c3`; SHA-256 do ZIP `7f227f679db9f09a7790b5af336c4b56a247fd2d4ea72254a566ea04290cbc9d`. ZIP íntegro, assinatura local ad hoc válida, versão 1.3 no plist e executável arm64. AppKit/Foundation/PyObjC estão no bundle.
- Inclui exportação da nota aberta para Markdown na pasta do cofre, após confirmação; usa o rascunho atual, cria arquivos com permissão `0600` e preserva exportações existentes. A exportação fica fora da proteção criptográfica do cofre.
- A suíte completa passou **358 testes em 414,24 s**, sem falhas, em 2026-12-27, já com a versão 1.3 e as features de clipboard e renomeio. Os probes empacotados de CPV1, troca de senha e backup/restauração passaram; Argon2id teve mediana 2,1496 s em 3 amostras. O probe gráfico Tk no App Sandbox terminou com `SIGABRT`; o alvo sintético foi preservado, mas não considerar o ensaio GUI integrado aprovado. Aceite manual pela janela real continua pendente.
- A feature de filtro por clique nas coleções e cursores está no commit `324eab5` (`feature/collection-click-filter-pointer`). **205 testes da bateria do launcher aprovados**; o usuário fará a validação manual pela janela real.
- A tentativa isolada de iniciar uma janela Tk para validar o cursor nativo terminou em `SIGABRT` sem resultado; não considerar essa checagem nativa concluída. A bateria automatizada de UI terminou normalmente.
- Na branch de trabalho `feature/paste-clipboard-images`, a colagem usa `NSPasteboard` sob demanda (PNG/TIFF), sem AppleScript nem arquivos temporários; ⌘V/Ctrl+V anexa no editor e no modo expandido, preservando a colagem de texto. O botão **Colar imagem** usa os limites de 8 MiB/12 MP e grava apenas no rascunho até Salvar. **214 testes da bateria focada de UI passaram**. O build-only arm64 e probes empacotados do cofre passaram; aceite da janela principal e teste manual com PNG/TIFF real permanecem pendentes. Não houve leitura do clipboard pessoal durante a validação.
- Renomear imagens no editor atualiza somente o rascunho; a extensão é mantida conforme o MIME detectado, e extensão incompatível, caminho e nome inválido são recusados. O cofre já guarda `filename` e `media_type` no descritor do anexo e os bytes no registro binário associado pelo mesmo ID. Ao salvar, o snapshot substitui o descritor e a metadata binária em conjunto; o ID, MIME e bytes permanecem iguais. Não exige migração do schema. Os testes focados de renomeio, persistência/reabertura e diálogo passaram; aceite manual da janela real pendente.

## Versão 1.1 · 2026-12-26

- Build local em `build/v1.1/`: `Caderno-1.1-arm64.zip` e `dist/Caderno.app`. A pasta `build/` é ignorada pelo Git. Manifesto da fonte: `build/v1.1/build-manifest.json`; identidade verificada `35cf0b5d0d487b7dee19bc45355946a6d121a122f9ae84535cac2cd6be151625`.
- Versão 1.1 no `Info.plist`; assinatura local ad hoc verificada. ZIP testado e íntegro. SHA-256: `65ae953f4990767791ed73e8cfc125c89f75f3c13aed93b271c737fa61435527`.
- Testes focados de anexos, notas e layout: **59 aprovados**. Roundtrip CPV1, troca de senha e backup/restauração passaram no runtime empacotado. Mediana de Argon2id no runtime: 2,18 s (3 amostras).
- O ensaio separado do App Sandbox falhou com `SIGABRT` ao executar a gravação no alvo sintético externo; não considerar essa prova aprovada. O aceite gráfico manual da visualização de imagens no pacote ainda está pendente. A visualização de anexos está no commit `8b924b2`, branch `feature/image-attachment-preview`.
- A exportação de notas para Markdown foi iniciada na branch `feature/export-note-markdown`, baseada na branch de visualização de imagens. O estado atual e as validações ficam na seção V1.3 acima.

## Versão 1.0 · 2026-12-26

- Fonte da build local em `1429cdc`. A referência exata fica em `build/v1.0/build-manifest.json`. A conferência de identidade inclui os hashes da fonte e das dependências. O commit de documentação vem depois da montagem. Para reproduzir a identificação exata, use o commit do manifesto.
- Distribuição de teste em `build/v1.0/Caderno-1.0-arm64.zip` e app em `build/v1.0/dist/Caderno.app`. A pasta `build/` é local, ignorada pelo Git. Instalação, comandos e atalhos no [README](README.md).
- A entrada usa a marca transparente e exibe a versão. O calendário compacto mostra a contagem vermelha ao lado da data. Os botões usam seta e realce. ⌘N cria uma nota com foco no título. O editor conta palavras, aplica ênfase Markdown com ⌘B e ⌘I e aceita Escape para sair do modo expandido.
- Em uso normal, criar e escolher base começam em Documentos. Ao iniciar, a última base continua preferida para reabertura. O pacote pede autorização da pasta externa a cada nova sessão. O painel nativo concede acesso à pasta escolhida e seus descendentes. Selecionar uma pasta dedicada. Perfis sintéticos têm prioridade.

## Validação desta entrega

Os resultados locais ficam em `build/v1.0/validacao/`.

- Suíte completa da fonte com PyNaCl real, **327 testes aprovados**. Sessão Tk com atalhos, contagem, 100 ciclos de foco e troca de bases aprovada. Fluxo integrado da fonte aprovado, incluindo calendário, proteção de rascunhos e fechamento. O ensaio integrado precisa de caminho absoluto para o resultado ao mudar de pasta.
- Runtime empacotado com abertura e gravação CPV1, troca de senha e backup/restauração aprovados. Prova separada do App Sandbox com os mesmos dois entitlements passou no perfil sintético. Caderno.app assinado localmente ad hoc. Versão 1.0 nos dois campos do plist. ZIP extraído e comparado com a origem, incluindo permissões dos arquivos e links. Assinatura verificada nas duas cópias. A janela principal extraída foi detectada em perfil isolado e encerrada pelo ensaio.
- SHA-256 do ZIP local: `34f0b373526c644e8dcbe31c414d054a9ccd084bc08e5d681b5fe99738578f47`. Validar com `shasum -a 256 build/v1.0/Caderno-1.0-arm64.zip` antes de substituir a cópia. Cada nova montagem exige nova conferência.
- Critérios em aberto para dados pessoais: instalação limpa, revalidação com seleção manual da pasta e restauração na versão instalada, resíduos nativos de memória, cobertura de I/O, ensaio prolongado, disco cheio e acompanhamento das dependências. O [relatório do sandbox](RELATORIO_MVP_SANDBOX_2026-12-24.md) registra os limites das medições anteriores, incluindo as alocações nativas residuais.

## Git e organização

- Branch de entrega `feature/ui-vault-integration`. A `main` local e a referência remota padrão eram ancestrais na conferência. O remoto não anunciava `main`. Revalidar com `git ls-remote --symref origin HEAD refs/heads/main` e `git merge-base --is-ancestor main HEAD` antes da integração. O commit do código e o da documentação foram autorizados. Merge e push exigem instrução específica.
- Builds anteriores, cache, intermediários, logs antigos e a imagem de referência foram separados em `../Lixo/`, com inventário local. Preservados o ícone efetivo, as fixtures sintéticas, os ensaios, o ambiente virtual e os relatórios técnicos. Os caminhos de builds citados nos relatórios históricos referem-se ao momento dos ensaios.

## Produto e regras

- Aplicativo offline para macOS Apple Silicon (`arm64`, macOS 14+ como alvo), Python/Tkinter e distribuição `.app` PyInstaller. Cofre CPV1 local, Argon2id e XChaCha20-Poly1305 secretstream via PyNaCl/libsodium.
- Uso pessoal em um Mac e publicação planejada do código no GitHub. O projeto não será um produto comercial nem tem publicação na App Store como objetivo. A assinatura necessária ao App Sandbox local será validada no pacote. Notarização, requisitos da loja e distribuição ampla ficam fora do escopo atual.
- Limite confirmado: 100.000.000 bytes úteis de títulos/corpos UTF-8 e imagens, reserva estrutural de 10 MiB, até 256 anexos e 8 MiB por imagem. Formato e contratos na decisão de arquitetura.
- Escopo do MVP: criar/abrir/fechar cofres, notas, coleções, hashtags, favoritos, busca/filtros/ordenação/calendário, modo de foco, Markdown com fórmulas literais, imagens e backup/restauração. MathText, sincronização, colagem e backup automático ficam adiados.
- Responder em português. Qualquer commit, merge, rebase ou push exige autorização explícita. Preservar alterações locais e dados particulares. Usar exclusivamente fixtures sintéticas. Manter `src/caderno/vault/` independente da UI e atualizar `testar_ui.command` em mudanças de interface.
- **Dados pessoais ainda dependem do aceite global**, incluindo proteção dos arquivos do sistema, robustez, auditoria de dependências/gravações nativas, revisão independente, aceite físico e instalação limpa. Fechamento libera referências ao cofre, sem garantia de zeroização física.
- Preservar o formato CPV1, a política de senhas e a compatibilidade das bases. O usuário confirmou o fluxo de Documentos na build anterior. Registrar o aceite da cópia instalada separadamente.

## Referências

- [Relatório de integração do sandbox](RELATORIO_MVP_SANDBOX_2026-12-24.md) — histórico da auditoria, memória e cobertura de I/O.
- [`AGENTS.md`](AGENTS.md) — regras obrigatórias de colaboração, implementação e segurança.
- [`Plano_do_projeto.md`](Plano_do_projeto.md) — escopo funcional, TODO de integridade do sistema e critérios de aceite.
- [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md) — especificação CPV1.
- [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md) — testes, medições e histórico do cofre.
- [`RELATORIO_MVP_2026-12-22.md`](RELATORIO_MVP_2026-12-22.md) — relatório da execução noturna, pacote e evidências.

A auditoria de 2026-11-04 (baseline `47fa106`) é histórica. Seu relatório foi arquivado fora do checkout e permanece recuperável por `git show f3be2c0:REVISAO_SOL_HIGH.md`. A correção do defeito de capacidade foi revisada e validada, MathText retirado e as lacunas de eventos Tk tratadas. Consultar os planos para evidência e histórico.

## Retomada

1. Conferir branch, alterações, instruções e o [plano](Plano_do_projeto.md). Para o aceite manual, usar `./testar_ui.command --sandbox-documentos` com o pacote local. O launcher cria o perfil sintético e reabre o app ao final da primeira sessão.
2. Para a fonte, executar `./testar_ui.command`, `--sessao` ou `--integrado`. Suíte completa com `PYTHONPATH=src .venv/bin/python -B -m pytest -q -ra`.
3. Recompilar em diretório novo conforme o [README](README.md). Conferir a integridade após extrair o ZIP. Registrar o aceite manual em separado e atualizar a memória após cada mudança de candidata.
