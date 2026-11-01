# Memória do projeto — Caderno de Pensamentos

Ponto curto de retomada para novas sessões. Antes de agir, confirme o estado real do Git e do código; esta memória pode ficar desatualizada.

## Produto e regras

Aplicativo offline para macOS Apple Silicon, em Python/Tkinter, planejado para distribuição como `.app`. Textos e imagens serão guardados num arquivo de cofre criptografado.

- Conversar em português. Não fazer commit, merge, rebase ou push sem autorização explícita.
- Preservar alterações locais e nunca versionar dados pessoais, senhas, chaves ou caminhos específicos da máquina.
- Manter `src/caderno/vault/` independente da UI. Usar apenas primitivas criptográficas de bibliotecas estabelecidas.
- Preferir nomes semânticos, valores visuais centralizados, funções curtas e testes para funcionalidades e regressões.
- Toda mudança de UI deve incluir um modo reproduzível de abrir e testar a janela.

## Documentos de referência

- [`Plano_do_projeto.md`](Plano_do_projeto.md): escopo, marcos e processo de desenvolvimento da UI.
- [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md): especificação técnica vigente do formato CPV1.
- [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md): cobertura, medições e pendências do núcleo criptográfico.
- [`AGENTS.md`](AGENTS.md): instruções obrigatórias para agentes neste repositório.

Cada documento deve manter os detalhes da sua área; evite copiá-los para esta memória.

## Retomada — 2026-11-01

