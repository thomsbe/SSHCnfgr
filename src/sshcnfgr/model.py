from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from uuid import uuid4

from .i18n import tr


def get_option_ci(options: dict[str, str], key: str) -> str | None:
    """Liest eine OpenSSH-Direktive case-insensitive aus einem Options-Dict."""
    if key in options:
        return options[key]
    key_lower = key.lower()
    for existing_key, value in options.items():
        if existing_key.lower() == key_lower:
            return value
    return None


@dataclass(slots=True)
class HostGroup:
    name: str
    description: str = ""
    identity: str | None = None
    user: str | None = None
    port: int | None = None
    extra_options: dict[str, str] = field(default_factory=dict)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.name:
            errors.append(tr("val.group.name_empty"))
        if any(ch.isspace() for ch in self.name):
            errors.append(tr("val.group.name_spaces"))
        if self.identity is not None and any(ch.isspace() for ch in self.identity):
            errors.append(tr("val.group.identity_spaces"))
        if self.port is not None and not (1 <= self.port <= 65535):
            errors.append(tr("val.group.port_range"))
        for key, value in self.extra_options.items():
            if not key or any(ch.isspace() for ch in key):
                errors.append(tr("val.group.extra_key_invalid", key=key))
            if not value:
                errors.append(tr("val.group.extra_val_empty", key=key))
        return errors

    def has_ssh_defaults(self, db: HostDatabase) -> bool:
        """Prueft, ob diese Gruppe wirksame SSH-Defaults fuer einen Match-Block hat."""
        if self.user or self.port is not None or self.extra_options:
            return True
        if self.identity:
            identity = db.get_identity_by_name(self.identity)
            if identity and identity.enabled:
                return True
        return False


@dataclass(slots=True)
class IdentityProfile:
    name: str
    identity_file: str
    source: str = "manual"
    public_key_file: str | None = None
    public_key_preview: str | None = None
    enabled: bool = True

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.name:
            errors.append(tr("val.identity.name_empty"))
        if " " in self.name:
            errors.append(tr("val.identity.name_spaces"))
        if not self.identity_file:
            errors.append(tr("val.identity.file_empty"))
        return errors


@dataclass(slots=True)
class HostEntry:
    id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    enabled: bool = True
    host_name: str = ""
    ip: str | None = None
    user: str | None = None
    port: int | None = None
    identity: str | None = None
    identity_file: str | None = None
    groups: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    extra_options: dict[str, str] = field(default_factory=dict)

    def validate(self) -> list[str]:
        errors: list[str] = []

        if not self.name:
            errors.append(tr("val.host.name_empty"))
        if any(ch.isspace() for ch in self.name):
            errors.append(tr("val.host.name_spaces"))
        if not self.host_name:
            errors.append(tr("val.host.hostname_empty"))
        if self.ip is not None:
            try:
                ipaddress.ip_address(self.ip)
            except ValueError:
                errors.append(tr("val.host.ip_invalid", ip=self.ip))
        if self.port is not None and not (1 <= self.port <= 65535):
            errors.append(tr("val.host.port_range"))
        if self.identity is not None and any(ch.isspace() for ch in self.identity):
            errors.append(tr("val.host.identity_spaces"))
        if self.identity_file is not None and not isinstance(self.identity_file, str):
            errors.append(tr("val.host.identity_file_type"))
        if any((not group) or any(ch.isspace() for ch in group) for group in self.groups):
            errors.append(tr("val.host.groups_invalid"))

        return errors


