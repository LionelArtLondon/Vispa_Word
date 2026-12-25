"""Pure-Python data models for VISPA Language Services."""

from __future__ import annotations

from dataclasses import dataclass, field


TOKEN_KIND_WORD = "word"
TOKEN_KIND_NUMBER = "number"
TOKEN_KIND_REFERENCE = "reference"

ISSUE_TYPE_SPELLING = "spelling"

SPELLCHECK_SKIPPED_FIELDS = frozenset(
    {
        "marker_reference",
        "page_label",
        "sheet_gap",
        "sheet_pad",
    }
)


def normalize_vocabulary_word(word: str) -> str:
    """Canonical custom-vocabulary key used for case-insensitive matching."""
    return str(word or "").replace("\u2019", "'").casefold()


@dataclass(frozen=True)
class TextToken:
    """A token extracted from the original Python Unicode string."""

    text: str
    start: int
    length: int
    kind: str = TOKEN_KIND_WORD

    @property
    def end(self) -> int:
        return int(self.start) + int(self.length)

    def is_spellcheck_candidate(self) -> bool:
        return self.kind == TOKEN_KIND_WORD and bool(self.text)


@dataclass(frozen=True)
class SpellingIssue:
    """Logical spelling issue with offsets against the original source text."""

    word: str
    start: int
    length: int
    locale: str
    suggestions: tuple[str, ...] = ()
    issue_type: str = ISSUE_TYPE_SPELLING


@dataclass(frozen=True)
class VocabularyContext:
    """Layered custom vocabulary applied before base dictionary lookup."""

    project_words: frozenset[str] = field(default_factory=frozenset)
    ignored_words: frozenset[str] = field(default_factory=frozenset)

    def folded_ignored_words(self) -> frozenset[str]:
        return frozenset(normalize_vocabulary_word(word) for word in self.ignored_words)

    def folded_project_words(self) -> frozenset[str]:
        return frozenset(normalize_vocabulary_word(word) for word in self.project_words)

    def accepts_word(self, word: str) -> bool:
        folded = normalize_vocabulary_word(word)
        if folded in self.folded_ignored_words():
            return True
        if folded in self.folded_project_words():
            return True
        return False