- Branch atual: `feature/ui-vault-integration`, baseada em `feature/vault-encryption`; `main` permanece preservada. O commit local `f0f4d1d` de documentação está um commit à frente de `origin/feature/ui-vault-integration`. Há mudanças locais ainda sem commit nos documentos, na UI, nos testes e no smoke de UI.
- Os itens não rastreados `erros_em_printscreens/` e `screenshots_problemas/` foram preservados. O relato RTF do erro contém caminhos locais da máquina; não o incluir em commits sem sanitização. O arquivo local `icone_teste.jpeg`, antes presente, não aparece mais no estado atual do Git.
- A UI cria, seleciona, abre e fecha bases; também lista, cria e edita notas com rascunho local e salvamento explícito. Excluir nota ainda não está implementado. O campo de senha aceita Enter; o editor oferece `⌘S`; o diálogo de alterações oferece salvar, descartar e cancelar por botão, com `⌘S`, `⌘⌫` e `Escape`.
- Execute `./testar_ui.command` (ou abra o arquivo pelo Finder) para rodar os testes focados e iniciar a janela com um perfil sintético isolado em `/private/tmp`. Não use arquivos pessoais nesse perfil.
- A UI agora permite criar coleções e associar coleção e hashtags às notas. Alterações nesses metadados participam do estado pendente e das escolhas salvar/descartar/cancelar; coleções e hashtags são persistidas no snapshot do cofre. As opções de coleção seguem o contrato `(id, nome)` dos seletores. O roteiro de janela real está em `testar_ui.command`.
- Aceite da UI em janela Tk real passou com cofre CPV1 sintético: janela normal e visível; coleção criada pelo callback; nota associada e salva com `⌘S` gerado no campo de hashtags; `Escape` com Cancelar preservou o rascunho e com Descartar restaurou o salvo; fechar e reabrir preservou coleção e hashtags. O campo de nome foi fornecido ao diálogo por harness temporário; entrada física no diálogo não foi exercitada. Esse teste usou a UI do código-fonte, não o bundle `.app`.
- Etapa 2, no Mac atual: o `.app` arm64 foi compactado em ZIP (~13 MB), extraído em outra pasta temporária e aberto diretamente pelo executável extraído; a janela bloqueada ficou visível e normal. O bundle declara `minos 11.0`, mas isso não comprova funcionamento em macOS 11 ou 14. Por ora não vamos fazer downgrade nem validar versões antigas; o alvo planejado macOS 14 fica sem teste até a distribuição ser relevante.
- Os achados céticos foram corrigidos: `⌘S`/`Escape` também estão ligados ao seletor; os rótulos de coleção são únicos mesmo com colisões entre sufixos gerados e nomes literais; nomes duplicados por diferença de caixa mostram alerta e não são salvos. Há regressões para os três comportamentos.
- Alertas, entrada de texto, navegação para abrir/criar base, seleção de coleção, filtros, ordenação e senha usam diálogos próprios do app, com estilo compartilhado e ações por teclado. Reauditado em 2026-10-30: não há imports/chamadas a `messagebox`, `simpledialog`, `filedialog`, `ttk`, `NSAlert` ou `osascript` no código de produção; os modais usam `tk.Toplevel`. O Tk ainda entrega a moldura da janela e eventos ao gerenciador de janelas do sistema. O seletor começa na pasta da última base válida ou na pasta pessoal, exceto no perfil sintético; ao criar exige `.cpv` e recusa extensão incompatível ou caminho ocupado. Arquivos e pastas com symlinks são recusados antes da resolução do caminho. Enter envia a senha a partir do campo mascarado.
- Preferências usam os diretórios convencionais por plataforma (Application Support no macOS, APPDATA no Windows e XDG no Linux); `CADERNO_CONFIG_DIR` continua permitindo isolamento.
- A busca combina todos os termos digitados, sem diferenciar maiúsculas/minúsculas, sobre título, conteúdo, coleção e hashtags. Filtros temporários por coleção, hashtag e favoritas se combinam com a busca. A ordenação oferece edição, criação ou título em ordem ascendente/descendente; o padrão é edição mais recente primeiro. Busca, filtros e ordenação são temporários, reiniciam ao fechar/trocar de base e atualizam somente a lista para preservar o rascunho. O favorito é um metadado persistente da nota e suas alterações participam do estado pendente.
- O modo **Expandir escrita** oculta temporariamente a navegação, lista, título e metadados, mantendo o mesmo widget de texto e adicionando margens laterais na cor do editor. O campo não exibe linha de contorno nesse modo; ao voltar, contorno e espaçamentos normais são restaurados. Salvar preserva o modo expandido; Escape ou Voltar restauram o editor sem descartar o rascunho. O Enter do teclado numérico (`KP_Enter`) também cria uma nova linha no texto. Fechar a base sai do modo de foco. Se validação de título ou hashtag falhar no modo expandido, o app o encerra antes de focar o campo inválido.
- O editor mantém largura mínima de 1000 px para preservar botões e colunas; o seletor de coleção quebra nomes extensos em linhas. Ao abrir uma base, a faixa de estatísticas some e os espaços verticais da barra superior e do conteúdo ficam compactos para ampliar o editor; ao fechar a base, as estatísticas voltam. Notas existentes mostram data e hora de criação e última modificação no topo; notas novas passam a mostrar esses dados após o primeiro salvamento. ⌘N cria uma nota na coleção atualmente selecionada; ⌃⌘E alterna o modo Expandir escrita, e o botão mostra esse atalho nos dois estados.
- Foi reproduzido um travamento ao fechar a base após sair do modo expandido: a UI tentava ordenar painéis `pack` com uma âncora ainda desmontada e o Tk lançava `TclError`. A remontagem agora começa pelo painel âncora visível e segue em ordem; a troca de cofre também limpa a coleção lembrada, evitando que uma nota vazia herde metadados antigos e pareça alterada. Os testes cobrem salvar, descartar e cancelar notas novas, fechamento após salvar e troca de cofre. O roteiro em [`testar_ui.command`](testar_ui.command) inclui o fechamento normal; o teste Tk real também cobre o fechamento após modo expandido.
- Validações desta retomada: suíte completa com **157 testes aprovados, sem skips**, incluindo 108 focados de UI e 49 do cofre. O smoke Tk real passou pelo botão Fechar base e pelo modal real em Cancelar, Descartar e Salvar, após trocar de cofre e sair do modo expandido. `git diff --check` e compilação sintática dos arquivos Python alterados passaram. A build PyInstaller arm64 passou anteriormente no probe CPV1, benchmark Argon2id e smoke de UI empacotado com `PathDialog` real; essa build ainda não inclui as mudanças atuais. A medição empacotada de Argon2id teve mediana 2,1689 s em 3 amostras; RSS máximo de 311.033.856 B inclui o runtime e não isola a alocação da KDF. O aceite físico do `.app` anterior passou antes destas alterações. O aceite manual da fonte corrigida ainda precisa ser confirmado; execute `./testar_ui.command` para abrir uma janela sintética nova se a janela atual não estiver disponível. A instalação limpa também permanece pendente.
- O benchmark repetível da listagem do seletor está em [`scripts/benchmark_path_dialog.py`](scripts/benchmark_path_dialog.py); uma execução no macOS arm64 atual mediu medianas de 1,4 ms, 16,8 ms e 65,2 ms para 100, 1.000 e 5.000 arquivos sintéticos. É uma referência desta máquina, sem limite automático de aprovação; metodologia e comando estão em [`Plano_do_projeto.md`](Plano_do_projeto.md).
- O cofre CPV1 tem backend real com PyNaCl/libsodium e fixtures sintéticas. O ciclo e os limites criptográficos estão descritos nos documentos de referência. A build arm64 anterior passou nos probes de backend e UI empacotados e recebeu aceite físico com perfil sintético; o código-fonte mudou depois e precisa de nova build/aceite. Antes de usar dados pessoais ainda faltam instalação limpa e revisão dos demais gates de segurança.

## Próximos passos

1. **Concluir o aceite manual da fonte atualizada** com `./testar_ui.command`, sobretudo Fechar base depois de expandir escrita; depois reconstruir e repetir o aceite físico no `.app` arm64 atualizado.
2. **Implementar exclusão segura de notas.** Definir a decisão para rascunhos pendentes e remover a nota e os anexos associados do snapshot, com testes de cancelamento, persistência, reabertura e falha.
3. **Implementar editor e visualização Markdown**, preservando `body_markdown` e o schema do cofre.
4. **Definir backup/restauração** (cópia cifrada ou recriptografia, sobrescrita e recuperação de falha) antes de completar a UI de anexos.
5. **Implementar anexos na UI** com os limites do schema e persistência apenas no cofre; depois implementar e testar backup/restauração.
6. **Definir o calendário** e revisar acessibilidade e comportamento ao fechar o aplicativo.
7. Antes de usar dados pessoais, fechar os gates de instalação limpa, backup/restauração, falha de persistência e proteção contra gravação em claro. Compatibilidade com outras versões do macOS e distribuição seguem adiadas.

Enquanto o uso for particular, compatibilidade com outras versões do macOS, assinatura/notarização e distribuição ficam adiadas. A instalação limpa continua pendente e é gate antes de usar dados pessoais. O mínimo de versão do sistema também não está validado.

Não fazer commit até receber autorização explícita.
