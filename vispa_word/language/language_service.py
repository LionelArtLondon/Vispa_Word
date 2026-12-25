"""Pure-Python Language Services facade for offline spell checking.

Uses BCP 47 locale identifiers, Python-string offsets, and a fail-open policy:
missing dictionaries or backend failures never block editing workflows.
Adapted from VISPA Language Services (spylls + Hunspell dictionaries).
"""

from __future__ import annotations

from pathlib import Path

from vispa_word.language.language_dictionary_backend import DictionaryBackend, create_backend_for_locale
from vispa_word.language.language_locale import available_locales, normalize_locale
from vispa_word.language.language_models import (
    ISSUE_TYPE_SPELLING,
    SPELLCHECK_SKIPPED_FIELDS,
    SpellingIssue,
    TextToken,
    VocabularyContext,
)
from vispa_word.language.language_tokenizer import tokenize_text


class LanguageService:
    """Offline language-services facade with per-instance backend caching."""

    def __init__(self, *, language_root: Path | str | None = None) -> None:
        self._language_root = (
            Path(language_root).expanduser().resolve() if language_root is not None else None
        )
        self._backends: dict[str, DictionaryBackend] = {}
        self._unavailable_locales: set[str] = set()

    def available_locales(self) -> tuple[str, ...]:
        return available_locales()

    def is_available(self, locale: str) -> bool:
        canonical = normalize_locale(locale)
        if canonical in self._backends:
            return True
        if canonical in self._unavailable_locales:
            return False
        return self.load_locale(canonical)

    def load_locale(self, locale: str) -> bool:
        canonical = normalize_locale(locale)
        if canonical in self._backends:
            return True
        if canonical in self._unavailable_locales:
            return False

        backend = create_backend_for_locale(canonical, language_root=self._language_root)
        if backend is None:
            self._unavailable_locales.add(canonical)
            return False

        self._backends[canonical] = backend
        return True

    def is_word_valid(
        self,
        word: str,
        *,
        locale: str,
        vocabulary: VocabularyContext | None = None,
    ) -> bool:
        surface = str(word or "")
        if not surface:
            return True

        vocab = vocabulary or VocabularyContext()
        if vocab.accepts_word(surface):
            return True

        canonical = normalize_locale(locale)
        backend = self._get_backend(canonical)
        if backend is None:
            return True

        return bool(backend.lookup(surface))

    def suggest(
        self,
        word: str,
        *,
        locale: str,
        limit: int = 5,
    ) -> tuple[str, ...]:
        if int(limit) <= 0:
            return ()

        surface = str(word or "")
        if not surface:
            return ()

        backend = self._get_backend(normalize_locale(locale))
        if backend is None:
            return ()

        suggestions: list[str] = []
        for candidate in backend.suggest(surface):
            suggestions.append(str(candidate))
            if len(suggestions) >= int(limit):
                break
        return tuple(suggestions)

    def tokenize(
        self,
        text: str,
        *,
        locale: str,
        field: str = "text",
    ) -> tuple[TextToken, ...]:
        _ = normalize_locale(locale)
        return tokenize_text(text, field=field)

    def check_text(
        self,
        text: str,
        *,
        locale: str,
        field: str = "text",
        vocabulary: VocabularyContext | None = None,
        suggestion_limit: int = 5,
    ) -> tuple[SpellingIssue, ...]:
        field_name = str(field or "text")
        if field_name in SPELLCHECK_SKIPPED_FIELDS:
            return ()
        if field_name == "speaker":
            return ()

        canonical = normalize_locale(locale)
        vocab = vocabulary or VocabularyContext()
        backend = self._get_backend(canonical)
        if backend is None:
            return ()

        issues: list[SpellingIssue] = []
        for token in tokenize_text(text, field=field_name):
            if not token.is_spellcheck_candidate():
                continue
            if vocab.accepts_word(token.text):
                continue
            if backend.lookup(token.text):
                continue
            suggestions = ()
            if int(suggestion_limit) > 0:
                suggestions = self.suggest(
                    token.text,
                    locale=canonical,
                    limit=suggestion_limit,
                )
            issues.append(
                SpellingIssue(
                    word=token.text,
                    start=int(token.start),
                    length=int(token.length),
                    locale=canonical,
                    suggestions=suggestions,
                    issue_type=ISSUE_TYPE_SPELLING,
                )
            )
        return tuple(issues)

    def _get_backend(self, locale: str) -> DictionaryBackend | None:
        canonical = normalize_locale(locale)
        if canonical in self._backends:
            return self._backends[canonical]
        if self.load_locale(canonical):
            return self._backends.get(canonical)
        return None
