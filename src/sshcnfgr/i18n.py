"""Zentrales Dual-Language-i18n-Modul (DE/EN) mit OS-Spracherkennung.

Erkennt die Systemsprache plattformuebergreifend auf Linux (LC_ALL/LC_MESSAGES/LANG/LANGUAGE),
Windows (Win32 GetUserDefaultUILanguage / GetUserDefaultLocaleName) und macOS
(CoreFoundation CFLocaleCopyPreferredLanguages + Env-Vars) ohne externe Abhaengigkeiten.
"""

from __future__ import annotations

import ctypes
import locale
import os
import sys
from typing import Literal

from .locales import TRANSLATIONS

LanguageCode = Literal["de", "en"]
LanguagePreference = Literal["auto", "de", "en"]

SUPPORTED_LANGUAGES: tuple[LanguageCode, ...] = ("de", "en")
LANGUAGE_PREFERENCES: tuple[LanguagePreference, ...] = ("auto", "de", "en")
ENV_LANGUAGE_VAR = "SSHCNFGR_LANG"

_current_preference: LanguagePreference = "auto"
_current_language: LanguageCode = "en"
_initialized = False


def normalize_language(raw: str | None) -> LanguageCode | None:
    """Normalisiert ein Locale-Tag (z. B. 'de_DE.UTF-8', 'de-AT') auf 'de' oder 'en'."""
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    # LANGUAGE kann Doppelpunkt-getrennte Fallbacks enthalten (z. B. "de_DE:en_US").
    first = cleaned.split(":", 1)[0].strip()
    token = first.split(".", 1)[0].replace("-", "_").lower()
    if not token or token in ("c", "posix"):
        return None
    if token == "de" or token.startswith("de_") or token.startswith("german"):
        return "de"
    if token == "en" or token.startswith("en_") or token.startswith("english"):
        return "en"
    # Andere unterstuetzte Systeme fallen sauber auf Englisch zurueck.
    return "en"


def normalize_language_preference(raw: str | None) -> LanguagePreference:
    """Normalisiert eine gespeicherte Praeferenz auf 'auto', 'de' oder 'en'."""
    if not raw:
        return "auto"
    cleaned = raw.strip().lower()
    if cleaned == "auto":
        return "auto"
    if cleaned == "de" or cleaned.startswith(("de_", "de-", "german")):
        return "de"
    if cleaned == "en" or cleaned.startswith(("en_", "en-", "english")):
        return "en"
    return "auto"


def _detect_env_language() -> LanguageCode | None:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        detected = normalize_language(os.environ.get(var))
        if detected is not None:
            return detected
    return None


def _detect_windows_language() -> LanguageCode | None:
    """Ermittelt die Windows-Anzeigesprache via Win32-API (unabhaengig von POSIX-Env-Vars)."""
    if sys.platform != "win32":
        return None
    try:
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        # Primaere Windows-UI-Sprache (Anzeigesprache des Benutzers).
        lang_id = int(kernel32.GetUserDefaultUILanguage())
        primary_lang = lang_id & 0x3FF
        if primary_lang == 0x07:  # LANG_GERMAN
            return "de"
        if primary_lang == 0x09:  # LANG_ENGLISH
            return "en"

        buf = ctypes.create_unicode_buffer(85)
        if kernel32.GetUserDefaultLocaleName(buf, len(buf)):
            return normalize_language(buf.value)
    except (AttributeError, OSError, ValueError):
        return None
    return "en"


