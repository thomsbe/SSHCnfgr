"""Gebundelte DE/EN-Sprachtabellen fuer SSHCnfgr."""

from __future__ import annotations

from . import core, gui_de, gui_en, tui

TRANSLATIONS: dict[str, dict[str, str]] = {
    "de": {**core.DE, **tui.DE, **gui_de.DE},
    "en": {**core.EN, **tui.EN, **gui_en.EN},
}
