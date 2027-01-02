#!/bin/sh

# Testes e ensaio manual do Caderno em Swift, somente com dados sintéticos.
#   ./testar_ui.command          roda os testes e abre o app a partir da fonte
#   ./testar_ui.command --app    abre o aplicativo montado, com App Sandbox
#   ./testar_ui.command --sem-janela    roda só os testes automáticos

set -eu

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

PACKAGE=$(CDPATH= cd "$(dirname "$0")" >/dev/null 2>&1 && pwd)
ROOT=$(dirname "$PACKAGE")
MODE=${1:-}
cd "$PACKAGE"
export CADERNO_ICONE="$ROOT/src/caderno/assets/icon.png" CADERNO_CHANGELOG="$PACKAGE/CHANGELOG.md" CADERNO_RECURSOS="$PACKAGE/RECURSOS.md"

[ -f "$ROOT/build/libsodium/lib/libsodium.a" ] || fail 'Rode antes scripts/build_libsodium.command.'
if [ "$MODE" != "--app" ]; then
    scripts/testar.command || fail 'Falha nos testes automáticos.'
    swift build
    .build/debug/Ensaio --interacao || fail 'Falha no ensaio de atalhos, edição e rascunhos.'
fi
[ "$MODE" != "--sem-janela" ] || exit 0

PROFILE="$ROOT/build/swift-teste"
[ ! -L "$PROFILE" ] || fail 'A pasta de teste é um link; não vou usá-la.'
mkdir -p -m 700 "$PROFILE/base"
cp "$ROOT/tests/fixtures/pixel.png" "$PROFILE/base/amostra.png"
cp "$ROOT/tests/fixtures/cofre_referencia.cpv" "$PROFILE/base/cofre antigo (1.4.3).cpv"
export CADERNO_UI_TEST_PROFILE="$PROFILE/base"

cat <<ROTEIRO

Pasta sintética: $PROFILE/base
O app recusa arquivos fora dela. Use apenas textos e senhas inventados.

 1. Cofre antigo: Escolher base > "cofre antigo (1.4.3).cpv", senha "sênha de referência".
    Esperado: abre com uma só janela do macOS, sem autorizar pasta, e mostra a nota e a imagem.
 2. Feche a base (menu "..." no canto inferior esquerdo) e use Criar base.
    Esperado: a janela de salvar do macOS, depois a senha e a confirmação.
 3. Escreva título e texto. Selecione uma palavra: Cmd+B e Cmd+I. Cmd+Z desfaz de uma vez.
 4. Ctrl+Cmd+L abre a Carta. Digite e use Cmd+S. Esperado: nada muda na tela e o cursor fica no lugar.
 5. Esc volta. Altere o texto e clique em outra nota. Esperado: salvar, descartar ou cancelar.
 6. Arraste amostra.png para a área de imagens e cole um print com Cmd+V no texto.
    Esperado: miniatura, nome e tamanho em kB; "..." renomeia e remove. Clique amplia e mostra
    a imagem inteira, sem cortes; repita com um recorte largo e com um alto.
 7. Filtros: coleção, etiqueta, favoritas e calendário combinam; "Limpar" retira todos. Cmd+K e Cmd+F.
 8. Menu "...": exporte um backup, altere a senha e restaure o backup com a senha antiga.
 9. Encerre com Cmd+Q e um rascunho alterado. Esperado: a pergunta aparece antes de fechar.
10. Abra de novo. Esperado: pede só a senha da última base, sem escolher arquivo ou pasta.
11. Uso da base, no canto inferior esquerdo. Esperado: "Menos de 1 MB" na base nova; depois de salvar
    imagens que somem mais de 1 MB, "1 de 100 MB" ou mais. Parar o ponteiro ali mostra o valor exato.
12. Com uma base aberta, botão direito no ícone do Caderno no Dock > "Abrir nova janela".
    Esperado: tela de entrada, sem pedir senha. Escolha a base que já está aberta: aparece um aviso.
    Crie outra base. Cmd+S, busca e Cmd+Z valem só para a janela em uso.
13. Deixe um rascunho em cada janela e use Cmd+Q. Cancele na segunda pergunta: as duas continuam abertas.
14. Ctrl+Cmd+L e "Justificar". Esperado: margens retas, com hífens só na tela; cursor no lugar e nenhum
    rascunho novo. Escreva, use Cmd+Z e "Visualizar". Fora da Carta, o texto volta à esquerda.
15. Botão de exportar > "Salvar em PDF…". Esperado: janela do macOS com o título da nota como nome, na
    pasta da base; depois, o aviso "PDF salvo". Abra o arquivo: texto, acentos e imagens inteiras.
16. Copie um trecho de uma página e outro de um arquivo .md aberto num editor; cole com Cmd+V no texto.
    Esperado: o texto entra sem formatação, com o Markdown intacto, e Cmd+Z o retira de uma vez.
17. Clique na versão, no alto à direita: abas Recursos e Novidades. "Sobre o Caderno", ali e no menu
    Caderno, mostra nome, versão e autor; o link abre a página do projeto no navegador.
18. Numa nota com três ou mais imagens, clique na primeira e use as setas direita e esquerda.
    Esperado: "2 de 3" na barra, janela do mesmo tamanho e parada nas pontas. Esc fecha a imagem, o Sobre
    e a janela da versão.

ROTEIRO
if [ "$MODE" = "--app" ]; then
    APP="$ROOT/build/swift/Caderno Swift.app/Contents/MacOS/Caderno"
    [ -x "$APP" ] || fail 'Monte antes o aplicativo com scripts/montar_app.command.'
    exec "$APP"
fi
export CADERNO_CONFIG_DIR="$PROFILE/config"
exec .build/debug/Caderno
