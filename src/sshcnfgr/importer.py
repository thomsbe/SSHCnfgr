from __future__ import annotations

import ipaddress
import re
from pathlib import Path

from loguru import logger

from .i18n import tr
from .model import HostDatabase, HostEntry

DIRECTIVE_SPLIT_RE = re.compile(r"(?:[ \t]*=[ \t]*|[ \t]+)")

KNOWN_DIRECTIVES = {
    "hostname": "host_name",
    "user": "user",
    "port": "port",
    "identityfile": "identity_file",
}


class ImportReport:
    def __init__(self) -> None:
        self.imported_hosts = 0
        self.renamed_hosts = 0
        self.warnings: list[str] = []

    def summary(self) -> str:
        return (
            f"imported={self.imported_hosts}, renamed={self.renamed_hosts}, "
            f"warnings={len(self.warnings)}"
        )


def _unique_name(candidate: str, seen: set[str]) -> tuple[str, bool]:
    if candidate not in seen:
        return candidate, False

    index = 1
    while f"{candidate}-{index}" in seen:
        index += 1
    return f"{candidate}-{index}", True


def _unquote_ssh_value(value: str) -> str:
    """Entfernt umschliessende doppelte Anfuehrungszeichen aus OpenSSH-Pfadwerten."""
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
        return cleaned[1:-1]
    return cleaned


def import_ssh_config(path: Path) -> tuple[HostDatabase, ImportReport]:
    report = ImportReport()
    if not path.exists():
        raise FileNotFoundError(tr("importer.not_found", path=path))

    hosts: list[HostEntry] = []
    global_options: dict[str, str] = {}
    seen_names: set[str] = set()
    current_hosts: list[HostEntry] = []
    in_host_wildcard = False
    in_skipped_host = False
    seen_host_block = False

    # utf-8-sig entfernt eine optionale UTF-8-BOM (haeufig nach Bearbeitung unter Windows).
    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8-sig").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            # Strukturierter IP-Kommentar aus sshcnfgr-generierten Configs verlustfrei einlesen.
            if current_hosts and line.lower().startswith("# ip:"):
                candidate_ip = line.split(":", 1)[1].strip()
                try:
                    normalized_ip = str(ipaddress.ip_address(candidate_ip))
                except ValueError:
                    normalized_ip = None
                if normalized_ip:
                    for host in current_hosts:
                        host.ip = normalized_ip
            continue

        parts = DIRECTIVE_SPLIT_RE.split(line, maxsplit=1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            report.warnings.append(tr("importer.warn_parse", line=line_number, raw=raw_line))
            continue

        key, value = parts[0], parts[1].strip()
        key_lower = key.lower()

        if key_lower == "match":
            # Match-Bloecke werden noch nicht modelliert; sie muessen aber den vorherigen
            # Host-Block beenden, damit ihre Direktiven nicht in andere Hosts leaken.
            current_hosts = []
            in_host_wildcard = False
            in_skipped_host = True
            seen_host_block = True
            report.warnings.append(
                tr("importer.warn_match_skipped", line=line_number, value=value)
            )
            continue

        if key_lower == "host":
            names = [token for token in value.split() if token]
            current_hosts = []
            in_host_wildcard = names == ["*"]
            in_skipped_host = False
            seen_host_block = True

            if in_host_wildcard:
                continue

            for name in names:
                if any(ch in name for ch in "*?!"):
                    report.warnings.append(
                        tr("importer.warn_wildcard_skipped", line=line_number, name=name)
                    )
                    continue

                unique_name, renamed = _unique_name(name, seen_names)
                seen_names.add(unique_name)

                host = HostEntry(name=unique_name, host_name=unique_name, enabled=True)
                current_hosts.append(host)
                hosts.append(host)
                report.imported_hosts += 1
                if renamed:
                    report.renamed_hosts += 1
                    report.warnings.append(
                        tr(
                            "importer.warn_renamed",
                            line=line_number,
                            name=name,
                            unique=unique_name,
                        )
                    )

            # Komplett uebersprungene Bloecke (z. B. nur Wildcards) duerfen ihre
            # Direktiven nicht an nachfolgende Hosts oder global_options verlieren.
            in_skipped_host = not current_hosts
            continue

        if in_host_wildcard:
            global_options[key] = (
                _unquote_ssh_value(value) if key_lower == "identityfile" else value
            )
            continue

        if in_skipped_host:
            report.warnings.append(
                tr("importer.warn_ignored_directive", line=line_number, key=key)
            )
            continue

        if not seen_host_block:
            # Direktiven vor dem ersten Host-Block (inkl. Include) gelten in
            # OpenSSH als globale Defaults und gehoeren nicht an einen Host.
            global_options[key] = (
                _unquote_ssh_value(value) if key_lower == "identityfile" else value
            )
            continue

        for host in current_hosts:
            field_name = KNOWN_DIRECTIVES.get(key_lower)
            if field_name == "host_name":
                host.host_name = value
            elif field_name == "user":
                host.user = value
            elif field_name == "port":
                try:
                    host.port = int(value)
                except ValueError:
                    report.warnings.append(
                        tr(
                            "importer.warn_invalid_port",
                            line=line_number,
                            value=value,
                            host=host.name,
                        )
                    )
            elif field_name == "identity_file":
                host.identity_file = _unquote_ssh_value(value)
            else:
                host.extra_options[key] = value

    logger.info("Import abgeschlossen: {}", report.summary())
    db = HostDatabase(hosts=hosts, global_options=global_options)
    return db, report
