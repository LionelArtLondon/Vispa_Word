"""Resolve bundled Hunspell dictionary resource paths for Language Services."""

from __future__ import annotations

import os
from pathlib import Path

from vispa_word.language.language_locale import SUPPORTED_LOCALES, normalize_locale

LANGUAGE_ROOT_ENV = "VISPA_LANGUAGE_ROOT"

LOCALE_DIRECTORY_NAMES: dict[str, str] = {
    "en-GB": "en-GB",
    "fr-FR": "fr-FR",
}

LOCALE_FILE_STEMS: dict[str, str] = {
    "en-GB": "en_GB",
    "fr-FR": "fr_FR",
}


def get_language_resources_root() -> Path:
    """Return the root directory containing locale subfolders."""
    override = os.environ.get(LANGUAGE_ROOT_ENV, "").strip()
    if override:
        return Path(override).expanduser().resolve()

    here = Path(__file__).resolve()
    for base in here.parents:
        candidate = base / "assets" / "language"
        if candidate.is_dir():
            return candidate

    return here.parent.parent.parent / "assets" / "language"


def locale_directory_name(locale: str) -> str:
    canonical = normalize_locale(locale)
    return LOCALE_DIRECTORY_NAMES.get(canonical, canonical)


def locale_file_stem(locale: str) -> str:
    canonical = normalize_locale(locale)
    return LOCALE_FILE_STEMS.get(canonical, canonical.replace("-", "_"))


def resolve_dictionary_base_path(
    locale: str,
    *,
    language_root: Path | None = None,
) -> Path | None:
    """Return the dictionary base path passed to Hunspell loaders (no extension)."""
    canonical = normalize_locale(locale)
    if canonical not in SUPPORTED_LOCALES:
        return None

    root = Path(language_root).expanduser().resolve() if language_root is not None else get_language_resources_root()
    locale_dir = root / locale_directory_name(canonical)
    stem = locale_file_stem(canonical)
    aff_path = locale_dir / f"{stem}.aff"
    dic_path = locale_dir / f"{stem}.dic"
    if aff_path.is_file() and dic_path.is_file():
        return locale_dir / stem
    return None


def resolve_dictionary_files(
    locale: str,
    *,
    language_root: Path | None = None,
) -> tuple[Path, Path] | None:
    """Return ``(aff_path, dic_path)`` when both dictionary files exist."""
    base = resolve_dictionary_base_path(locale, language_root=language_root)
    if base is None:
        return None
    aff_path = Path(f"{base}.aff")
    dic_path = Path(f"{base}.dic")
    if aff_path.is_file() and dic_path.is_file():
        return aff_path, dic_path
    return None
