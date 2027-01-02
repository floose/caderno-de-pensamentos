# Memória do projeto — Caderno de Pensamentos

Ponto de entrada para novas sessões. Antes de agir, leia `AGENTS.md`, as instruções da tarefa e confira Git/código. Atualizada em 2027-01-01.

## Régua de validação para próximas sessões

- Desenvolver com o menor conjunto de testes que cobre a mudança e suas regressões prováveis. Não repetir a bateria inteira a cada ajuste local.
- Rodar a suíte completa antes de integrar uma feature ou preparar uma versão, e quando uma mudança atravessar módulos ou afetar persistência, segurança ou contratos compartilhados.
- Manter testes automatizados onde protegem comportamento, dados e bugs reais; remover ou consolidar duplicações apenas quando a cobertura distinta continuar clara.
- Mudanças de UI continuam exigindo roteiro curto e reproduzível na janela real. `testar_ui.command` deve iniciar a UI em perfil sintético seguro; os testes automatizados focados não substituem o aceite visual.
- Registrar precisamente o escopo executado e o que ficou pendente. Um build-only ou probe do pacote não equivale a teste interativo da janela principal.

## Versão 2.0 em Swift (beta) · 2027-01-02

- **Requisito eliminatório:** toda versão nova, inclusive a 2.0, abre todos os cofres antigos.
- Fica em [`prototipo-swift/`](prototipo-swift/README.md), na `main`, ao lado da versão em Python; as regras de branches e tags estão no [`AGENTS.md`](AGENTS.md). Cobre os recursos da 1.4.7; o app em Python não mudou.
- Camadas: Interface → Nucleo → Cofre → libsodium, garantidas por `ArchitectureTests`. Criptografia e limites do formato ficam só em `Cofre`.
- Testes automáticos: 39 testes em Swift, ensaio de interação fora da tela, leitura cruzada com o Python e com 12 revisões históricas do cofre, e prova do cofre no App Sandbox, todos aprovados.
- Medição local com 5.000 notas e quase 100 MB: abrir caiu de 1,35 s para cerca de 0,6 s, e salvar, de 1,1 s para cerca de 0,25 s, com a leitura rápida de datas. Cerca de 0,31 s da abertura é a derivação da senha, proposital. Pacote de 2,5 MB, contra 49 MB em Python.
- Ensaio na janela real (`Ensaio --janela`) aprovado a partir da fonte: última base, senha, cliques na lista e nos filtros, e aviso de rascunho ao encerrar.
- A `2.0.0-beta.2` acrescenta o indicador de uso da base; falta o aceite manual dele.
- A `2.0.0-beta.3` corrige a ampliação, que cortava a imagem, as miniaturas e a colagem de TIFF grande. Aceite manual do usuário em 2027-01-02, no app montado.
- A `2.0.0-beta.4` abre várias bases, uma por janela. Por decisão do usuário, a opção fica só no menu do ícone no Dock, a janela nova não oferece a última base, e uma base já aberta gera aviso. Publicação autorizada pelo usuário em 2027-01-02.
- A `2.0.0-beta.5` justifica o texto no Modo Carta, com hifenização e só na aparência; a preferência fica no Mac. Commit autorizado pelo usuário em 2027-01-02.
- Critérios para a `2.0.0`: duas a três semanas de uso real sem perda, backup restaurado, atualização do app instalado, ensaio de disco cheio e de interrupção na gravação, e nenhum defeito grave aberto.
- Aceite manual da `2.0.0-beta.1` pelo usuário em 2027-01-02, no app montado. A versão é definida em `prototipo-swift/Sources/Nucleo/LocalFiles.swift`, e as novidades, em `prototipo-swift/CHANGELOG.md`; a montagem recusa versão sem novidades.

## Versão 1.4.7 · imagens

