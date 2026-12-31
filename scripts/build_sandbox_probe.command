#!/bin/sh

set -eu

PROJECT_ROOT=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
APP_ICON="$PROJECT_ROOT/src/caderno/assets/icon.png"
BUILD_ROOT="${CADERNO_SANDBOX_BUILD_DIR:-$PROJECT_ROOT/build/macos-arm64/sandbox-probe}"
ENTITLEMENTS="$PROJECT_ROOT/scripts/sandbox.entitlements"
case "${1:-}" in
    '') ;;
    --mvp) ENTITLEMENTS="$PROJECT_ROOT/scripts/sandbox_app.entitlements" ;;
    *) exit 2 ;;
esac
mkdir -p "$BUILD_ROOT/pyinstaller-config"
BUILD_ROOT=$(CDPATH= cd "$BUILD_ROOT" && pwd)
export PYINSTALLER_CONFIG_DIR="$BUILD_ROOT/pyinstaller-config"
export PYTHONDONTWRITEBYTECODE=1

"$PYTHON_BIN" "$PROJECT_ROOT/scripts/build_manifest.py" --output "$BUILD_ROOT/build-manifest.json"
"$PYTHON_BIN" -m PyInstaller \
    --noconfirm --clean --onedir --windowed --debug=bootloader \
    --name CadernoSandboxProbe \
    --osx-bundle-identifier org.caderno.sandbox-probe \
    --paths "$PROJECT_ROOT/src" \
    --icon "$APP_ICON" --add-data "$APP_ICON:caderno/assets" \
    --exclude-module matplotlib --exclude-module numpy \
    --add-data "$BUILD_ROOT/build-manifest.json:." \
    --collect-all nacl --collect-all cffi \
    --distpath "$BUILD_ROOT/dist" \
    --workpath "$BUILD_ROOT/work" \
    --specpath "$BUILD_ROOT/spec" \
    "$PROJECT_ROOT/scripts/sandbox_probe.py"

# Os binários internos já estão assinados pelo PyInstaller. Aplicar o
# entitlement somente ao executável principal, preservando essas assinaturas.
APP_BUNDLE="$BUILD_ROOT/dist/CadernoSandboxProbe.app"
cmp "$BUILD_ROOT/build-manifest.json" "$APP_BUNDLE/Contents/Resources/build-manifest.json"
codesign --force --sign - --entitlements "$ENTITLEMENTS" "$APP_BUNDLE"
codesign --verify --deep --strict "$APP_BUNDLE"
codesign -d --entitlements :- "$APP_BUNDLE"
"$PYTHON_BIN" "$PROJECT_ROOT/scripts/build_manifest.py" --output "$BUILD_ROOT/build-manifest.json" --verify
