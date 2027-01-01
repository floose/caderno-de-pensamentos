#!/bin/sh

set -u

pause_before_exit() {
    if [ -t 0 ]; then
        printf 'Pressione Enter para fechar esta janela do Terminal. '
        read -r close_prompt
    fi
}

fail() {
    printf '%s\n' "$1"
    pause_before_exit
    exit 1
}

PROJECT_ROOT=$(CDPATH= cd "$(dirname "$0")" >/dev/null 2>&1 && pwd)
PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"

if [ "$(uname -s)" != "Darwin" ]; then
    fail 'Este teste da interface requer macOS.'
fi

if [ ! -x "$PYTHON_BIN" ]; then
    fail 'Não encontrei o ambiente Python em .venv. Crie-o e instale requirements.txt antes de executar.'
fi

if ! "$PYTHON_BIN" -c 'import tkinter, nacl, pytest, PIL' >/dev/null 2>&1; then
    fail 'Faltam dependências no .venv (Tkinter, PyNaCl, Pillow ou pytest).'
fi

if [ "${1:-}" = "--sandbox" ] || [ "${1:-}" = "--sandbox-documentos" ]; then
    BUILD_ROOT="${CADERNO_BUILD_DIR:-$PROJECT_ROOT/build/v1.4.7}"
    APP="$BUILD_ROOT/dist/Caderno.app"
    [ -x "$APP/Contents/MacOS/Caderno" ] || fail 'Construa o app com CADERNO_BUILD_DIR=build/v1.4.7 scripts/build_macos_app.command --build-only.'
    cd "$PROJECT_ROOT" || fail 'Não consegui entrar no projeto.'
    export PYTHONPATH="$PROJECT_ROOT/src"
    export PYTHONDONTWRITEBYTECODE=1
    "$PYTHON_BIN" -m pytest -q tests/test_sandbox_paths.py tests/test_sandbox_probe.py || fail 'Falha nos testes do sandbox.'
    TEST_PARENT="$PROJECT_ROOT/build"
    if [ "$1" = "--sandbox-documentos" ]; then
        TEST_PARENT="$HOME/Documents"
        printf 'Em Documentos, autorize apenas a subpasta sintética indicada a seguir. Teste Cancelar antes de autorizar. Salve uma nota sintética e encerre o app. O ensaio vai reabri-lo automaticamente.\n'
    fi
    TEST_DATA_DIR=$(mktemp -d "$TEST_PARENT/sandbox-ui.XXXXXX") || fail 'Falha ao criar a pasta de teste. Verifique a permissão do Terminal na pasta escolhida.'
    CONTAINER="$HOME/Library/Containers/org.caderno.pensamentos/Data"
    export CADERNO_UI_TEST_PROFILE="$TEST_DATA_DIR"
    export CADERNO_CONFIG_DIR="$CONTAINER/$(basename "$TEST_DATA_DIR")"
    printf 'Perfil sintético: %s\n' "$TEST_DATA_DIR"
    cp "$PROJECT_ROOT/tests/fixtures/pixel.png" "$TEST_DATA_DIR/amostra.png" || fail 'Falha ao preparar a miniatura sintética.'
    printf 'Ao anexar uma imagem, selecione amostra.png diretamente no painel do macOS. O editor deve exibir uma miniatura. Cancele a seleção e confira que a nota segue intacta.\n'
    printf 'Ao criar/abrir base, autorize somente essa pasta no seletor nativo. Crie, edite, salve, reabra e exporte/restaure um backup na pasta. Cancele o seletor e confira que a sessão permanece. Tente escolher outra pasta: o perfil deve recusá-la. Feche a janela ao terminar.\n'
    "$APP/Contents/MacOS/Caderno"
    TEST_STATUS=$?
    if [ "$1" = "--sandbox-documentos" ] && [ "$TEST_STATUS" -eq 0 ]; then
        printf 'Reabrindo com o mesmo perfil. Autorize a pasta sintética da última base e confira a nota salva. Feche a janela ao terminar.\n'
        "$APP/Contents/MacOS/Caderno"
        TEST_STATUS=$?
    fi
    pause_before_exit
    exit "$TEST_STATUS"
fi

APP_UID=$(id -u)
TEST_DATA_DIR="/private/tmp/caderno-ui-test-$APP_UID"
if [ -L "$TEST_DATA_DIR" ]; then
    fail 'A pasta de teste é um symlink; não vou usá-la.'
fi

