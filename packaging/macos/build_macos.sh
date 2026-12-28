#!/usr/bin/env bash
set -euo pipefail

# Baut das macOS .app-Bundle (PyInstaller) und ein Drag-and-Drop .dmg fuer SSHCnfgr.
#
# Spiegelt packaging/appimage/build_appimage.sh und packaging/windows/build_windows.ps1:
#   1. Erzeugt sshcnfgr.png und sshcnfgr.icns aus src/sshcnfgr/assets/sshcnfgr.svg
#   2. Buendelt SSHCnfgr.app (Qt6-GUI + CLI/TUI) mit PyInstaller
#   3. Prueft Code-Signatur (ad-hoc oder optional per CODESIGN_IDENTITY)
#   4. Fuehrt CLI- und Qt-Offscreen-Smoke-Tests auf SSHCnfgr.app aus
#   5. Erzeugt dist/SSHCnfgr-<version>-macos-<arch>.dmg (inkl. Applications-Symlink)
#   6. Verifiziert das erzeugte .dmg per Read-Only-Mount und erzeugt SHA256SUMS
#
# Optionen:
#   --skip-dmg    Baut nur SSHCnfgr.app + Smoke-Tests ohne .dmg-Verpackung

SKIP_DMG=0
for arg in "$@"; do
  case "$arg" in
    --skip-dmg)
      SKIP_DMG=1
      ;;
    -h|--help)
      sed -n '4,16p' "$0"
      exit 0
      ;;
    *)
      echo "Unbekannte Option: $arg" >&2
      exit 1
      ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

if [ "$(uname -s)" != "Darwin" ]; then
  echo "Fehler: build_macos.sh muss unter macOS ausgefuehrt werden." >&2
  exit 1
fi

UV_BIN="${UV_BIN:-$(command -v uv || true)}"
if [ -z "$UV_BIN" ] && [ -x /opt/homebrew/bin/uv ]; then
  UV_BIN="/opt/homebrew/bin/uv"
fi
if [ -z "$UV_BIN" ]; then
  echo "Fehler: uv nicht gefunden. Bitte zuerst uv installieren." >&2
  exit 1
fi

PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
if [ -x "$PYTHON_BIN" ]; then
  VERSION="$("$PYTHON_BIN" -c "from sshcnfgr import __version__; print(__version__)")"
else
  VERSION="$("$UV_BIN" run --no-sync python -c "from sshcnfgr import __version__; print(__version__)")"
fi

ARCH="${ARCH:-$(uname -m)}"
BUILD_MACOS_DIR="$ROOT_DIR/build/macos"
ICON_DIR="$BUILD_MACOS_DIR/icons"
DMG_STAGE_DIR="$BUILD_MACOS_DIR/dmg-stage"
PYINST_DIR="$ROOT_DIR/build/pyinstaller-macos"
DIST_DIR="$ROOT_DIR/dist"
APP_BUNDLE="$PYINST_DIR/dist/SSHCnfgr.app"
APP_BIN="$APP_BUNDLE/Contents/MacOS/SSHCnfgr"

echo "==> Baue SSHCnfgr ${VERSION} fuer macOS (${ARCH})"

rm -rf "$BUILD_MACOS_DIR" "$PYINST_DIR"
mkdir -p "$ICON_DIR" "$DIST_DIR"

echo "==> Erzeuge macOS-Icons (.png + .icns)..."
if [ -x "$PYTHON_BIN" ]; then
  QT_QPA_PLATFORM=offscreen "$PYTHON_BIN" \
    "$ROOT_DIR/packaging/macos/generate_icons.py" \
    --svg "$ROOT_DIR/src/sshcnfgr/assets/sshcnfgr.svg" \
    --out-dir "$ICON_DIR"
else
  QT_QPA_PLATFORM=offscreen "$UV_BIN" run --no-sync python \
    "$ROOT_DIR/packaging/macos/generate_icons.py" \
    --svg "$ROOT_DIR/src/sshcnfgr/assets/sshcnfgr.svg" \
    --out-dir "$ICON_DIR"
fi

echo "==> Bundling mit PyInstaller (SSHCnfgr.app)..."
export PYINSTALLER_CONFIG_DIR="${PYINSTALLER_CONFIG_DIR:-$PYINST_DIR/cache}"
if [ -x "$ROOT_DIR/.venv/bin/pyinstaller" ]; then
  "$ROOT_DIR/.venv/bin/pyinstaller" \
    --noconfirm \
    --clean \
    --distpath "$PYINST_DIR/dist" \
    --workpath "$PYINST_DIR/work" \
    "$ROOT_DIR/packaging/macos/sshcnfgr.spec"
