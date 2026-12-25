"""Offline spell checking reused from VISPA Language Services."""

from vispa_word.language.language_service import LanguageService
from vispa_word.language.language_locale import DEFAULT_LOCALE, normalize_locale, supported_locales
from vispa_word.language.language_models import SpellingIssue, VocabularyContext

__all__ = [
    "LanguageService",
    "DEFAULT_LOCALE",
    "normalize_locale",
    "supported_locales",
    "SpellingIssue",
    "VocabularyContext",
]