- Integrada à `main`. Pacote: `build/v1.4.7/Caderno-1.4.7-arm64.zip`; roteiro: `build/v1.4.7/Validar-no-Mac.txt`. SHA-256: `e6ec5ebad5a5a5fdd49f35c679af078b2ce395e353a542b8c55a02849b70fad3`. Fonte: `e1a0490be7c24b59d60c107e01fc49ed5025241068155b10776c40605a640e34`, commit `433c8d0`.
- Suíte completa: 419 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox. Argon2id no pacote (3 amostras): mediana de 0,308 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida, arm64 e nenhum caminho pessoal. Aceite manual da cópia instalada pendente.
- Sem teto próprio de quantidade de imagens. Cofres antigos abrem sem conversão; cofres com mais de 256 imagens só abrem na 1.4.7 ou posterior.
- O limite de 100.000 itens internos agora levanta `CapacityExceededError("items")`, e a interface explica a causa.
- A lista de anexos mostra o tamanho de cada imagem em kB ao lado do nome e até três imagens por vez: uma na janela mínima, duas a partir de 710 de altura e três a partir de 800 (`attachment_list_height`).
- `_fit_attachment_list` é chamado pelo redimensionamento da janela principal e precisa tolerar a lista já destruída. Os testes automatizados não pegaram essa falha; o ensaio na janela real pegou.
- Medições com dados sintéticos: 1.000 imagens (95 MB) abrem em 0,55 s e salvam em 0,24 s; 20 miniaturas de prints grandes levam 0,35 s.

## Decisões e pendências conhecidas