def _detect_macos_language() -> LanguageCode | None:
    """Liest die bevorzugte macOS-Sprache ueber CoreFoundation (auch fuer Finder-.app ohne LANG)."""
    if sys.platform != "darwin":
        return None
    try:
        cf = ctypes.cdll.LoadLibrary(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
        cf.CFLocaleCopyPreferredLanguages.restype = ctypes.c_void_p
        cf.CFArrayGetCount.argtypes = [ctypes.c_void_p]
        cf.CFArrayGetCount.restype = ctypes.c_long
        cf.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, ctypes.c_long]
        cf.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
        cf.CFStringGetCString.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_long,
            ctypes.c_uint32,
        ]
        cf.CFStringGetCString.restype = ctypes.c_bool
        cf.CFRelease.argtypes = [ctypes.c_void_p]

        langs_ref = cf.CFLocaleCopyPreferredLanguages()
        if not langs_ref:
            return None
        try:
            if cf.CFArrayGetCount(langs_ref) > 0:
                first_ref = cf.CFArrayGetValueAtIndex(langs_ref, 0)
                buf = ctypes.create_string_buffer(64)
                # 0x08000100 = kCFStringEncodingUTF8
                if cf.CFStringGetCString(first_ref, buf, len(buf), 0x08000100):
                    return normalize_language(buf.value.decode("utf-8", errors="ignore"))
        finally:
            cf.CFRelease(langs_ref)
    except (AttributeError, OSError, ValueError):
        return None
    return None


def detect_system_language() -> LanguageCode:
    """Erkennt die Systemsprache plattformuebergreifend ('de' bei Deutsch, sonst 'en')."""
    if sys.platform == "win32":
        # Unter Windows zuerst Win32-UI-Sprache pruefen; POSIX-Env (Git Bash) nur als Fallback.
        win_lang = _detect_windows_language()
        if win_lang is not None:
            return win_lang
        env_lang = _detect_env_language()
        if env_lang is not None:
            return env_lang
    elif sys.platform == "darwin":
        env_lang = _detect_env_language()
        if env_lang is not None:
            return env_lang
        mac_lang = _detect_macos_language()
        if mac_lang is not None:
            return mac_lang
    else:
        env_lang = _detect_env_language()
        if env_lang is not None:
            return env_lang

    try:
        loc_name, _ = locale.getlocale()
    except ValueError:
        loc_name = None
    detected = normalize_language(loc_name)
    return detected if detected is not None else "en"


def resolve_language(preference: str | None = None) -> LanguageCode:
    """Loest effektive Sprache auf (SSHCNFGR_LANG > explizite Praeferenz > Systemerkennung)."""
    env_override = normalize_language_preference(os.environ.get(ENV_LANGUAGE_VAR))
    if env_override in ("de", "en"):
        return env_override

    pref = normalize_language_preference(preference)
    if pref in ("de", "en"):
        return pref
    return detect_system_language()


def init_language(preference: str | None = None) -> LanguageCode:
    """Initialisiert die aktive Sprache aus expliziter Praeferenz oder sshcnfgr.toml."""
    global _current_preference, _current_language, _initialized
    if preference is None:
        from .settings import load_ui_language

        preference = load_ui_language()

    pref = normalize_language_preference(preference)
    _current_preference = pref
    _current_language = resolve_language(pref)
    _initialized = True
    return _current_language


def set_language(preference: str) -> LanguageCode:
    """Wechselt die aktive Sprache zur Laufzeit ('auto', 'de' oder 'en')."""
    global _current_preference, _current_language, _initialized
    pref = normalize_language_preference(preference)
    _current_preference = pref
    _current_language = pref if pref in ("de", "en") else resolve_language("auto")
    _initialized = True
    return _current_language


def get_language() -> LanguageCode:
    """Liefert die aktuell aktive Sprache ('de' oder 'en')."""
    if not _initialized:
        init_language()
    return _current_language


def get_language_preference() -> LanguagePreference:
    """Liefert die konfigurierte Praeferenz ('auto', 'de' oder 'en')."""
    if not _initialized:
        init_language()
    return _current_preference


def tr(msg_key: str, /, **kwargs: object) -> str:
    """Uebersetzt einen Key in die aktive Sprache (mit EN-Fallback und Formatierung)."""
    lang = get_language()
    template = TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(msg_key)
    if template is None:
        template = TRANSLATIONS["en"].get(msg_key, msg_key)
    if kwargs:
        return template.format(**kwargs)
    return template
