# Privacy Policy — SSHCnfgr

> **Deutschsprachige Fassung:** [doc/PRIVACY.de.md](doc/PRIVACY.de.md)

Last updated: 2027-01-02

## 1. Overview (Local-First Design)

**SSHCnfgr** is an open-source, locally executed tool (Qt6 desktop GUI, Textual TUI, and Click CLI) for managing OpenSSH client host configurations.

SSHCnfgr operates entirely on your local device:

- **No telemetry, analytics, or crash reporting.**
- **No user accounts or cloud synchronization.**
- **No data is transmitted to the developer or any third-party service operated by SSHCnfgr.**

## 2. Locally Persisted Data

SSHCnfgr stores essentially the same SSH client connection metadata that OpenSSH itself stores in `~/.ssh/config`, plus organizational metadata needed by the application:

- **Database file (`~/.ssh/sshcnfgr.toml`, on Windows `%USERPROFILE%\.ssh\sshcnfgr.toml`):**
  - Host entries: alias names, hostnames/FQDNs, optional resolved IP addresses, usernames, ports, enabled/disabled state, group memberships, tags, and custom OpenSSH directives (`extra_options` such as `ProxyJump`, `ForwardAgent`, `IdentityAgent`).
  - Group definitions: group names, descriptions, and default SSH parameters.
  - Identity profiles: profile names, local file paths (`identity_file`, `public_key_file`), discovery source, enabled state, and non-sensitive public-key metadata previews (key type and comment read from `.pub` files).
  - Global OpenSSH defaults (`global_options`) and local UI preferences (`[ui]`, e.g., TUI theme).
- **Generated OpenSSH config (`~/.ssh/config.generated`, or a user-chosen export path):**
  - Contains only active host entries, optional `# IP:` comments, group `Match originalhost` blocks, and global defaults.
- **Optional log file:**
  - Disabled by default. Only created if explicitly requested via the `--log-file` CLI flag.

**Private SSH keys are never read, copied, transmitted, or stored.** SSHCnfgr only stores file paths and optional `.pub` public-key metadata.

## 3. Optional DNS & Network Behavior

- By default, SSHCnfgr makes **no network requests**.
- Optional DNS helper features (**"Per DNS prüfen"** in duplicate review, **"DNS (FQDN/IP)"** / **"DNS anreichern"** in the Qt6 GUI) run **only when explicitly triggered by the user**.
- When triggered, SSHCnfgr queries your operating system's configured DNS resolver (standard forward and reverse DNS via Python's `socket.getaddrinfo` / `socket.gethostbyaddr`) solely to expand short hostnames to FQDNs, enrich IP addresses, or detect duplicates between hostnames and IP addresses.
- DNS queries go only to the DNS resolver configured on your machine/network and are never sent to the developer.

## 4. Local Backups

Before overwriting `sshcnfgr.toml` or a generated OpenSSH config file, SSHCnfgr automatically creates a local timestamped backup (`*.bak.YYYYMMDD-HHMMSS`) in the same directory to prevent accidental data loss. These backups remain strictly local on your device.

## 5. Retention, Deletion & User Controls

- **Full local control:** All files remain under your direct control for as long as you keep them.
- **Explicit actions:** Importing `~/.ssh/config`, scanning `~/.ssh` for `.pub` keys, running optional DNS lookups, disabling/deleting hosts, and generating/exporting configs happen only upon explicit user action.
- **Deletion:** You can edit, disable, or delete individual entries inside the GUI/TUI at any time. To remove all data persisted by SSHCnfgr, delete `~/.ssh/sshcnfgr.toml`, `~/.ssh/config.generated`, and any `*.bak.*` backup files in `~/.ssh` (or your custom export directory). Uninstalling SSHCnfgr does not transmit any data.

## 6. Security

- **File permissions:** On POSIX systems (Linux/macOS), SSHCnfgr writes `sshcnfgr.toml`, `config.generated`, and backup files with `0600` permissions (owner read/write only) and creates `~/.ssh` with `0700` permissions if absent. On Windows, files inherit the standard per-user NTFS permissions of `%USERPROFILE%\.ssh`.
- **Atomic writes:** Configuration files are written to temporary `.tmp` files first and atomically replaced to avoid corrupted files.
- **No secret storage:** Private key files and passphrases are never read or stored.
- For vulnerability reporting, see [SECURITY.md](SECURITY.md).

## 7. Contact

- **Maintainer:** Thomas Baer (`thomas.baer@tbaer.de`)
- **Project & Issues:** https://github.com/thomsbe/SSHCnfgr
