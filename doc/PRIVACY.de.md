# Datenschutzerklärung — SSHCnfgr

> **English version:** [PRIVACY.md](../PRIVACY.md)

Stand: 2027-01-02

## 1. Überblick (Lokal-zuerst-Prinzip)

**SSHCnfgr** ist ein quelloffenes, vollständig lokal ausgeführtes Werkzeug (Qt6-Desktop-GUI, Textual-TUI und Click-CLI) zur Verwaltung von OpenSSH-Client-Konfigurationen.

SSHCnfgr arbeitet ausschließlich lokal auf dem eigenen Gerät:

- **Keine Telemetrie, kein Tracking, keine Nutzungsanalyse und keine automatischen Absturzberichte.**
- **Keine Benutzerkonten und keine Cloud-Synchronisation.**
- **Es werden keine Daten an den Entwickler oder an externe Dienste von SSHCnfgr übertragen.**

## 2. Lokal gespeicherte Daten

SSHCnfgr speichert im Wesentlichen dieselben Verbindungsmetadaten, die OpenSSH ohnehin in `~/.ssh/config` ablegt, ergänzt um Strukturierungsdaten für die Oberfläche:

- **Datenbankdatei (`~/.ssh/sshcnfgr.toml`, unter Windows `%USERPROFILE%\.ssh\sshcnfgr.toml`):**
  - Host-Einträge: Aliase, Hostnamen/FQDNs, optionale aufgelöste IP-Adressen, Benutzernamen, Ports, Aktiv-Status, Gruppenzuordnungen, Tags sowie zusätzliche OpenSSH-Direktiven (`extra_options`, z. B. `ProxyJump`, `ForwardAgent`, `IdentityAgent`).
  - Gruppendefinitionen: Gruppenname, Beschreibung und Gruppen-Defaults.
  - Identity-Profile: Profilname, lokale Dateipfade (`identity_file`, `public_key_file`), Herkunft, Aktiv-Status sowie unkritische Metadaten-Vorschauen aus `.pub`-Dateien (Schlüsseltyp und Kommentar).
  - Globale OpenSSH-Defaults (`global_options`) sowie lokale UI-Einstellungen (`[ui]`, z. B. TUI-Theme).
- **Generierte OpenSSH-Konfiguration (`~/.ssh/config.generated` oder frei gewählter Exportpfad):**
  - Enthält ausschließlich aktive Hosts, optionale `# IP:`-Kommentare, `Match originalhost`-Gruppenblöcke und globale Defaults.
- **Optionale Logdatei:**
  - Standardmäßig deaktiviert; wird nur angelegt, wenn beim CLI-Start explizit `--log-file` angegeben wird.

**Inhalte privater SSH-Schlüssel werden niemals gelesen, kopiert, übertragen oder gespeichert.** SSHCnfgr speichert ausschließlich Dateipfade und optionale `.pub`-Metadaten.

## 3. Optionales DNS- und Netzwerkverhalten

- Standardmäßig baut SSHCnfgr **keinerlei Netzwerkverbindungen** auf.
- Optionale DNS-Hilfsfunktionen (**„Per DNS prüfen“** bei der Dublettensuche sowie **„DNS (FQDN/IP)“** / **„DNS anreichern“** in der Qt6-GUI) laufen **ausschließlich auf ausdrückliche Nutzeraktion**.
- Dabei nutzt SSHCnfgr den lokal im Betriebssystem konfigurierten DNS-Resolver (Standard-Forward- und Reverse-DNS über `socket.getaddrinfo` / `socket.gethostbyaddr`), um Kurznamen um FQDNs/IP-Adressen zu ergänzen oder versteckte Dubletten zwischen Hostname und IP zu erkennen.
- Es werden dabei keine Daten an den Entwickler übermittelt.

## 4. Lokale Backups

Vor jedem Überschreiben von `sshcnfgr.toml` oder einer generierten OpenSSH-Config legt SSHCnfgr automatisch ein lokales Zeitstempel-Backup (`*.bak.YYYYMMDD-HHMMSS`) im selben Verzeichnis an, um versehentlichem Datenverlust vorzubeugen. Auch diese Dateien verbleiben ausschließlich lokal.

## 5. Speicherdauer, Löschung und Nutzerkontrolle

- **Volle Kontrolle beim Nutzer:** Alle Daten verbleiben ausschließlich lokal und nur so lange, wie die jeweiligen Dateien auf dem Gerät behalten werden.
- **Explizite Steuerung:** Import aus `~/.ssh/config`, Einlesen von `.pub`-Keys aus `~/.ssh`, optionale DNS-Abfragen, Deaktivieren/Löschen von Einträgen und der Export der SSH-Config erfolgen ausschließlich auf ausdrückliche Aktion.
- **Löschung:** Einzelne Einträge lassen sich jederzeit in der GUI/TUI bearbeiten, deaktivieren oder löschen. Um alle von SSHCnfgr gespeicherten Daten vollständig zu entfernen, genügt das Löschen von `~/.ssh/sshcnfgr.toml`, `~/.ssh/config.generated` sowie eventueller `*.bak.*`-Backup-Dateien im Verzeichnis `~/.ssh` (bzw. dem gewählten Exportpfad). Bei einer Deinstallation werden keine Daten übertragen.

## 6. Sicherheit

- **Dateirechte:** Auf POSIX-Systemen (Linux/macOS) setzt SSHCnfgr für `sshcnfgr.toml`, `config.generated` und Backup-Dateien restriktive Rechte (`0600`, nur Eigentümer lesen/schreiben) und legt `~/.ssh` bei Neuanlage mit `0700` an. Unter Windows gelten die regulären benutzerbezogenen NTFS-Rechte von `%USERPROFILE%\.ssh`.
- **Atomares Schreiben:** Konfigurationsdateien werden zunächst in eine temporäre `.tmp`-Datei geschrieben und atomar ausgetauscht, um beschädigte Dateien zu verhindern.
- **Keine Geheimnisse:** Private Schlüsseldateien und Passphrasen werden nicht gelesen oder gespeichert.
- Hinweise zur Meldung von Sicherheitslücken finden sich in [SECURITY.md](../SECURITY.md).

## 7. Kontakt

- **Maintainer:** Thomas Baer (`thomas.baer@tbaer.de`)
- **Projekt & Issues:** https://github.com/thomsbe/SSHCnfgr
