from __future__ import annotations

import sys
from pathlib import Path

import click
from loguru import logger

from . import __version__
from .generator import write_generated_config
from .i18n import init_language, tr
from .identities import discover_ssh_identities, merge_discovered_identities
from .importer import import_ssh_config
from .logging_conf import configure_logging
from .paths import DB_PATH, GENERATED_CONFIG_PATH
from .store import load_database, save_database


def _detect_cli_lang_override(argv: list[str]) -> str | None:
    """Liest ein fruehes --lang Argument aus argv, damit auch --help lokalisiert ist."""
    for idx, token in enumerate(argv):
        if token == "--lang" and idx + 1 < len(argv):
            return argv[idx + 1]
        if token.startswith("--lang="):
            return token.split("=", 1)[1]
    return None


init_language(_detect_cli_lang_override(sys.argv[1:]))


@click.group(
    invoke_without_command=True,
    help=tr("cli.help_root"),
)
@click.version_option(__version__, prog_name="sshcnfgr")
@click.option("--verbose", is_flag=True, help=tr("cli.opt_verbose"))
@click.option(
    "--log-file",
    type=click.Path(path_type=Path, dir_okay=False, file_okay=True),
    default=None,
    help=tr("cli.opt_log_file"),
)
@click.option(
    "--lang",
    type=click.Choice(["auto", "de", "en"], case_sensitive=False),
    default=None,
    help=tr("cli.opt_lang"),
)
@click.pass_context
def cli(ctx: click.Context, verbose: bool, log_file: Path | None, lang: str | None) -> None:
    init_language(lang)
    launching_tui = ctx.invoked_subcommand in (None, "tui")
    # Im TUI-Modus kein stderr-Logging aktivieren, damit das Terminal-Layout sauber bleibt.
    configure_logging(verbose=verbose, console=not launching_tui, log_file=log_file)
    if ctx.invoked_subcommand is None:
        from .tui import run_tui

        logger.info("TUI wird direkt gestartet")
        run_tui()


@cli.command("tui", help=tr("cli.cmd_tui"))
def tui_command() -> None:
    # Lazy import, damit reine CLI-Kommandos nicht die Textual-Importzeit zahlen.
    from .tui import run_tui

    logger.info("TUI wird gestartet")
    run_tui()


@cli.command("gui", help=tr("cli.cmd_gui"))
def gui_command() -> None:
    # Lazy import, damit PySide6 nur bei installiertem [qt]-Extra geladen wird.
    try:
        import PySide6  # noqa: F401

        from .gui import run_gui
    except ImportError as exc:
        raise click.ClickException(tr("cli.err_no_pyside")) from exc

    logger.info("Qt6-GUI wird gestartet")
    run_gui()


@cli.command("import", help=tr("cli.cmd_import"))
@click.option(
    "--source",
    type=click.Path(path_type=Path, exists=True, dir_okay=False, file_okay=True),
    default=Path.home() / ".ssh" / "config",
    show_default=True,
)
def import_command(source: Path) -> None:
    db, report = import_ssh_config(source)
    errors = db.validate()
    if errors:
        for err in errors:
            logger.error(err)
        raise click.ClickException(tr("cli.err_import_invalid"))

    save_database(db, DB_PATH)

    logger.info("Import abgeschlossen: {}", report.summary())
    for warning in report.warnings:
        logger.warning(warning)

    click.echo(tr("cli.import_ok", summary=report.summary()))


@cli.command("generate", help=tr("cli.cmd_generate"))
@click.option(
    "--output",
    type=click.Path(path_type=Path, dir_okay=False, file_okay=True),
    default=GENERATED_CONFIG_PATH,
    show_default=True,
)
def generate_command(output: Path) -> None:
    db = load_database()
    errors = db.validate()
    if errors:
        for err in errors:
            logger.error(err)
        raise click.ClickException(tr("cli.err_db_invalid"))

    target = write_generated_config(db, output=output)
    logger.info("Config generiert: {}", target)
    click.echo(tr("cli.generate_ok", target=target))


@cli.group("identities", help=tr("cli.cmd_identities"))
def identities_group() -> None:
    pass


@identities_group.command("scan", help=tr("cli.cmd_identities_scan"))
@click.option(
    "--ssh-dir",
    type=click.Path(path_type=Path, exists=True, file_okay=False, dir_okay=True),
    default=Path.home() / ".ssh",
    show_default=True,
)
def identities_scan_command(ssh_dir: Path) -> None:
    db = load_database()
    discovered = discover_ssh_identities(ssh_dir)
    created, updated = merge_discovered_identities(db, discovered)
    save_database(db, DB_PATH)
    logger.info(
        "Identities gescannt: discovered={}, created={}, updated={}",
        len(discovered),
        created,
        updated,
    )
    click.echo(
        tr("cli.scan_ok", discovered=len(discovered), created=created, updated=updated)
    )


@identities_group.command("list", help=tr("cli.cmd_identities_list"))
def identities_list_command() -> None:
    db = load_database()
    if not db.identities:
        click.echo(tr("cli.no_identities"))
        return

    for identity in db.sorted_identities():
        click.echo(
            f"{identity.name:20} {identity.identity_file} "
            f"source={identity.source} enabled={identity.enabled}"
        )


@cli.group("groups", help=tr("cli.cmd_groups"))
def groups_group() -> None:
    pass


@groups_group.command("set-identity", help=tr("cli.cmd_groups_set_identity"))
@click.argument("group_name")
@click.argument("identity_name")
def groups_set_identity_command(group_name: str, identity_name: str) -> None:
    db = load_database()

    identity = db.get_identity_by_name(identity_name)
    if identity is None:
        raise click.ClickException(tr("cli.err_identity_not_found", name=identity_name))

    group = db.get_group_by_name(group_name)
    if group is None:
        db.ensure_groups([group_name])
        group = db.get_group_by_name(group_name)
        assert group is not None

    group.identity = identity.name

    errors = db.validate()
    if errors:
        raise click.ClickException("; ".join(errors))

    save_database(db, DB_PATH)
    click.echo(tr("cli.group_identity_set", group=group.name, identity=identity.name))


if __name__ == "__main__":
    cli()
