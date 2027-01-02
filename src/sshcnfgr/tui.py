from __future__ import annotations

import copy

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Checkbox, DataTable, Footer, Header, Input, Label, Static

from .dedup_screen import DuplicateReviewScreen
from .generator import write_generated_config
from .i18n import get_language, set_language, tr
from .identities import discover_ssh_identities, merge_discovered_identities
from .model import HostDatabase, HostEntry
from .settings import (
    DEFAULT_DARK_THEME,
    DEFAULT_LIGHT_THEME,
    load_ui_theme_name,
    save_ui_language,
    save_ui_theme_name,
)
from .store import load_database, save_database


class SSHCnfgrApp(App[None]):
    """Textual-App zur Verwaltung von SSH-Hosts aus einer TOML-Datenbasis.

    Die App haelt einen In-Memory-Stand (self.db), zeigt diesen in der Tabelle an
    und synchronisiert ueber Buttons/Hotkeys in die Datei.
    """

    CSS_PATH = "tui.tcss"
    TITLE = "SSHCnfgr"

    BINDINGS = [
        ("ctrl+s", "save", "Save"),
        ("ctrl+g", "generate", "Generate"),
        ("ctrl+n", "new_host", "New"),
        ("ctrl+d", "delete_host", "Delete"),
        ("ctrl+u", "open_dedup", "Duplicates"),
        ("ctrl+t", "toggle_theme", "Theme"),
        ("ctrl+l", "toggle_language", "DE/EN"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.sub_title = tr("tui.subtitle")
        self.db = HostDatabase()
        self.selected_host_id: str | None = None
        self.selected_identity_name: str | None = None

    def compose(self) -> ComposeResult:
        """Deklariert das UI-Layout.

        Links: Host-Liste + Listenaktionen.
        Rechts: Detailformular + Aktionen fuer Speichern/Generieren.
        """
        yield Header(show_clock=True)
        with Horizontal(id="body"):
            with Vertical(id="left"):
                yield Label(tr("tui.lbl.hosts"))
                yield DataTable(id="hosts_table", cursor_type="row")
                with Horizontal(id="list_actions"):
                    yield Button(tr("tui.btn.new"), id="btn_new", variant="primary")
                    yield Button(tr("tui.btn.delete"), id="btn_delete", variant="error")
                    yield Button(tr("tui.btn.toggle"), id="btn_toggle")
                    yield Button(tr("tui.btn.dedup"), id="btn_dedup", variant="warning")
                yield Label(tr("tui.lbl.identities"))
                yield DataTable(id="identities_table", cursor_type="row")
                with Horizontal(id="identity_actions"):
                    yield Button(tr("tui.btn.scan"), id="btn_scan_identities")
                    yield Button(tr("tui.btn.use_identity"), id="btn_use_identity")
                    yield Button(tr("tui.btn.toggle_identity"), id="btn_toggle_identity")
            with VerticalScroll(id="right"):
                yield Label(tr("tui.lbl.host_details"))
                yield Input(placeholder=tr("tui.ph.alias"), id="name")
                yield Input(placeholder=tr("tui.ph.hostname"), id="host_name")
                yield Input(placeholder=tr("tui.ph.user"), id="user")
                yield Input(placeholder=tr("tui.ph.port"), id="port")
                yield Input(placeholder=tr("tui.ph.identity"), id="identity")
                yield Input(placeholder=tr("tui.ph.identity_file"), id="identity_file")
                yield Input(placeholder=tr("tui.ph.groups"), id="groups")
                yield Checkbox(tr("tui.cb.enabled"), id="enabled", value=True)
                with Horizontal(id="detail_actions"):
                    yield Button(tr("tui.btn.save"), id="btn_save", variant="success")
                    yield Button(tr("tui.btn.generate"), id="btn_generate", variant="warning")
                yield Label(tr("tui.lbl.group_identity"))
                yield Input(placeholder=tr("tui.ph.group_name"), id="group_identity_target")
                with Horizontal(id="group_identity_actions"):
                    yield Button(
                        tr("tui.btn.set_group_identity"),
                        id="btn_set_group_identity",
                    )
                yield Static("", id="status")
        yield Footer()

    def _apply_localized_bindings(self) -> None:
        self.bind("ctrl+s", "save", description=tr("tui.bind.save"))
        self.bind("ctrl+g", "generate", description=tr("tui.bind.generate"))
        self.bind("ctrl+n", "new_host", description=tr("tui.bind.new"))
        self.bind("ctrl+d", "delete_host", description=tr("tui.bind.delete"))
        self.bind("ctrl+u", "open_dedup", description=tr("tui.bind.dedup"))
        self.bind("ctrl+t", "toggle_theme", description=tr("tui.bind.theme"))
        self.bind("ctrl+l", "toggle_language", description=tr("tui.bind.lang"))
        self.bind("q", "quit", description=tr("tui.bind.quit"))

    def on_mount(self) -> None:
        """Lifecycle-Hook nach dem Aufbau des Widget-Baums."""
        self.theme = load_ui_theme_name()
        self.sub_title = tr("tui.subtitle")
        self._apply_localized_bindings()

        self.db = load_database()
        hosts_table = self.query_one("#hosts_table", DataTable)
        hosts_table.add_columns(
            tr("tui.col.host"),
            tr("tui.col.hostname"),
            tr("tui.col.user"),
            tr("tui.col.port"),
            tr("tui.col.identity"),
            tr("tui.col.active"),
        )
        identities_table = self.query_one("#identities_table", DataTable)
        identities_table.add_columns(
            tr("tui.col.name"),
            tr("tui.col.identity_file"),
            tr("tui.col.public"),
            tr("tui.col.source"),
            tr("tui.col.active"),
        )
        self._refresh_table()
        self._refresh_identities_table()
        self._set_status(
            tr("tui.status.ready", theme=self.theme, lang=get_language().upper())
        )

    def _set_status(self, message: str) -> None:
        """Schreibt eine kurze Rueckmeldung in die Statuszeile."""
        self.query_one("#status", Static).update(message)

    def _refresh_table(self) -> None:
        """Rendert die aktuelle In-Memory-DB in die DataTable."""
        table = self.query_one("#hosts_table", DataTable)
        table.clear(columns=False)

        for host in self.db.sorted_hosts():
            identity_cell = self._identity_table_cell(host)
            port_cell = self._port_table_cell(host)
            table.add_row(
                host.name,
                host.host_name,
                host.user or "",
                port_cell,
                identity_cell,
                tr("common.yes") if host.enabled else tr("common.no"),
                key=host.id,
            )

    def _identity_table_cell(self, host: HostEntry) -> Text:
        if host.identity_file:
            return Text(host.identity_file)
        if host.identity:
            return Text(host.identity)

        resolved = self.db.resolve_identity_file(host)
        if resolved:
            return Text(resolved, style="dim")

        identity_agent = self.db.resolve_identity_agent(host)
        if identity_agent:
            return Text(f"agent:{identity_agent}", style="dim")
        return Text("")

    def _port_table_cell(self, host: HostEntry) -> Text:
        if host.port is not None:
            return Text(str(host.port))
        return Text(str(self.db.resolve_port(host)), style="dim")

    def _refresh_identities_table(self) -> None:
        table = self.query_one("#identities_table", DataTable)
        table.clear(columns=False)

        for identity in self.db.sorted_identities():
            table.add_row(
                identity.name,
                identity.identity_file,
                identity.public_key_preview or "",
                identity.source,
                tr("common.yes") if identity.enabled else tr("common.no"),
                key=identity.name,
            )

    def _get_selected_host(self) -> HostEntry | None:
        if not self.selected_host_id:
            return None
        return self.db.get_by_id(self.selected_host_id)

    def _load_selected_into_form(self, host: HostEntry) -> None:
        self.query_one("#name", Input).value = host.name
        self.query_one("#host_name", Input).value = host.host_name
        self.query_one("#user", Input).value = host.user or ""
        self.query_one("#port", Input).value = str(host.port or "")
        self.query_one("#identity", Input).value = host.identity or ""
        self.query_one("#identity_file", Input).value = host.identity_file or ""
        self.query_one("#groups", Input).value = ",".join(host.groups)
        self.query_one("#enabled", Checkbox).value = host.enabled

    def _read_form(self) -> tuple[HostEntry, list[str]]:
        selected = self._get_selected_host()
        host = copy.deepcopy(selected) if selected is not None else HostEntry()

        host.name = self.query_one("#name", Input).value.strip()
        host.host_name = self.query_one("#host_name", Input).value.strip()
        host.user = self.query_one("#user", Input).value.strip() or None

        errors: list[str] = []
        port_raw = self.query_one("#port", Input).value.strip()
        if port_raw:
            try:
                host.port = int(port_raw)
            except ValueError:
                errors.append(tr("val.port_not_int", value=port_raw))
        else:
            host.port = None

        host.identity = self.query_one("#identity", Input).value.strip() or None
        host.identity_file = self.query_one("#identity_file", Input).value.strip() or None
        groups_raw = self.query_one("#groups", Input).value.strip()
        host.groups = [item.strip() for item in groups_raw.split(",") if item.strip()]
        host.enabled = self.query_one("#enabled", Checkbox).value

        errors.extend(host.validate())
        return host, errors

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        table_id = event.data_table.id
        row_key = event.row_key

        if table_id == "hosts_table":
            host_id = str(getattr(row_key, "value", row_key))
            host = self.db.get_by_id(host_id)
            if host is None:
                return
            self.selected_host_id = host.id
            self._load_selected_into_form(host)
            self._set_status(tr("tui.status.selected_host", name=host.name))
            return

        if table_id == "identities_table":
            identity_name = str(getattr(row_key, "value", row_key))
            self.selected_identity_name = identity_name
            self._set_status(tr("tui.status.selected_identity", name=identity_name))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_new":
            self.action_new_host()
        elif event.button.id == "btn_delete":
            self.action_delete_host()
        elif event.button.id == "btn_toggle":
            host = self._get_selected_host()
            if host is None:
                self._set_status(tr("tui.status.no_host"))
                return
            host.enabled = not host.enabled
            self.query_one("#enabled", Checkbox).value = host.enabled
            save_database(self.db)
            self._refresh_table()
            self._set_status(
                tr("tui.status.host_toggled", name=host.name, enabled=host.enabled)
            )
        elif event.button.id == "btn_dedup":
            self.action_open_dedup()
        elif event.button.id == "btn_save":
            self.action_save()
        elif event.button.id == "btn_generate":
            self.action_generate()
        elif event.button.id == "btn_scan_identities":
            self.action_scan_identities()
        elif event.button.id == "btn_use_identity":
            self.action_use_selected_identity()
        elif event.button.id == "btn_toggle_identity":
            self.action_toggle_identity_enabled()
        elif event.button.id == "btn_set_group_identity":
            self.action_set_group_identity()

    def action_new_host(self) -> None:
        self.selected_host_id = None
        self.query_one("#name", Input).value = ""
        self.query_one("#host_name", Input).value = ""
        self.query_one("#user", Input).value = ""
        self.query_one("#port", Input).value = ""
        self.query_one("#identity", Input).value = ""
        self.query_one("#identity_file", Input).value = ""
        self.query_one("#groups", Input).value = ""
        self.query_one("#enabled", Checkbox).value = True
        self._set_status(tr("tui.status.new_host"))

    def action_delete_host(self) -> None:
        host = self._get_selected_host()
        if host is None:
            self._set_status(tr("tui.status.no_host"))
            return

        self.db.hosts = [h for h in self.db.hosts if h.id != host.id]
        self.action_new_host()
        self._refresh_table()
        save_database(self.db)
        self._set_status(tr("tui.status.host_deleted", name=host.name))

    def action_save(self) -> None:
        candidate, errors = self._read_form()
        if errors:
            self._set_status("; ".join(errors))
            return

        candidate_db = copy.deepcopy(self.db)
        existing = candidate_db.get_by_id(candidate.id)
        if existing is None:
            candidate_db.hosts.append(candidate)
        else:
            candidate_db.hosts[candidate_db.hosts.index(existing)] = candidate
        candidate_db.ensure_groups(candidate.groups)

        db_errors = candidate_db.validate()
        if db_errors:
            self._set_status("; ".join(db_errors))
            return

        self.db = candidate_db
        if self.selected_host_id is None:
            self.selected_host_id = candidate.id

        save_database(self.db)
        self._refresh_table()
        self._refresh_identities_table()
        self._set_status(tr("tui.status.saved", name=candidate.name))

    def action_open_dedup(self) -> None:
        self.push_screen(DuplicateReviewScreen(self.db), self._on_dedup_closed)

    def _on_dedup_closed(self, updated_db: HostDatabase | None) -> None:
        if updated_db is None:
            return

        self.db = updated_db
        selected = self._get_selected_host()
        if selected is None:
            self.action_new_host()
        else:
            self._load_selected_into_form(selected)

        self._refresh_table()
        self._refresh_identities_table()
        self._set_status(tr("tui.status.dedup_applied"))

    def action_generate(self) -> None:
        db_errors = self.db.validate()
        if db_errors:
            self._set_status("; ".join(db_errors))
            return

        try:
            target = write_generated_config(self.db)
        except OSError as exc:
            self._set_status(tr("tui.status.generate_err", err=exc))
            return
        self._set_status(tr("tui.status.generated", target=target))

    def action_toggle_theme(self) -> None:
        self.theme = (
            DEFAULT_LIGHT_THEME
            if self.theme != DEFAULT_LIGHT_THEME
            else DEFAULT_DARK_THEME
        )
        self.db.ui["theme"] = self.theme
        self.db.ui["dark"] = self.theme != DEFAULT_LIGHT_THEME
        save_ui_theme_name(self.theme)
        self._set_status(tr("tui.status.theme_saved", theme=self.theme))

    def action_toggle_language(self) -> None:
        """Schaltet zwischen Deutsch und Englisch um und speichert die Wahl in sshcnfgr.toml."""
        next_lang = "en" if get_language() == "de" else "de"
        set_language(next_lang)
        self.db.ui["language"] = next_lang
        save_ui_language(next_lang)
        self.sub_title = tr("tui.subtitle")
        self._apply_localized_bindings()
        self._refresh_table()
        self._refresh_identities_table()
        self._set_status(tr("tui.status.lang_saved", lang=next_lang.upper()))

    def action_scan_identities(self) -> None:
        discovered = discover_ssh_identities()
        candidate_db = copy.deepcopy(self.db)
        created, updated = merge_discovered_identities(candidate_db, discovered)

        db_errors = candidate_db.validate()
        if db_errors:
            self._set_status("; ".join(db_errors))
            return

        self.db = candidate_db
        save_database(self.db)
        self._refresh_table()
        self._refresh_identities_table()
        self._set_status(
            tr(
                "tui.status.scan_result",
                discovered=len(discovered),
                created=created,
                updated=updated,
            )
        )

    def action_use_selected_identity(self) -> None:
        if not self.selected_identity_name:
            self._set_status(tr("tui.status.no_identity"))
            return
        self.query_one("#identity", Input).value = self.selected_identity_name
        self._set_status(
            tr("tui.status.identity_set_form", name=self.selected_identity_name)
        )

    def action_toggle_identity_enabled(self) -> None:
        if not self.selected_identity_name:
            self._set_status(tr("tui.status.no_identity"))
            return

        identity = self.db.get_identity_by_name(self.selected_identity_name)
        if identity is None:
            self._set_status(tr("tui.status.identity_not_found"))
            return

        identity.enabled = not identity.enabled
        save_database(self.db)
        self._refresh_table()
        self._refresh_identities_table()
        self._set_status(
            tr("tui.status.identity_toggled", name=identity.name, enabled=identity.enabled)
        )

    def action_set_group_identity(self) -> None:
        if not self.selected_identity_name:
            self._set_status(tr("tui.status.no_identity"))
            return

        group_name = self.query_one("#group_identity_target", Input).value.strip()
        if not group_name:
            self._set_status(tr("tui.status.enter_group_name"))
            return

        candidate_db = copy.deepcopy(self.db)
        candidate_db.ensure_groups([group_name])
        group = candidate_db.get_group_by_name(group_name)
        if group is None:
            self._set_status(tr("tui.status.group_create_failed"))
            return

        group.identity = self.selected_identity_name

        db_errors = candidate_db.validate()
        if db_errors:
            self._set_status("; ".join(db_errors))
            return

        self.db = candidate_db
        save_database(self.db)
        self._refresh_table()
        self._set_status(
            tr(
                "tui.status.group_identity_set",
                group=group.name,
                identity=self.selected_identity_name,
            )
        )


def run_tui() -> None:
    """Startpunkt fuer CLI-Command 'sshcnfgr tui'."""
    SSHCnfgrApp().run()
