#!/bin/sh

# Monta o aplicativo em Swift, com App Sandbox e assinatura local (ad-hoc).
# Resultado: build/swift/Caderno Swift.app, na raiz do projeto.

set -eu

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

PACKAGE=$(CDPATH= cd "$(dirname "$0")/.." >/dev/null 2>&1 && pwd)
ROOT=$(dirname "$PACKAGE")
OUTPUT="$ROOT/build/swift"
APP="$OUTPUT/Caderno Swift.app"
VERSION=$(sed -n 's/.*static let version = "\(.*\)"/\1/p' "$PACKAGE/Sources/Nucleo/LocalFiles.swift")
BUNDLE_ID=org.caderno.pensamentos.swift

[ -f "$ROOT/build/libsodium/lib/libsodium.a" ] || fail 'Rode antes prototipo-swift/scripts/build_libsodium.command.'
[ -x "$ROOT/.venv/bin/python" ] || fail 'O ambiente Python do projeto é necessário para preparar as novidades.'
[ ! -e "$APP" ] || fail "Já existe um aplicativo em $APP. Mova-o antes de montar outro."

cd "$PACKAGE"
# O mapa de prefixos evita gravar pastas deste computador no executável.
swift build -c release --product Caderno -Xswiftc -gnone -Xswiftc -file-prefix-map -Xswiftc "$PACKAGE=/caderno"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/caderno-swift.XXXXXX")
STAGED="$WORK/Caderno Swift.app"
CONTENTS="$STAGED/Contents"
mkdir -p "$CONTENTS/MacOS" "$CONTENTS/Resources" "$WORK/Caderno.iconset"
cp .build/release/Caderno "$CONTENTS/MacOS/Caderno"
strip -S -x "$CONTENTS/MacOS/Caderno"
cp "$ROOT/src/caderno/assets/icon.png" "$CONTENTS/Resources/simbolo.png"
# Recusa a montagem se o CHANGELOG não começar pelas novidades desta versão.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$ROOT/src" "$ROOT/.venv/bin/python" -c '
import sys
from pathlib import Path
from caderno.release_notes import public_notes
Path(sys.argv[3]).write_text(public_notes(Path(sys.argv[1]).read_text("utf-8"), sys.argv[2]), "utf-8")
' "$PACKAGE/CHANGELOG.md" "$VERSION" "$CONTENTS/Resources/novidades.md"
cp "$PACKAGE/RECURSOS.md" "$CONTENTS/Resources/recursos.md"
for SIZE in 16 32 128 256 512; do
    sips -z $SIZE $SIZE "$PACKAGE/macos/icone.png" --out "$WORK/Caderno.iconset/icon_${SIZE}x${SIZE}.png" >/dev/null
    sips -z $((SIZE * 2)) $((SIZE * 2)) "$PACKAGE/macos/icone.png" --out "$WORK/Caderno.iconset/icon_${SIZE}x${SIZE}@2x.png" >/dev/null
done
iconutil -c icns "$WORK/Caderno.iconset" -o "$CONTENTS/Resources/Caderno.icns"
cat > "$CONTENTS/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>pt-BR</string>
    <key>CFBundleLocalizations</key><array><string>pt-BR</string></array>
    <key>CFBundleExecutable</key><string>Caderno</string>
    <key>CFBundleIconFile</key><string>Caderno</string>
    <key>CFBundleIdentifier</key><string>$BUNDLE_ID</string>
    <key>CFBundleName</key><string>Caderno Swift</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>${VERSION%%-*}</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>LSMinimumSystemVersion</key><string>14.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSPrincipalClass</key><string>NSApplication</string>
</dict>
</plist>
PLIST
plutil -lint "$CONTENTS/Info.plist" >/dev/null
# Nenhum caminho pessoal pode sair no pacote.
if grep -rlaE "/Users/|$(id -un)" "$STAGED"; then fail 'O pacote contém caminhos ou o nome do usuário deste computador.'; fi
codesign --force --options runtime --sign - --entitlements macos/Caderno.entitlements "$STAGED"
codesign --verify --strict "$STAGED"
mkdir -p "$OUTPUT"
mv "$STAGED" "$APP"
printf 'Aplicativo pronto: %s\n' "$APP"
du -sh "$APP" | cut -f1