- Decidido: manter 100 MB por base. Limites e estimativas ficam no [README](README.md#limites-e-capacidade-de-cada-base). O uso previsto de imagens é de prints, com até 10 a 20 por nota.
- Decidido: antes de cada commit, conferir se as linhas novas expõem dados sensíveis. Os hashes do pacote ficam no CHANGELOG e nesta memória, não no README.
- Pendente: fotos de 4032 × 3024 passam do limite de 12 milhões de pixels e são recusadas; reduzir ao anexar é uma opção.
- Pendente: o aplicativo não mostra quanto da base está em uso.
- Pendente: no cofre, criar base ou backup em exFAT falha, e alguns erros de abertura aparecem como senha incorreta (detalhes na seção da 1.4.3).
- Pendente: a busca percorre todas as notas a cada tecla.
- Pendente: aceite manual da cópia instalada.

## Versão 1.4.6 · privacidade do pacote

- Integrada à `main`. Pacote: `build/v1.4.6/Caderno-1.4.6-arm64.zip`; roteiro: `build/v1.4.6/Validar-no-Mac.txt`. SHA-256: `ed8756bc15f244b7fa142673b7d0da77681d32a3e66bedd154c9c8d59f33b6fd`. Fonte: `76a321aae8b5d28bcce9d64f250c403b9204a26ee8ac27c909a9d8020d9e4889`.
- `scripts/package_privacy.py` retira o `direct_url.json` e interrompe a build se houver caminho pessoal no app. Os ZIPs 1.4.4 e 1.4.5 contêm esse caminho e não devem ser compartilhados.
- Suíte completa: 406 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados. Argon2id no pacote (3 amostras): mediana de 0,303 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida, arm64 e nenhum caminho pessoal. Probe gráfico do App Sandbox aprovado. Aceite manual da cópia instalada pendente.

## Versão 1.4.5 · troca de senha

- Integrada à `main`. Pacote arm64: `build/v1.4.5/Caderno-1.4.5-arm64.zip`; roteiro de aceite: `build/v1.4.5/Validar-no-Mac.txt`. SHA-256 do ZIP: `52b8cc216031b3ef6398add978014c4e39ef602e293b366c9f791d8d65870339`. Fonte do manifesto: `42ee0b7ca450b0a4a51acc8c41e01d2c96da208cffc5ba75310a15378b04d11d`, commit `0cece30`.
- Suíte completa: 404 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox, que também troca a senha pela interface. Argon2id no pacote (3 amostras): mediana de 0,307 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida e executável arm64. Aceite manual da cópia instalada pendente.
- `change_password(atual, nova)` confere a senha atual no núcleo, não na UI, para valer mesmo com a sessão desbloqueada. Cópias anteriores continuam com a senha antiga; a janela avisa isso.
- Auditoria de privacidade do histórico Git: nenhum segredo ou dado pessoal encontrado nos arquivos. Os metadados dos commits (e-mails e fuso horário) são conhecidos, e o usuário decidiu não reescrever o histórico.
- Na barra lateral, os controles da base são empacotados antes das coleções para não sumirem na janela mínima.
- Janelas de teste, capturas e diagnósticos seguem as regras de privacidade do [`AGENTS.md`](AGENTS.md): avisar e esperar confirmação antes.

## Versão 1.4.4 · desempenho e novidades no app

- Integrada à `main` a partir de `feature/v1.4.4-performance`. Pacote arm64: `build/v1.4.4/Caderno-1.4.4-arm64.zip`; roteiro de aceite: `build/v1.4.4/Validar-no-Mac.txt`. SHA-256 do ZIP: `eb81d4256b419d6b3294fabfceefee921069fc6cabec817ed9fa7c149fb49680`. Fonte do manifesto: `954efb0ac3d10009ac16e3bb2cd0da3e5ddab813a5cfb2be7a4996a9d807a889`, commit `e3001aa`. Explicação e medições no [README](README.md#desempenho-do-cofre).
- Suíte completa: 390 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox, que também abre a janela de novidades. Argon2id no pacote (3 amostras): mediana de 0,321 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida e executável arm64. Aceite manual da cópia instalada pendente. Ensaios `--integrado` e `--sessao` aprovados na fonte; `--sessao` falhou uma vez, sem causa confirmada, e passou nas cinco repetições.
- O `.venv` precisa do PyNaCl recompilado: `scripts/build_pynacl.command --install`. `pip install -r requirements.txt` sozinho instala a wheel oficial, lenta em arm64; `build_manifest.py` a recusa ao empacotar.
- `VaultSnapshot` guarda uma árvore somente leitura (`_freeze`), e `document` devolve uma cópia mutável nova. Os textos são compartilhados, então a leitura é barata.
- `tests/fixtures/cofre_referencia.cpv` foi gravado pela 1.4.3 com a wheel oficial. Não regravar para fazer um teste passar: uma falha ali indica quebra de compatibilidade.
- O link da versão abre as novidades. A fonte única é o `CHANGELOG.md`: o texto antes de `### Detalhes técnicos` aparece no app; hashes, commits e resultados de build ficam depois desse título. `release_notes.py` gera o `novidades.md` do pacote e recusa a build se a versão atual não for a primeira ou não tiver texto.
- Regra do usuário: a cada pedido, atualizar a janela de novidades do `.app`, seguindo o procedimento em [`AGENTS.md`](AGENTS.md).
- Possível próximo passo: a busca percorre todas as notas a cada tecla (cerca de 0,3 s com 90 MB de texto).

## Candidata 1.4.3 · 2026-12-31

- Reúne o trabalho desenvolvido como 1.4.2, número que não teve commit nem pacote. Funcionalidades, melhorias estéticas e correções no [CHANGELOG](CHANGELOG.md). Cofre e CPV1 intactos.
- `save_entry` atualiza o editor no lugar por `_sync_saved_editor`; não voltar a chamar `refresh_notes` ao salvar, pois isso destrói cursor, desfazer e modo de escrita. `refresh_notes` continua valendo para troca, criação, descarte e exclusão de nota.
- No editor, as ações são empacotadas antes do corpo para continuarem visíveis na janela mínima. O ensaio `--integrado` confere isso e o salvamento em Modo Carta.
- Pacote arm64: `build/v1.4.3/Caderno-1.4.3-arm64.zip`; roteiro de aceite: `build/v1.4.3/Validar-no-Mac.txt`. SHA-256 do ZIP: `2e53924ef044ff4448f0c0badd73f0b42f5e11d9ed57b14e83c44d91ccefe4df`. Fonte do manifesto: `d7f49e4318f364b987af7b1865cf68925ead078349ca889d54fe244817c50b3f`, commit `07c64b0`.
- Suíte completa: 376 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida e executável arm64. Ensaios de janela real `--integrado` e `--sessao` aprovados na fonte. Argon2id (3 amostras) teve mediana de 2,163 s. Aceite manual da cópia instalada pendente.
- Inspeção do cofre (somente leitura): nenhum defeito encontrado no núcleo criptográfico; um leitor em C, escrito pela especificação, abriu um cofre sintético. Pendências para uma próxima versão, sem mudar o formato: criar base ou backup em exFAT falha porque a publicação usa hard link; falta de memória e erro de E/S durante a abertura viram "senha incorreta"; `ConcurrentModificationError` e `InvalidVaultError` não são exportados por `caderno.vault`. O cofre de referência entrou na 1.4.4, e `AuthenticationError` passou a ser exportado na 1.4.5.

## Candidata 1.4.1 · 2026-12-31

- Pacote arm64: `build/v1.4.1/Caderno-1.4.1-arm64.zip`; roteiro de aceite: `build/v1.4.1/Validar-no-Mac.txt`.
- SHA-256 do ZIP: `9ea2c17f0e2463de69a830c5ca0089199ef3bc2e59fb54e9e21a335b8b09a56c`. Fonte do manifesto: `c015a67b018fa9ea7f68cabff7206ee3e772e20e89b368832e9d250e25c98f5f`, commit `3472e9d7362a98c6ee7d625108a381d368977214`.
- Suíte completa: **370 testes aprovados em 440,01 s**. `scripts/build_macos_app.command --build-only` passou. Probes empacotados CPV1, troca de senha e backup/restauração passaram; executável arm64, versão 1.4.1 no plist, assinatura ad hoc e ZIP conferidos. Argon2id (3 amostras) teve mediana de 2,177 s.
- O probe gráfico do App Sandbox passou na v1.4.1 e na v1.4, sem recompilar, quando iniciado fora de outro sandbox. O código `-6` foi reproduzido ao iniciá-lo dentro de um sandbox externo; `run_sandbox_probe.py` agora detecta isso e retorna 75 (`NÃO EXECUTADO`). Agentes devem rodar esse probe fora do próprio sandbox ou pedir ao usuário que use o Terminal.app. O aceite manual da janela real e da cópia instalada, inclusive Modo Carta e tela cheia, continua pendente. Detalhes em [`DIAGNOSTICO_PROBE_GRAFICO_SANDBOX_v1.4.1.md`](DIAGNOSTICO_PROBE_GRAFICO_SANDBOX_v1.4.1.md).
- A entrega inclui Modo Carta centralizado, alternância para largura ampla, menu de contexto para renomear coleção e criar nota diretamente nela. O formato CPV1 não mudou.

## Versão 1.4 · candidata anterior aprovada localmente

Pacote arm64 em `build/v1.4/Caderno-1.4-arm64.zip` e roteiro em `build/v1.4/Validar-no-Mac.txt`. SHA-256 do ZIP: `5a27bb1ae987af8a49650fe3dbe73fdec902af8ae05456b749e30de5f81f1b1c`. Fonte identificada no manifesto por `3af8c8b1cbe34193d6f0c0cb8301d82ed9cf8541b09e9a2857c2370d7a0c8063`. O ZIP extraído passou na conferência de conteúdo, links, modos, versão, assinatura e entitlements. A suíte completa passou com 366 testes em 440.19 s. Os ensaios empacotados do cofre e o probe gráfico do App Sandbox passaram. O usuário instalou e validou a cópia em Aplicativos com dados sintéticos.

## Inspeção do App Sandbox · 2026-12-31

O Terminal iniciou Tk e chegou à reabertura dos anexos. A build em modo console havia atualizado o executável separado e reassinado um bundle antigo. O script agora gera o bundle e confere o manifesto interno antes da assinatura. O ensaio seleciona Remover pelo nome e verifica o anexo restante. Com 23 testes focados aprovados, o probe reconstruído em `build/v1.3/ui-smoke-verificado` passou no Mac com código zero, incluindo GUI, reabertura CPV1, recusas de escrita e integridade do alvo externo. O usuário também confirmou que o roteiro manual da v1.3 na janela principal passou, com dados sintéticos. O roteiro inclui seleção de pasta em Documentos, reabertura e restauração de backup. O andamento da candidata 1.4 consta na seção anterior.

## Versão 1.3 · 2026-12-27

- Rebuild local para instalação em `build/v1.3/Caderno-1.3-arm64.zip`, com `dist/Caderno.app`. Manifesto identifica a fonte por `594211efeaafcca4ba8859c447f30abbce992ba75ac7b09ee56af1d9a1f5adc0`; commit-base `HEAD` mais alterações locais descritas abaixo. SHA-256 do ZIP: `2c28f8f7fed97b927936fb00bb743013c3eb2b1a138c38d92f09940256de573f`. ZIP íntegro, assinatura local ad hoc válida, versão 1.3 no plist e executável arm64. AppKit/Foundation/PyObjC estão no bundle.
- Inclui exportação da nota aberta para Markdown na pasta do cofre, após confirmação; usa o rascunho atual, cria arquivos com permissão `0600` e preserva exportações existentes. A exportação fica fora da proteção criptográfica do cofre.
- Em 2026-12-27, a suíte completa passou **363 testes em 416,82 s**. Os probes empacotados de CPV1, troca de senha e backup/restauração passaram. Argon2id (3 amostras) teve mediana de 2,1626 s; o pico RSS de 311.558.144 bytes é do processo inteiro, não somente da KDF. A primeira execução do probe gráfico, sem console de diagnóstico, terminou em `SIGABRT`; ver resultado instrumentado abaixo.
- Diagnóstico automatizado em `scripts/run_sandbox_probe.py`: captura stdout/stderr, último checkpoint Tk e resumo de relatório `.ips`. Na execução única autorizada em 2026-12-28, o probe passou pela inicialização do container e todas as negações de escrita externas (open, truncate, rename, unlink, chmod, xattr, symlink, caminho relativo e subprocesso). A janela Tk abriu, a base sintética foi criada/salva/fechada/reaberta e o fluxo chegou à checagem de anexos. Essa checagem falhou porque esperava um anexo, mas a nota agora persiste dois (`synthetic-image.png`, `imagem-colada.png`). Corrigimos a expectativa, adicionamos teste para ambos (**10 testes focados aprovados**) e recompilamos `build/v1.3/ui-smoke/`; a build principal V1.3 não mudou. Em 28/12, a execução do pacote corrigido ficou pendente. O ensaio passou em 31/12, após o ajuste de empacotamento descrito acima.
- Reavaliação da criptografia: não foi encontrado defeito novo no núcleo CPV1. Argon2id v1.3 usa 256 MiB e 3 passagens, com salt aleatório de 16 bytes e chave de 32 bytes; o stream XChaCha20-Poly1305 autentica cada frame, e a leitura exige marcador final válido e EOF. Os testes cobrem senha incorreta, adulteração, truncamento, ordenação e falhas de persistência. A combinação é razoável para proteger dados locais em repouso com senha forte e Mac íntegro; não protege uma sessão já desbloqueada, uma máquina comprometida, cópias/exportações Markdown em claro nem senhas fracas. A medição local foi responsiva, mas parâmetros não devem ser alterados dentro do CPV1 v1. A release ainda não está liberada pelos próprios critérios para dados pessoais: sandbox GUI, uso físico, instalação limpa/restauração, auditoria global de I/O nativo e outros ensaios pendentes permanecem sem aprovação. Não interpretar os probes criptográficos como aprovação desse conjunto maior.
- A feature de filtro por clique nas coleções e cursores está no commit `324eab5` (`feature/collection-click-filter-pointer`). **205 testes da bateria do launcher aprovados**; o usuário fará a validação manual pela janela real.
- A tentativa isolada de iniciar uma janela Tk para validar o cursor nativo terminou em `SIGABRT` sem resultado; não considerar essa checagem nativa concluída. A bateria automatizada de UI terminou normalmente.
- Na branch de trabalho `feature/paste-clipboard-images`, a colagem usa `NSPasteboard` sob demanda (PNG/TIFF), sem AppleScript nem arquivos temporários; ⌘V/Ctrl+V anexa no editor e no modo expandido, preservando a colagem de texto. O botão **Colar imagem** usa os limites de 8 MiB/12 MP e grava apenas no rascunho até Salvar. **214 testes da bateria focada de UI passaram**. O build-only arm64 e probes empacotados do cofre passaram; aceite da janela principal e teste manual com PNG/TIFF real permanecem pendentes. Não houve leitura do clipboard pessoal durante a validação.
- Renomear imagens no editor atualiza somente o rascunho; a extensão é mantida conforme o MIME detectado, e extensão incompatível, caminho e nome inválido são recusados. O cofre já guarda `filename` e `media_type` no descritor do anexo e os bytes no registro binário associado pelo mesmo ID. Ao salvar, o snapshot substitui o descritor e a metadata binária em conjunto; o ID, MIME e bytes permanecem iguais. Não exige migração do schema. Os testes focados de renomeio, persistência/reabertura e diálogo passaram; aceite manual da janela real pendente.
- Atalhos ⌘J (foco no corpo e edição), ⌘F (busca de notas) e ⌘K (seletor incremental de coleções) estão incluídos na rebuild V1.3; ⌘N, ⌘S e ⌃⌘E permanecem. **96 testes de `test_ui.py` e `test_ui_layout.py` passaram**. O roteiro manual está em `testar_ui.command`; aceite visual/físico pela janela real continua pendente.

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

- Branch ativa `main`. Conferir com `git status -sb` se há commits aguardando push.
- A build atual fica em `build/v1.4.7/`, ignorada pelo Git. Dois relatórios históricos aparecem removidos localmente e não foram incluídos nos commits desta entrega; preservar esse estado até confirmar se a remoção foi intencional.

## Produto e regras

- Aplicativo offline para macOS Apple Silicon (`arm64`, macOS 14+ como alvo), Python/Tkinter e distribuição `.app` PyInstaller. Cofre CPV1 local, Argon2id e XChaCha20-Poly1305 secretstream via PyNaCl/libsodium.
- Uso pessoal em um Mac, com o código publicado no GitHub. O projeto não será um produto comercial nem tem publicação na App Store como objetivo. A assinatura necessária ao App Sandbox local será validada no pacote. Notarização, requisitos da loja e distribuição ampla ficam fora do escopo atual.
- Limite confirmado: 100.000.000 bytes úteis de títulos/corpos UTF-8 e imagens, reserva estrutural de 10 MiB e 8 MiB por imagem. A quantidade de imagens não tem teto próprio desde a 1.4.7 (antes, 256). Formato e contratos na decisão de arquitetura.
- Escopo do MVP: criar/abrir/fechar cofres, notas, coleções, hashtags, favoritos, busca/filtros/ordenação/calendário, modo de foco, Markdown com fórmulas literais, imagens, colagem de imagens e backup/restauração. MathText, sincronização e backup automático ficam adiados.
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

1. Conferir branch e estado do Git. O ZIP 1.4.7 está em `build/v1.4.7/Caderno-1.4.7-arm64.zip`; usar `build/v1.4.7/Validar-no-Mac.txt` para o aceite manual com dados sintéticos.
2. Para a fonte, executar `./testar_ui.command`, `--sessao` ou `--integrado`. Suíte completa com `PYTHONPATH=src .venv/bin/python -B -m pytest -q -ra`.
3. Resultados da v1.4.7 na seção da versão; falta o aceite manual da cópia instalada.
4. Conferir se há commits aguardando push. O resultado 75 do probe gráfico significa prova não executada, nunca aprovação.
