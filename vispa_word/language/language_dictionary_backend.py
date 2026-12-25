"""Swappable Hunspell-compatible dictionary backends for Language Services."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Protocol, runtime_checkable

logger = logging.getLogger(__name__)


@runtime_checkable
class DictionaryBackend(Protocol):
    """Minimal offline dictionary interface used by ``LanguageService``."""

    def lookup(self, word: str) -> bool:
        ...

    def suggest(self, word: str) -> Iterable[str]:
        ...


def _normalize_lookup_word(word: str) -> str:
    """Map surface apostrophe variants to the ASCII form used by Hunspell data."""
    return str(word).replace("\u2019", "'")


class SpyllsDictionaryBackend:
    """Concrete backend wrapping spylls without exposing it publicly."""

    _LOOKUP_LIMIT = 50_000

    def __init__(self, dictionary: object) -> None:
        self._dictionary = dictionary
        self._lookups: dict[str, bool] = {}

    def lookup(self, word: str) -> bool:
        normalized = _normalize_lookup_word(word)
        known = self._lookups.get(normalized)
        if known is not None:
            return known
        try:
            valid = bool(self._dictionary.lookup(normalized))
        except Exception:
            logger.exception("Dictionary lookup failed")
            return True
        if len(self._lookups) >= self._LOOKUP_LIMIT:
            self._lookups.clear()
        self._lookups[normalized] = valid
        return valid

    def suggest(self, word: str) -> Iterable[str]:
        try:
            return tuple(str(item) for item in self._dictionary.suggest(_normalize_lookup_word(word)))
        except Exception:
            logger.exception("Dictionary suggestion failed")
            return ()


def create_spylls_backend(dictionary_base_path: Path) -> DictionaryBackend | None:
    """Load a Hunspell dictionary pair via spylls, failing gracefully."""
    base = Path(dictionary_base_path)
    try:
        from spylls.hunspell import Dictionary
    except Exception:
        logger.warning("spylls is unavailable; Language Services spellcheck disabled")
        return None

    try:
        dictionary = Dictionary.from_files(str(base))
    except Exception:
        logger.warning("Failed to load dictionary at %s", base, exc_info=True)
        return None

    return SpyllsDictionaryBackend(dictionary)


def create_backend_for_locale(
    locale: str,
    *,
    language_root: Path | None = None,
) -> DictionaryBackend | None:
    """Create a backend for *locale* when dictionary resources are present."""
    from vispa_word.language.language_paths import resolve_dictionary_base_path

    base_path = resolve_dictionary_base_path(locale, language_root=language_root)
    if base_path is None:
        return None
    return create_spylls_backend(base_path)
