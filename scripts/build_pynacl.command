#!/bin/sh

# Recompila o PyNaCl fixado em requirements.txt com otimização. A wheel oficial
# para macOS traz um libsodium sem -O3, várias vezes mais lento em arm64.
# Versão, algoritmos e formato CPV1 são os mesmos; só muda a compilação.

set -eu

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

VERSION=1.6.2
SDIST_SHA256=018494d6d696ae03c7e656e5e74cdfd8ea1326962cc401bcf018f1ed8436811c
PROJECT_ROOT=$(CDPATH= cd "$(dirname "$0")/.." >/dev/null 2>&1 && pwd)
PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
OUTPUT="${CADERNO_PYNACL_DIR:-$PROJECT_ROOT/build/pynacl}"
INSTALL=false
case "${1:-}" in
    '') ;;
    --install) INSTALL=true ;;
    *) fail 'Uso: scripts/build_pynacl.command [--install]' ;;
esac

[ "$(uname -s)" = "Darwin" ] && [ "$(uname -m)" = "arm64" ] || fail 'Esta compilação requer macOS em Apple Silicon.'
[ -x "$PYTHON_BIN" ] || fail 'Não encontrei o ambiente Python em .venv.'
grep -qx "PyNaCl==$VERSION" "$PROJECT_ROOT/requirements.txt" || fail 'A versão deste script diverge de requirements.txt.'

mkdir -p "$OUTPUT"
SDIST="$OUTPUT/pynacl-$VERSION.tar.gz"
if [ ! -f "$SDIST" ]; then
    "$PYTHON_BIN" -m pip download --disable-pip-version-check --no-binary pynacl --no-deps \
        --no-build-isolation -d "$OUTPUT" "PyNaCl==$VERSION"
fi
printf '%s  %s\n' "$SDIST_SHA256" "$SDIST" | shasum -a 256 -c - || fail 'O código-fonte baixado não confere com o hash fixado.'

# CFLAGS explícito: ao receber a variável sem -O, o configure do libsodium não a acrescenta.
# Sem -march=native, para o app funcionar em qualquer Mac arm64.
export MACOSX_DEPLOYMENT_TARGET=14.0 ARCHFLAGS='-arch arm64' _PYTHON_HOST_PLATFORM=macosx-14.0-arm64
export CFLAGS='-O3 -arch arm64' LDFLAGS='-arch arm64'
LIBSODIUM_MAKE_ARGS="-j$(sysctl -n hw.perflevel0.physicalcpu)"
export LIBSODIUM_MAKE_ARGS
# A montagem inclui `make check`, a bateria de testes do próprio libsodium.
"$PYTHON_BIN" -m pip wheel --disable-pip-version-check --no-cache-dir --no-deps \
    --no-build-isolation -w "$OUTPUT" "$SDIST"
set -- "$OUTPUT/pynacl-$VERSION"-*arm64.whl
[ -f "$1" ] || fail 'A wheel arm64 não foi gerada.'
shasum -a 256 "$1"

if [ "$INSTALL" = true ]; then
    "$PYTHON_BIN" -m pip install --disable-pip-version-check --no-deps --force-reinstall "$1"
fi