else
  "$UV_BIN" run --extra qt --with pyinstaller pyinstaller \
    --noconfirm \
    --clean \
    --distpath "$PYINST_DIR/dist" \
    --workpath "$PYINST_DIR/work" \
    "$ROOT_DIR/packaging/macos/sshcnfgr.spec"
fi

if [ ! -d "$APP_BUNDLE" ] || [ ! -x "$APP_BIN" ]; then
  echo "Fehler: Erwartetes App-Bundle fehlt: $APP_BUNDLE" >&2
  exit 1
fi

if [ -n "${CODESIGN_IDENTITY:-}" ]; then
  echo "==> Signiere SSHCnfgr.app mit Developer ID (${CODESIGN_IDENTITY})..."
  ENTITLEMENTS="$ROOT_DIR/packaging/macos/entitlements.plist"
  find "$APP_BUNDLE/Contents/Frameworks" -type f \( -name "*.dylib" -o -name "*.so" \) \
    -exec codesign --force --options runtime --timestamp --sign "$CODESIGN_IDENTITY" {} +
  find "$APP_BUNDLE/Contents/Frameworks" -type d -name "*.framework" \
    -exec codesign --force --options runtime --timestamp --sign "$CODESIGN_IDENTITY" {} +
  codesign --force --options runtime --timestamp --entitlements "$ENTITLEMENTS" \
    --sign "$CODESIGN_IDENTITY" "$APP_BIN"
  codesign --force --options runtime --timestamp --entitlements "$ENTITLEMENTS" \
    --sign "$CODESIGN_IDENTITY" "$APP_BUNDLE"
else
  echo "==> Verifiziere / erneuere Ad-hoc-Signatur fuer Apple Silicon..."
  if ! codesign --verify --deep --strict "$APP_BUNDLE" 2>/dev/null; then
    codesign --force --deep --sign - "$APP_BUNDLE"
  fi
fi

codesign --verify --deep --strict "$APP_BUNDLE"

echo "==> Smoke-Test auf SSHCnfgr.app..."
"$APP_BIN" --version
"$APP_BIN" --help >/dev/null

if [ "$SKIP_DMG" -eq 1 ]; then
  echo "==> --skip-dmg gesetzt: App-Bundle bereit unter $APP_BUNDLE"
  exit 0
fi

DMG_NAME="SSHCnfgr-${VERSION}-macos-${ARCH}.dmg"
DMG_PATH="$DIST_DIR/$DMG_NAME"
SHA_FILE="$DIST_DIR/SSHCnfgr-${VERSION}-macos-${ARCH}.SHA256SUMS.txt"

echo "==> Erstelle DMG-Staging-Verzeichnis..."
rm -rf "$DMG_STAGE_DIR" "$DMG_PATH"
mkdir -p "$DMG_STAGE_DIR"
ditto "$APP_BUNDLE" "$DMG_STAGE_DIR/SSHCnfgr.app"
ln -s /Applications "$DMG_STAGE_DIR/Applications"

echo "==> Erzeuge komprimiertes DMG (${DMG_NAME})..."
hdiutil create \
  -volname "SSHCnfgr ${VERSION}" \
  -srcfolder "$DMG_STAGE_DIR" \
  -ov \
  -format UDZO \
  "$DMG_PATH"

MOUNT_POINT="$BUILD_MACOS_DIR/dmg-verify"
mkdir -p "$MOUNT_POINT"
cleanup_mount() {
  if mount | grep -q "on $MOUNT_POINT "; then
    hdiutil detach "$MOUNT_POINT" -quiet || hdiutil detach "$MOUNT_POINT" -force -quiet || true
  fi
}
trap cleanup_mount EXIT

echo "==> Verifiziere DMG per Read-Only-Mount..."
hdiutil attach "$DMG_PATH" -nobrowse -readonly -mountpoint "$MOUNT_POINT" -quiet
test -d "$MOUNT_POINT/SSHCnfgr.app"
test -L "$MOUNT_POINT/Applications"
"$MOUNT_POINT/SSHCnfgr.app/Contents/MacOS/SSHCnfgr" --version
cleanup_mount
trap - EXIT

(cd "$DIST_DIR" && shasum -a 256 "$DMG_NAME" > "$SHA_FILE")

echo "==> Fertig:"
ls -lh "$DMG_PATH" "$SHA_FILE"
cat "$SHA_FILE"
