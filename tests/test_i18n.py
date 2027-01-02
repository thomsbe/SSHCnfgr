from __future__ import annotations

import importlib.util
import os
import string
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sshcnfgr import i18n
from sshcnfgr.generator import generate_config
from sshcnfgr.locales import TRANSLATIONS
from sshcnfgr.model import HostDatabase, HostEntry, HostGroup
from sshcnfgr.settings import (
    load_ui_language,
    load_ui_theme_name,
    save_ui_language,
    save_ui_theme_name,
)
from sshcnfgr.store import save_database

HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


def _placeholders(template: str) -> set[str]:
    return {
        field_name
        for _, field_name, _, _ in string.Formatter().parse(template)
        if field_name is not None
    }


class I18nCatalogTests(unittest.TestCase):
    def test_de_and_en_have_identical_keys_and_placeholders(self) -> None:
        de_keys = set(TRANSLATIONS["de"].keys())
        en_keys = set(TRANSLATIONS["en"].keys())
        self.assertEqual(de_keys, en_keys)

        for key in sorted(de_keys):
            de_val = TRANSLATIONS["de"][key]
            en_val = TRANSLATIONS["en"][key]
            self.assertTrue(de_val.strip(), f"Empty DE value for {key}")
            self.assertTrue(en_val.strip(), f"Empty EN value for {key}")
            self.assertEqual(
                _placeholders(de_val),
                _placeholders(en_val),
                f"Placeholder mismatch for key '{key}'",
            )


class I18nDetectionAndSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._prev_pref = i18n.get_language_preference()

    def tearDown(self) -> None:
        i18n.set_language(self._prev_pref)

    def test_normalize_language_variants(self) -> None:
        self.assertEqual(i18n.normalize_language("de_DE.UTF-8"), "de")
        self.assertEqual(i18n.normalize_language("de-AT"), "de")
        self.assertEqual(i18n.normalize_language("German_Germany.1252"), "de")
        self.assertEqual(i18n.normalize_language("de_CH:en_US"), "de")
        self.assertEqual(i18n.normalize_language("en_US.UTF-8"), "en")
        self.assertEqual(i18n.normalize_language("fr_FR.UTF-8"), "en")
        self.assertIsNone(i18n.normalize_language("C"))
        self.assertIsNone(i18n.normalize_language("POSIX"))

    def test_detect_system_language_linux_windows_macos(self) -> None:
        with (
            patch.object(i18n.sys, "platform", "linux"),
            patch.dict(os.environ, {"LANG": "de_DE.UTF-8"}, clear=True),
        ):
            self.assertEqual(i18n.detect_system_language(), "de")

        with (
            patch.object(i18n.sys, "platform", "linux"),
            patch.dict(os.environ, {"LC_ALL": "en_GB.UTF-8", "LANG": "de_DE.UTF-8"}, clear=True),
        ):
            self.assertEqual(i18n.detect_system_language(), "en")

        with (
            patch.object(i18n.sys, "platform", "win32"),
            patch.object(i18n, "_detect_windows_language", return_value="de"),
            patch.dict(os.environ, {}, clear=True),
        ):
            self.assertEqual(i18n.detect_system_language(), "de")

        with (
            patch.object(i18n.sys, "platform", "darwin"),
            patch.object(i18n, "_detect_macos_language", return_value="de"),
            patch.dict(os.environ, {}, clear=True),
        ):
            self.assertEqual(i18n.detect_system_language(), "de")

        with (
            patch.object(i18n.sys, "platform", "darwin"),
            patch.object(i18n, "_detect_macos_language", return_value="en"),
            patch.dict(os.environ, {}, clear=True),
        ):
            self.assertEqual(i18n.detect_system_language(), "en")

    def test_env_override_and_toml_persistence_preserve_theme(self) -> None:
        with patch.dict(os.environ, {"SSHCNFGR_LANG": "en"}, clear=False):
            self.assertEqual(i18n.resolve_language("de"), "en")

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "sshcnfgr.toml"
            db = HostDatabase(hosts=[HostEntry(id="h1", name="srv", host_name="10.0.0.1")])
            save_database(db, db_path, backup=False)
            save_ui_theme_name("textual-light", db_path)
            save_ui_language("en", db_path)
            save_ui_theme_name("textual-dark", db_path)

            self.assertEqual(load_ui_language(db_path), "en")
            self.assertEqual(load_ui_theme_name(db_path), "textual-dark")

            save_database(db, db_path, backup=False)
            self.assertEqual(load_ui_language(db_path), "en")

    def test_generated_config_comments_are_always_neutral_english(self) -> None:
        db = HostDatabase(
            groups=[HostGroup(name="prod", description="Production", user="ops")],
            hosts=[
                HostEntry(id="h1", name="ops.web", host_name="10.0.0.1", groups=["prod"]),
                HostEntry(id="h2", name="solo", host_name="10.0.0.2"),
            ],
        )
        for lang in ("de", "en"):
            i18n.set_language(lang)
            rendered = generate_config(db, include_timestamp=False)
            self.assertIn("# === Group: prod (Production) ===", rendered)
            self.assertIn("# === Ungrouped ===", rendered)
            self.assertIn("# === Group Defaults (Match) ===", rendered)
            self.assertIn("# Group: prod (Production)", rendered)


@unittest.skipUnless(HAS_PYSIDE6, "PySide6-Essentials nicht installiert")
class QtGuiLiveLanguageSwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls._app = QApplication.instance() or QApplication([])

    def tearDown(self) -> None:
        i18n.set_language("auto")

    def test_qt_main_window_switches_language_live(self) -> None:
        from sshcnfgr.gui.main_window import SSHCnfgrWindow

        db = HostDatabase(
            hosts=[
                HostEntry(id="h1", name="a", host_name="10.0.0.1", user="u"),
                HostEntry(id="h2", name="b", host_name="10.0.0.1", user="u"),
            ]
        )
        i18n.set_language("de")
        window = SSHCnfgrWindow(db=db)
        try:
            self.assertEqual(window.tabs.tabText(1), "Gruppen")
            self.assertEqual(window.tabs.tabText(3), "Config-Vorschau")
            self.assertIn("Dubletten (1)", window.btn_host_dedup.text())

            window.action_set_language("en", persist=False)
            self.assertEqual(window.tabs.tabText(1), "Groups")
            self.assertEqual(window.tabs.tabText(3), "Config Preview")
            self.assertEqual(window.file_menu.title(), "&File")
            self.assertEqual(window.lang_menu.title(), "&Language")
            self.assertEqual(window.btn_host_save.text(), "Save")
            self.assertIn("Duplicates (1)", window.btn_host_dedup.text())

            window.action_set_language("de", persist=False)
            self.assertEqual(window.tabs.tabText(1), "Gruppen")
            self.assertEqual(window.file_menu.title(), "&Datei")
            self.assertEqual(window.lang_menu.title(), "&Sprache")
        finally:
            window.close()


if __name__ == "__main__":
    unittest.main()
