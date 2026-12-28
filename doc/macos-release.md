# macOS App-Bundle & DMG-Release

Dieses Dokument beschreibt den lokalen Build sowie den automatischen GitHub-Actions-Release-Build des macOS-Installers (`SSHCnfgr-<version>-macos-<arch>.dmg`).

## Architektur des macOS-Bundles

[sshcnfgr.spec](../packaging/macos/sshcnfgr.spec) baut ein eigenstaendiges macOS-`.app`-Bundle (`SSHCnfgr.app`) mit Python, PySide6/Qt6 und Textual/Click:

- **Doppelklick auf `SSHCnfgr.app` (Finder / Spotlight / Dock):** startet direkt die Qt6-GUI.
- **CLI & TUI aus dem Terminal:** dieselbe Binary unter `SSHCnfgr.app/Contents/MacOS/SSHCnfgr` unterstuetzt alle CLI- und TUI-Befehle (`--help`, `tui`, `import`, `generate`, …).
- **Optionaler CLI-Symlink:**
  ```bash
  mkdir -p ~/.local/bin
  ln -sf /Applications/SSHCnfgr.app/Contents/MacOS/SSHCnfgr ~/.local/bin/sshcnfgr
  ```
  Wird das Bundle ueber einen Symlink namens `sshcnfgr` ohne Argumente aufgerufen, startet automatisch die Textual-TUI (identisch zur `uv tool install`-Installation); mit `sshcnfgr gui` startet die Qt6-GUI.

## Lokaler Build unter macOS

Voraussetzungen:
- macOS 12+ (Apple Silicon `arm64` oder Intel `x86_64`)
- `uv` und Python 3.12+ (`uv sync --python 3.12 --extra qt`)
- macOS-Bordmittel `codesign`, `hdiutil` und `ditto` (standardmaessig vorhanden)

Build ausfuehren:

```bash
# Nur SSHCnfgr.app + Icons + Smoke-Tests (ohne .dmg):
./packaging/macos/build_macos.sh --skip-dmg

# Komplettes DMG (dist/SSHCnfgr-<version>-macos-<arch>.dmg + SHA256SUMS):
./packaging/macos/build_macos.sh
```

Das Skript:
1. Rendert `sshcnfgr.png` und `sshcnfgr.icns` (16–1024 px via PySide6 als PNG-in-ICNS) aus `src/sshcnfgr/assets/sshcnfgr.svg`.
2. Bundelt `SSHCnfgr.app` mit PyInstaller.
3. Prueft bzw. erneuert die Ad-hoc-Signatur (`codesign --verify --deep --strict`), damit das Bundle auf Apple Silicon lauffaehig ist.
4. Fuehrt CLI-Smoke-Tests (`--version`, `--help`) aus.
5. Erzeugt ein komprimiertes Drag-and-Drop-DMG (`UDZO`) mit `SSHCnfgr.app` und `Applications`-Symlink, verifiziert es per Read-Only-Mount und schreibt `SHA256SUMS.txt`.

## Hinweis zu Gatekeeper & Code-Signing

Ohne Apple Developer ID Zertifikat wird `SSHCnfgr.app` **ad-hoc signiert**.

- **Lokal selbst gebautes DMG:** startet auf dem eigenen Mac direkt ohne Gatekeeper-Quarantaene.
- **Aus dem Internet heruntergeladenes (nicht notarisiertes) DMG:** macOS setzt das Quarantaene-Attribut (`com.apple.quarantine`). Zum erstmaligen Starten entweder in den *Systemeinstellungen → Datenschutz & Sicherheit* freigeben („Dennoch oeffnen“) oder im Terminal entfernen:
  ```bash
  xattr -dr com.apple.quarantine /Applications/SSHCnfgr.app
  ```
- **Optionales Developer-ID-Signing:** Falls ein Apple Developer ID Zertifikat im Schluesselbund vorhanden ist, kann es direkt beim Build mitgegeben werden:
  ```bash
  CODESIGN_IDENTITY="Developer ID Application: Dein Name (TEAMID)" ./packaging/macos/build_macos.sh
  ```
  Dabei werden automatisch Hardened Runtime (`--options runtime`) und [entitlements.plist](../packaging/macos/entitlements.plist) angewendet.

## Automatischer Release-Build (GitHub Actions)

Der Workflow [.github/workflows/macos-dmg.yml](../.github/workflows/macos-dmg.yml) laeuft bei jedem veroeffentlichten GitHub Release (oder manuell per `workflow_dispatch`) auf `macos-latest` (`arm64`) und laedt `SSHCnfgr-<version>-macos-arm64.dmg` sowie `SSHCnfgr-<version>-macos-arm64.SHA256SUMS.txt` als Release-Assets hoch.