mkdir -p "$TEST_DATA_DIR" || fail 'Não consegui criar a pasta isolada de teste.'
DATA_OWNER=$(stat -f '%u' "$TEST_DATA_DIR") || fail 'Não consegui verificar a pasta de teste.'
if [ "$DATA_OWNER" != "$APP_UID" ]; then
    fail 'A pasta de teste existente não pertence a este usuário.'
fi
chmod 700 "$TEST_DATA_DIR" || fail 'Não consegui proteger a pasta de teste.'
PATH_PROBE_DIR=$(mktemp -d "$TEST_DATA_DIR/path-symlink-probe.XXXXXX") || fail 'Não consegui preparar o cenário sintético de symlink.'
mkdir -p "$PATH_PROBE_DIR/real-folder" || fail 'Não consegui preparar a pasta sintética de navegação.'
: > "$PATH_PROBE_DIR/real.cpv" || fail 'Não consegui preparar o arquivo sintético de symlink.'
ln -s "$PATH_PROBE_DIR/real.cpv" "$PATH_PROBE_DIR/alias.cpv" || fail 'Não consegui criar o symlink sintético de arquivo.'
ln -s "$PATH_PROBE_DIR/real-folder" "$PATH_PROBE_DIR/alias-folder" || fail 'Não consegui criar o symlink sintético de pasta.'

cd "$PROJECT_ROOT" || fail 'Não consegui entrar na pasta do projeto.'
export PYTHONPATH="$PROJECT_ROOT/src"
export PYTHONDONTWRITEBYTECODE=1
unset CADERNO_CONFIG_DIR 2>/dev/null || true
unset CADERNO_UI_TEST_PROFILE 2>/dev/null || true

printf 'Executando os testes automatizados da UI...\n'
"$PYTHON_BIN" -m pytest -q \
    tests/test_ui.py tests/test_ui_notes.py tests/test_ui_session_cleanup.py tests/test_preferences.py \
    tests/test_ui_contrast.py tests/test_ui_layout.py tests/test_markdown_preview.py \
    tests/test_image_attachments.py tests/test_clipboard_images.py tests/test_ui_calendar.py \
    tests/test_ui_write_audit.py tests/test_sandbox_paths.py tests/test_release_notes.py
TEST_STATUS=$?
if [ "$TEST_STATUS" -ne 0 ]; then
    printf 'Os testes da UI falharam; o aplicativo não será iniciado.\n'
    pause_before_exit
    exit "$TEST_STATUS"
fi

export CADERNO_CONFIG_DIR="$TEST_DATA_DIR"
export CADERNO_UI_TEST_PROFILE="$TEST_DATA_DIR"
if [ "${1:-}" = "--sessao" ]; then
    "$PYTHON_BIN" scripts/session_ui_smoke.py --result "$TEST_DATA_DIR/session-smoke.json"
    SESSION_STATUS=$?
    printf 'Resultado do ensaio da sessão: %s/session-smoke.json\n' "$TEST_DATA_DIR"
    pause_before_exit
    exit "$SESSION_STATUS"
fi
if [ "${1:-}" = "--integrado" ]; then
    export CADERNO_PACKAGE_UI_SMOKE_RESULT="$TEST_DATA_DIR/integrated-smoke.txt"
    "$PYTHON_BIN" scripts/package_ui_smoke.py
    INTEGRATED_STATUS=$?
    printf 'Resultado do ensaio integrado: %s\n' "$CADERNO_PACKAGE_UI_SMOKE_RESULT"
    pause_before_exit
    exit "$INTEGRATED_STATUS"
fi
if [ "${1:-}" = "--limite" ]; then
    "$PYTHON_BIN" scripts/capacity_scenario.py --profile "$TEST_DATA_DIR" || fail 'Não consegui criar o caderno sintético de capacidade.'
