#!/bin/sh

# Roda os testes automáticos do protótipo em Swift, sem abrir janelas.
# Os argumentos seguem para `swift test`, por exemplo: --filter CofreTests

set -eu
cd "$(dirname "$0")/.."
# Sem o Xcode, o módulo de testes da Apple fica nas Command Line Tools.
TOOLS=$(xcode-select -p)/Library/Developer
if [ -d "$TOOLS/Frameworks/Testing.framework" ]; then
    set -- -Xswiftc -F -Xswiftc "$TOOLS/Frameworks" -Xlinker -F -Xlinker "$TOOLS/Frameworks" \
        -Xlinker -rpath -Xlinker "$TOOLS/Frameworks" -Xlinker -rpath -Xlinker "$TOOLS/usr/lib" "$@"
fi
exec swift test "$@"