@dataclass(slots=True)
class HostDatabase:
    groups: list[HostGroup] = field(default_factory=list)
    identities: list[IdentityProfile] = field(default_factory=list)
    global_options: dict[str, str] = field(default_factory=dict)
    hosts: list[HostEntry] = field(default_factory=list)
    ui: dict[str, str | bool] = field(default_factory=dict)

    def validate(self) -> list[str]:
        errors: list[str] = []
        seen_names: set[str] = set()
        seen_groups: set[str] = set()
        seen_identities: set[str] = set()

        empty_tag = tr("common.empty_tag")
        for identity in self.identities:
            identity_errors = identity.validate()
            for err in identity_errors:
                errors.append(f"identity {identity.name or empty_tag}: {err}")
            if identity.name in seen_identities:
                errors.append(tr("val.db.identity_duplicate", name=identity.name))
            seen_identities.add(identity.name)

        for group in self.groups:
            group_errors = group.validate()
            for err in group_errors:
                errors.append(f"group {group.name or empty_tag}: {err}")
            if group.name in seen_groups:
                errors.append(tr("val.db.group_duplicate", name=group.name))
            seen_groups.add(group.name)
            if group.identity and group.identity not in seen_identities:
                errors.append(
                    tr("val.db.group_unknown_identity", group=group.name, identity=group.identity)
                )

        for host in self.hosts:
            host_errors = host.validate()
            for err in host_errors:
                errors.append(f"{host.name or empty_tag}: {err}")

            if host.name in seen_names:
                errors.append(tr("val.db.host_duplicate", name=host.name))
            seen_names.add(host.name)

            if host.identity and host.identity not in seen_identities:
                errors.append(
                    tr(
                        "val.db.host_unknown_identity",
                        host=host.name or empty_tag,
                        identity=host.identity,
                    )
                )

            for group_name in host.groups:
                if group_name not in seen_groups:
                    errors.append(
                        tr(
                            "val.db.host_unknown_group",
                            host=host.name or empty_tag,
                            group=group_name,
                        )
                    )

        return errors

    def get_by_id(self, host_id: str) -> HostEntry | None:
        for host in self.hosts:
            if host.id == host_id:
                return host
        return None

    def sorted_hosts(self) -> list[HostEntry]:
        return sorted(self.hosts, key=lambda h: h.name.lower())

    def sorted_groups(self) -> list[HostGroup]:
        return sorted(self.groups, key=lambda g: g.name.lower())

    def ordered_groups(self) -> list[HostGroup]:
        """Liefert die Gruppen in der vom Nutzer festgelegten Reihenfolge."""
        return list(self.groups)

    def move_group(self, from_index: int, to_index: int) -> bool:
        """Verschiebt eine Gruppe innerhalb von self.groups (z. B. per Drag & Drop)."""
        count = len(self.groups)
        if not (0 <= from_index < count) or not (0 <= to_index < count):
            return False
        if from_index == to_index:
            return False
        group = self.groups.pop(from_index)
        self.groups.insert(to_index, group)
        return True

    def grouped_hosts(
        self, *, enabled_only: bool = False
    ) -> list[tuple[HostGroup | None, list[HostEntry]]]:
        """Gruppiert Hosts nach ihrer ersten Gruppe in der konfigurierten Gruppen-Reihenfolge.

        Innerhalb jeder Gruppe wird alphabetisch nach Alias sortiert; Hosts ohne Gruppe
        (oder mit unbekannter erster Gruppe) erscheinen am Ende.
        """
        candidates = [h for h in self.hosts if (not enabled_only or h.enabled)]
        by_group: dict[str, list[HostEntry]] = {group.name: [] for group in self.groups}
        ungrouped: list[HostEntry] = []

        for host in candidates:
            primary_group = host.groups[0] if host.groups else None
            if primary_group and primary_group in by_group:
                by_group[primary_group].append(host)
            else:
                ungrouped.append(host)

        sections: list[tuple[HostGroup | None, list[HostEntry]]] = []
        for group in self.groups:
            members = sorted(by_group[group.name], key=lambda h: h.name.lower())
            if members:
                sections.append((group, members))

        if ungrouped:
            sections.append((None, sorted(ungrouped, key=lambda h: h.name.lower())))

        return sections

    def ordered_hosts_by_group(self, *, enabled_only: bool = False) -> list[HostEntry]:
        """Flache Hostliste in Gruppen-Reihenfolge (nach erster Gruppe, dann Alias)."""
        result: list[HostEntry] = []
        for _, members in self.grouped_hosts(enabled_only=enabled_only):
            result.extend(members)
        return result

    def sorted_identities(self) -> list[IdentityProfile]:
        return sorted(self.identities, key=lambda i: i.name.lower())

    def get_group_by_name(self, group_name: str) -> HostGroup | None:
        for group in self.groups:
            if group.name == group_name:
                return group
        return None

    def get_identity_by_name(self, identity_name: str) -> IdentityProfile | None:
        for identity in self.identities:
            if identity.name == identity_name:
                return identity
        return None

    def resolve_identity_file(self, host: HostEntry) -> str | None:
        # Prioritaet: expliziter Host-Pfad > Host-Identity-Profil > Gruppen-Identity.
        if host.identity_file:
            return host.identity_file

        if host.identity:
            identity = self.get_identity_by_name(host.identity)
            if identity and identity.enabled:
                return identity.identity_file

        for group_name in host.groups:
            group = self.get_group_by_name(group_name)
            if not group or not group.identity:
                continue
            identity = self.get_identity_by_name(group.identity)
            if identity and identity.enabled:
                return identity.identity_file

        global_identity_file = get_option_ci(self.global_options, "IdentityFile")
        if global_identity_file:
            return global_identity_file

        return None

    def resolve_identity_agent(self, host: HostEntry) -> str | None:
        host_agent = get_option_ci(host.extra_options, "IdentityAgent")
        if host_agent is not None:
            return host_agent
        for group_name in host.groups:
            group = self.get_group_by_name(group_name)
            if group:
                group_agent = get_option_ci(group.extra_options, "IdentityAgent")
                if group_agent is not None:
                    return group_agent
        return get_option_ci(self.global_options, "IdentityAgent")

    def resolve_user(self, host: HostEntry) -> str | None:
        if host.user:
            return host.user
        for group_name in host.groups:
            group = self.get_group_by_name(group_name)
            if group and group.user:
                return group.user
        global_user = get_option_ci(self.global_options, "User")
        if global_user:
            return global_user
        return None

    def resolve_port(self, host: HostEntry) -> int:
        if host.port is not None:
            return host.port
        for group_name in host.groups:
            group = self.get_group_by_name(group_name)
            if group and group.port is not None:
                return group.port
        global_port = get_option_ci(self.global_options, "Port")
        if global_port:
            try:
                return int(global_port)
            except ValueError:
                pass
        return 22

    def ensure_groups(self, group_names: list[str]) -> None:
        existing = {group.name for group in self.groups}
        for group_name in group_names:
            if group_name and group_name not in existing:
                self.groups.append(HostGroup(name=group_name))
                existing.add(group_name)

    def ensure_identity(self, profile: IdentityProfile) -> None:
        if self.get_identity_by_name(profile.name) is None:
            self.identities.append(profile)

    def bulk_set_enabled(self, host_ids: set[str], enabled: bool) -> int:
        """Aktiviert oder deaktiviert mehrere Hosts anhand ihrer IDs."""
        changed = 0
        for host in self.hosts:
            if host.id in host_ids and host.enabled != enabled:
                host.enabled = enabled
                changed += 1
        return changed

    def bulk_add_group(
        self, host_ids: set[str], group_name: str, *, as_primary: bool = False
    ) -> int:
        """Weist mehreren Hosts eine Gruppe zu (optional als erste/primaere Gruppe)."""
        cleaned = group_name.strip()
        if not cleaned:
            return 0
        self.ensure_groups([cleaned])
        changed = 0
        for host in self.hosts:
            if host.id not in host_ids:
                continue
            if as_primary:
                if host.groups and host.groups[0] == cleaned:
                    continue
                host.groups = [cleaned, *(g for g in host.groups if g != cleaned)]
                changed += 1
            elif cleaned not in host.groups:
                host.groups.append(cleaned)
                changed += 1
        return changed

    def bulk_remove_group(self, host_ids: set[str], group_name: str) -> int:
        """Entfernt eine Gruppe von mehreren Hosts."""
        cleaned = group_name.strip()
        if not cleaned:
            return 0
        changed = 0
        for host in self.hosts:
            if host.id in host_ids and cleaned in host.groups:
                host.groups = [g for g in host.groups if g != cleaned]
                changed += 1
        return changed

    def bulk_set_identity(self, host_ids: set[str], identity_name: str | None) -> int:
        """Weist mehreren Hosts ein Identity-Profil zu (oder leert es bei None)."""
        changed = 0
        for host in self.hosts:
            if host.id in host_ids and host.identity != identity_name:
                host.identity = identity_name
                changed += 1
        return changed

    def bulk_delete_hosts(self, host_ids: set[str]) -> int:
        """Loescht mehrere Hosts anhand ihrer IDs."""
        before = len(self.hosts)
        self.hosts = [h for h in self.hosts if h.id not in host_ids]
        return before - len(self.hosts)