fi
printf '\nAbrindo o Caderno com perfil de teste em: %s\n' "$TEST_DATA_DIR"
printf 'Use somente cofres sintéticos neste perfil de teste.\n\n'
printf 'Passe o mouse sobre Criar base e Escolher base. Os controles ativos devem mostrar a mão do macOS e realçar suavemente; os desativados ficam com a seta. Novo texto deve ficar neutro até abrir a base. Confira a mão sobre a contagem vermelha clicável do calendário. No corpo da nota, confira o cursor de texto em I.\n'
printf 'Novidades da 1.4.7, imagens: numa nota, anexe uma imagem e cole um print. Ao lado de cada nome deve aparecer o tamanho, como · 184 kB, antes mesmo de salvar. Renomeie com um nome bem longo: o nome deve terminar em reticências, com o tamanho e os botões visíveis, também na janela mínima. Com três imagens ou mais, aumente a altura da janela: a lista deve mostrar uma, duas e depois três por vez; na janela mínima, apenas uma. Salve, feche e reabra: os tamanhos devem ser os mesmos.\n\n'
printf 'Novidades da 1.4.5, alterar senha: com uma base sintética aberta, clique em Alterar senha…, acima de Fechar base. Digite a senha atual errada: a janela deve avisar e continuar aberta. Teste também confirmação diferente e nova senha igual à atual. Cancele: nada deve mudar. Troque de verdade: a nota deve continuar aberta. Feche a base: a senha antiga deve ser recusada e a nova deve abrir, com notas e imagens iguais. Um backup exportado antes da troca deve abrir com a senha antiga. Com rascunho não salvo, o app deve perguntar antes. Com muitas coleções e a janela no menor tamanho, os quatro botões da base devem continuar visíveis.\n'
printf 'Novidades da 1.4.4, desempenho: abra uma base; depois da senha, a espera deve ser bem menor que na 1.4.3 (menos de 1 segundo numa base comum em Apple Silicon). Uma senha errada ainda deve ser recusada. Salve, feche e abra de novo: notas e imagens devem continuar iguais. Se a abertura ainda levar cerca de 2 segundos, rode scripts/build_pynacl.command --install.\n'
printf 'Novidades da 1.4.4, link da versão: passe o mouse sobre Versão 1.4.7, no canto superior direito; o texto deve ficar sublinhado, com a mão do macOS. Clique: a janela Novidades da versão 1.4.7 deve começar por esta versão e rolar até a 1.0, sem hashes nem dados de build. Feche com Escape, com Fechar e com o botão vermelho. Repita sem base e com um rascunho não salvo, que deve continuar intacto. Use Tab até o link e Enter para abrir pelo teclado.\n'
printf 'Novidades da 1.4.3, entrada: confira Versão 1.4.7 à direita, Caderno de pensamentos na barra lateral e Seu arquivo pessoal destacado. Sem base aberta não deve haver contadores, busca, filtros nem calendário. Escolher base e Criar base ficam lado a lado, com a mesma largura; abaixo, o texto explica por que o Caderno pede uma pasta. Repita com a janela no menor tamanho.\n'
printf 'Novidades da 1.4.3, salvar: em uma nota longa, pressione ⌃⌘L (Control + Command + L); a escrita deve expandir já em Modo Carta. Role até o meio, selecione um trecho e pressione ⌘S: modo, folha, seleção, cursor e rolagem não devem mudar, e ⌘Z ainda deve desfazer a última edição. ⌃⌘L alterna Carta e Largura ampla. Repita em Largura ampla, em Visualizar e no editor normal. ⌘N em Modo Carta deve abrir a nota nova também em Carta. Ao sair, título, coleção, imagens e texto devem voltar nessa ordem.\n'
printf 'Novidades da 1.4.3, editor: na menor janela, Excluir nota, Descartar alterações e Salvar devem aparecer inteiros, inclusive em Visualizar e com uma imagem anexada. Sem imagens, a área mostra só Nenhuma imagem. Um título longo termina com reticências na lista. Abra uma nota e pressione ⌘Z sem editar: o texto não deve sumir.\n'
printf 'Coleções na barra lateral: o + deve ficar centralizado com Coleções; ⌘K deve aparecer como atalho de busca rápida de coleções.\n'
printf 'Coleções: com notas em ao menos duas coleções, clique em cada nome e confira que a lista mostra somente aquela coleção, que a ativa fica realçada e que o contador de filtros acompanha. Clique de novo nela para limpar só esse filtro. Combine com busca, hashtags, favoritas e calendário. O rascunho aberto deve continuar intacto. A mão do macOS deve aparecer sobre coleções e botões ativos; confira também na miniatura que abre a imagem.\n'
printf 'Crie uma base sintética vazia e pressione ⌘N, indicado em Novo texto. O título da nova nota deve receber o cursor. Salve duas notas hoje. No Calendário, confira o dia e a contagem na mesma linha (ex.: 15 · 2). Clique no 2 vermelho para filtrar.\n'
printf 'Confira o novo ícone de perfil de rosto no canto superior esquerdo: o fundo transparente deve deixar a cor da barra lateral aparecer, sem retângulo branco. A barra lateral deve mostrar Novo texto, Coleções e os controles da base, sem Recentes, Favoritos ou Configurações. Os favoritos continuam disponíveis no editor e no filtro; a ordenação por data continua em Ordenar. No .app reconstruído, confira também o ícone do Dock.\n'
printf 'Para testar o alerta de 100 MB úteis, execute ./testar_ui.command --limite. Isso cria um cofre sintético novo próximo do teto; abra com a senha impressa, acrescente 300 letras à nota ativa e use Command+S: deve surgir Limite do caderno excedido, com o rascunho intacto. Remova as letras e salve novamente: deve funcionar. O modo normal não gera esse arquivo grande.\n'
printf 'Na janela, crie uma coleção pelo +: a entrada do nome e os alertas devem usar diálogos do próprio Caderno, com cores e fontes do tema. Escape cancela a entrada; Enter ou Criar confirma.\n'
printf 'Na barra lateral, use o clique direito (ou Control-clique no Mac) sobre Projetos. Escolha Renomear, troque para Trabalho e confirme que as notas continuam vinculadas. Abra o menu de contexto novamente e escolha Nova nota nesta coleção: a nota nova deve mostrar Projetos/Trabalho como coleção selecionada; salve e confira que aparece nela. Tente renomear para Geral, inclusive mudando maiúsculas: deve ser recusado. Cancele outro renomeio: o nome anterior deve permanecer.\n'
printf 'Associe a coleção a uma nota e informe hashtags como #ideia, #projeto. Tente criar outra coleção com o mesmo nome, inclusive mudando maiúsculas: o popup informa que ela já existe e não a cria.\n'
printf 'Os seletores de abrir/criar base e coleção devem usar janelas do Caderno. Abrir e criar começam em Documentos no uso normal. Para testar o painel nativo em uma subpasta de Documentos, use ./testar_ui.command --sandbox-documentos. No perfil sintético, deve permanecer na pasta indicada no Terminal. Teste navegar por pastas, filtrar bases .cpv e usar Cancelar/Escape; ao criar, informe um nome sem extensão e confirme que .cpv é acrescentado; informe também um nome .txt e confirme que o popup rejeita a extensão. Na pasta de prova impressa acima, tente abrir alias.cpv e entrar em alias-folder: ambos devem ser recusados com alerta, sem abrir nem navegar até o destino. A janela de coleção deve permitir escolher ou cancelar.\n'
printf 'Pasta de prova de symlinks: %s\n' "$PATH_PROBE_DIR"
printf 'Ao abrir uma base sintética, digite a senha no campo e pressione Enter: deve ter o mesmo efeito do botão Abrir base. Repita com senha incorreta: o alerta de falha deve aparecer; feche-o e tente abrir a base novamente.\n'
printf 'Na base aberta, busque termos de título, coleção, hashtag e conteúdo; a lista deve mostrar notas que contenham todos os termos. Escape limpa a busca; filtrar não deve apagar o rascunho aberto.\n'
printf 'No editor, clique no seletor de coleção: o modal deve mostrar os nomes das coleções, nunca IDs. Escolha outra coleção, confira o nome no botão, salve e reabra a base para confirmar a persistência da mudança.\n'
printf 'A janela não deve encolher abaixo da largura mínima. Com uma base aberta, a mensagem de boas-vindas dá lugar à busca e ao editor; ao fechar a base, a tela de entrada volta. No editor, o botão da coleção deve permanecer legível (nomes longos podem quebrar em linhas) e Salvar/Descartar devem ficar inteiros. Ao abrir uma nota salva, confira no topo as datas e horários de criação e última modificação; nota nova mostra Nota ainda não salva até ser gravada.\n'
printf 'Execute ./testar_ui.command --sessao para testar a contagem, ⌘B, ⌘I, 100 ciclos de foco, troca de bases e reabertura do Markdown.\n'
printf 'Na nota vazia, escreva “A noite caiu” no corpo. Confira 3 palavras antes de salvar e em Expandir escrita. Selecione noite e use ⌘B, depois ⌘I. Visualizar deve mostrar noite em negrito e itálico, ainda com 3 palavras.\n'
printf 'Volte a Editar e repita o atalho na palavra para retirar um estilo. Sem seleção, use ⌘I e digite entre os asteriscos. Confira o novo total e reabra após salvar.\n'
printf 'Altere uma nota, expanda a escrita e clique em Visualizar. Escape deve sair do foco sem diálogo. Pressione Escape novamente, cancele a confirmação e clique em Editar. Confira o rascunho intacto.\n'
printf 'Regressão de Fechar base com nota nova: use Command+N, digite título e corpo, expanda a escrita com Control+Command+E e clique Fechar base. Cancelar deve manter o cofre aberto e o rascunho intacto; repetir e escolher Descartar deve fechar o cofre, e a nota não deve existir ao reabrir; criar outra nota, escolher Salvar deve fechar o cofre, e a nota deve existir ao reabrir. Em cada etapa, a janela deve voltar a um estado conhecido e responsivo. Anote se uma nota nova ainda completamente vazia fecha sem diálogo.\n'
printf 'Abra Filtrar: escolha uma coleção e uma hashtag, aplique e confira que ambos restringem a lista junto com a busca. Use Todas as coleções/hashtags para limpar; Escape cancela sem alterar filtros. Fechar a base limpa os filtros.\n'
printf 'Abra Ordenar e experimente última edição, data de criação e título em ordem crescente/decrescente. A ordem escolhida deve mudar a lista e voltar ao padrão ao trocar de base.\n'
printf 'No editor, alterne ☆ Favoritar/★ Favorita, salve e feche/reabra a base: o estado deve persistir. Em Filtrar, marque Somente favoritas e confirme que notas não favoritas somem; desmarque para voltar à lista completa.\n'
printf 'Exportar nota: edite uma nota sem salvar e clique Exportar nota ao lado de Favoritar. Cancele a confirmação e confira que nenhum arquivo foi criado; confirme e confira o Markdown com o rascunho atual na mesma pasta da base. Repita com um título contendo barras e com um nome já exportado: o nome deve ser sanitizado e uma exportação anterior nunca deve ser substituída.\n'
printf 'Markdown: em uma nota sintética, escreva título, negrito, lista, bloco de código e as equações inline $x^2$ e de bloco $$\\sum_{i=0}^{n}i^2$$. Clique Visualizar: a formatação deve aparecer e as equações devem permanecer como texto com os delimitadores; HTML script deve ficar invisível, imagens mostram só o texto alternativo e links não abrem navegador. Nenhuma expressão deve virar imagem ou ser calculada, inclusive fórmulas complexas e fórmulas dentro de código. Clique Editar e confira a fonte intacta; salve, feche e reabra para confirmar que o Markdown original foi preservado. Teste Visualizar durante Expandir escrita e Escape para voltar.\n'
printf 'Anexos: selecione uma imagem PNG, JPEG, GIF ou WebP sintética pelo botão Adicionar imagem…; a lista deve mostrar miniatura, nome, Renomear e Remover. Renomeie pixel.png para campo.png: a extensão deve permanecer, o subtexto deve caber dentro da janela e a miniatura continuar abrindo. Tente informar campo.jpg para conteúdo PNG: deve recusar sem alterar o rascunho. Salve, feche e reabra para conferir o nome persistido. Tente cancelar a seleção, anexar texto renomeado como .png, arquivo acima de 8 MiB e imagem com dimensões excessivas: cancelamento não altera nada e arquivos inválidos devem ser recusados sem travar. Teste remover e escolher Descartar/Cancelar no diálogo de alterações pendentes.\n'
printf 'Clipboard: copie uma imagem PNG/TIFF sintética, clique Colar imagem e confira a miniatura. Repita com ⌘V e Ctrl+V no texto, antes e durante Expandir escrita. A imagem deve aparecer como rascunho e só entrar no cofre após Salvar. Com texto copiado, ⌘V deve continuar colando texto normalmente. Sem imagem, o botão deve informar que não há imagem; dados inválidos ou acima de 8 MiB devem ser recusados sem alterar a nota.\n'
printf 'Clique na miniatura antes e depois de salvar e reabrir a base. A imagem deve caber na tela, com a proporção original. Feche com Esc, Fechar ou o botão vermelho. O texto deve permanecer intacto.\n'
printf 'Clique em Remover e teste Cancelar, Esc e o botão vermelho. A imagem deve continuar na nota. Confirme Remover e descarte a edição para recuperá-la. Confirme de novo, salve e reabra a base para conferir a remoção.\n'
printf 'Calendário: abra Calendário, confira o mês da nota ativa e use Mês anterior/Próximo mês; a mudança de mês não deve alterar a lista ou o rascunho. Dias com notas mostram a contagem. Escolha um dia e confirme que só a lista filtra por data de criação local; o editor continua com o rascunho intacto. Combine o filtro com busca, coleção, hashtag e favoritas; Limpar data remove somente o filtro de data. Escape cancela sem alterar o filtro.\n'
printf 'Eventos reais: execute ./testar_ui.command --integrado para percorrer o calendário e os fluxos completos na janela. Com rascunho aberto, clique novamente na nota ativa, filtre e altere a ordenação: o editor deve manter texto, metadados e imagens, sem abrir confirmação de descarte.\n'
printf 'Sair com rascunho: repita pelo botão de fechar a janela, pelo menu Sair e por Command+Q. Cancelar deve manter a janela e o texto; Descartar deve fechar sem persistir a edição; Salvar deve fechar e permitir reabrir com a edição. Uma segunda tentativa enquanto o modal está aberto não deve criar outro diálogo.\n'
printf 'Preview: escreva CADERNO_CODE_0_TOKEN e um trecho entre crases na mesma linha. Visualizar deve manter o identificador literal; Editar e reabrir devem preservar a fonte original.\n'
printf 'Backup/restauração: com base sintética aberta, escolha Exportar backup…; confirme que o arquivo .cpv é criado e que uma cópia anterior à troca de senha continua usando a senha antiga. Tente exportar para arquivo existente: deve recusar sem sobrescrever. Faça alterações não salvas e teste Salvar, Descartar e Cancelar antes da operação; falha/cancelamento de salvamento deve interromper o backup. Em Restaurar backup…, escolha uma cópia, destino novo e confirme que a janela explica que a base atual permanece no arquivo original e o app passará a usar a nova. Senha errada ou arquivo corrompido deve deixar o destino ausente e manter a base atual aberta; a senha correta restaura uma cópia e troca a sessão ativa. Repita com destino já existente: não deve sobrescrever.\n'
printf 'Atalhos rápidos: ⌘J deve focar o corpo da nota e, se estiver em Visualizar, voltar a Editar. ⌘F deve abrir a busca, selecionar o texto atual e permitir substituí-lo; Escape limpa a busca. ⌘K abre Buscar coleção: digite parte do nome, use ↓/↑ e Enter para aplicar, escolha Todas as coleções para limpar o filtro, ou Escape para cancelar. Nenhum desses atalhos deve descartar nem trocar o rascunho.\n'
printf 'No editor, confirme que Expandir escrita indica ⌃⌘E (Control + Command + E). Expanda: navegação, lista e metadados devem sumir, e a área ampla deve acompanhar a janela. Clique Modo Carta: a folha deve ficar centralizada, com largura de página Carta e área de escrita semelhante ao Word em 100%%; a folha clara deve contrastar suavemente com o fundo quente da paleta, sem borda escura. Alterne Modo Carta/Largura ampla e confira que texto e cursor permanecem intactos. Repita em tela cheia e ao voltar à janela: a folha mantém largura e centralização, enquanto a altura disponível acompanha a janela. Teste também Visualizar/Editar e a rolagem. Enter no teclado numérico deve iniciar nova linha. Voltar ao caderno, Escape ou ⌃⌘E deve restaurar o editor e esconder o botão Modo Carta. Teste Salvar expandido e, com título vazio ou hashtag acima de 256 caracteres, confirme que a validação retorna ao campo visível.\n'
printf 'Exclusão de nota: com uma nota salva selecionada, clique Excluir nota. Cancele a confirmação e verifique que nota e anexo continuam. Edite o título sem salvar, tente excluir e escolha Cancelar no diálogo de alterações: rascunho e nota devem continuar. Repita escolhendo Descartar e confirme a exclusão: a nota e seus anexos devem sumir da base; feche e reabra para conferir. Em outra nota, escolha Salvar no diálogo de alterações antes de confirmar a exclusão; se o salvamento falhar, a exclusão deve ser interrompida.\n'
printf 'Selecione uma nota de uma coleção diferente de Geral e use Command+N: o editor de nota nova deve manter essa coleção selecionada. Salve e confira que a nota aparece na coleção escolhida.\n'
printf 'No seletor de coleção, teste ⌘S para salvar e Escape para abrir as opções de alterações pendentes.\n'
printf 'Salve, feche e reabra a base: coleção e hashtags devem continuar na nota.\n\n'
"$PYTHON_BIN" -m caderno
APP_STATUS=$?

printf '\nO Caderno foi fechado (código %s).\n' "$APP_STATUS"
pause_before_exit
exit "$APP_STATUS"
