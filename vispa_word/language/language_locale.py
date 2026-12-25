"""BCP 47 locale identifiers for VISPA Language Services."""

from __future__ import annotations

DEFAULT_LOCALE = "fr-FR"

SUPPORTED_LOCALES: tuple[str, ...] = ("en-GB", "fr-FR")

_LOCALE_CANONICAL: dict[str, str] = {
    "en-gb": "en-GB",
    "en_gb": "en-GB",
    "fr-fr": "fr-FR",
    "fr_fr": "fr-FR",
}


def normalize_locale(raw: str | None) -> str:
    """Normalize a locale tag to VISPA canonical form, falling back safely."""
    text = str(raw or "").strip()
    if not text:
        return DEFAULT_LOCALE
    if text in SUPPORTED_LOCALES:
        return text
    lowered = text.replace("_", "-").lower()
    canonical = _LOCALE_CANONICAL.get(lowered)
    if canonical is not None:
        return canonical
    if "-" in lowered:
        language, region = lowered.split("-", 1)
        candidate = f"{language}-{region.upper()}"
        if candidate in SUPPORTED_LOCALES:
            return candidate
    if lowered.startswith("fr"):
        return "fr-FR"
    if lowered.startswith("en"):
        return "en-GB"
    return DEFAULT_LOCALE


def supported_locales() -> tuple[str, ...]:
    """Return locales VISPA currently recognizes."""
    return SUPPORTED_LOCALES


def available_locales() -> tuple[str, ...]:
    """Alias for supported locale listing used by LanguageService."""
    return supported_locales()
