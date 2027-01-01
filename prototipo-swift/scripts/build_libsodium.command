#!/bin/sh

# Compila a libsodium estática usada pelo Caderno em Swift, a partir do mesmo
# código-fonte oficial (sdist do PyNaCl) que o app em Python usa, com hash fixado.

set -eu

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

VERSION=1.6.2
SDIST_SHA256=018494d6d696ae03c7e656e5e74cdfd8ea1326962cc401bcf018f1ed8436811c
PROJECT_ROOT=$(CDPATH= cd "$(dirname "$0")/../.." >/dev/null 2>&1 && pwd)
SDIST="$PROJECT_ROOT/build/pynacl/pynacl-$VERSION.tar.gz"
OUTPUT="$PROJECT_ROOT/build/libsodium"

[ "$(uname -s)" = "Darwin" ] && [ "$(uname -m)" = "arm64" ] || fail 'Esta compilação requer macOS em Apple Silicon.'
[ -f "$SDIST" ] || fail 'Código-fonte ausente: rode antes scripts/build_pynacl.command na raiz do projeto.'
printf '%s  %s\n' "$SDIST_SHA256" "$SDIST" | shasum -a 256 -c - || fail 'O código-fonte não confere com o hash fixado.'

WORK=$(mktemp -d "${TMPDIR:-/tmp}/caderno-libsodium.XXXXXX")
tar -xzf "$SDIST" -C "$WORK"
cd "$WORK/pynacl-$VERSION/src/libsodium"
# Sem -march=native, para o app funcionar em qualquer Mac arm64.
export MACOSX_DEPLOYMENT_TARGET=14.0 CFLAGS='-O3 -arch arm64' LDFLAGS='-arch arm64'
JOBS=$(sysctl -n hw.perflevel0.physicalcpu)
./configure --disable-shared --enable-static --disable-debug --disable-dependency-tracking --prefix="$OUTPUT"
make -j"$JOBS"
# Bateria de testes da própria libsodium.
make -j"$JOBS" check
make install
[ -f "$OUTPUT/lib/libsodium.a" ] || fail 'A biblioteca estática não foi gerada.'
printf 'libsodium pronta em %s\n' "$OUTPUT"
