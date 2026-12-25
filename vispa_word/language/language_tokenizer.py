"""Unicode-aware text tokenization for VISPA Language Services.

Offsets are always measured against the original Python Unicode string.
Tokenization uses ``unicodedata.category`` rather than stdlib ``re`` Unicode
property classes (which are unavailable without a third-party regex engine).
"""

from __future__ import annotations

import re
import unicodedata

from vispa_word.language.language_models import (
    SPELLCHECK_SKIPPED_FIELDS,
    TOKEN_KIND_NUMBER,
    TOKEN_KIND_REFERENCE,
    TOKEN_KIND_WORD,
    TextToken,
)

_APOSTROPHE_CHARS = ("'", "\u2019")
_HYPHEN_CHAR = "-"
_MARKER_REFERENCE_RE = re.compile(r"^\d+(?:\.\d+)?$")


def _is_letter(character: str) -> bool:
    return len(character) == 1 and unicodedata.category(character).startswith("L")


def _is_word_inner(character: str) -> bool:
    return _is_letter(character) or character in _APOSTROPHE_CHARS or character == _HYPHEN_CHAR


def _trim_word_edges(text: str) -> str:
    trimmed = text
    while trimmed and (trimmed[0] in _APOSTROPHE_CHARS or trimmed[0] == _HYPHEN_CHAR):
        trimmed = trimmed[1:]
    while trimmed and (trimmed[-1] in _APOSTROPHE_CHARS or trimmed[-1] == _HYPHEN_CHAR):
        trimmed = trimmed[:-1]
    return trimmed


def _read_number_token(text: str, start: int) -> tuple[str, int]:
    index = start
    length = len(text)
    saw_dot = False
    while index < length:
        character = text[index]
        if character.isdigit():
            index += 1
            continue
        if character == "." and not saw_dot:
            next_index = index + 1
            if next_index < length and text[next_index].isdigit():
                saw_dot = True
                index += 1
                continue
        break
    return text[start:index], index


def tokenize_text(text: str, *, field: str = "text") -> tuple[TextToken, ...]:
    """Tokenize *text* for spelling analysis.

    Returns offsets against the unmodified source string. Non-word tokens such
    as numeric references are retained for offset fidelity but marked so callers
    can exclude them from spell checking.
    """
    field_name = str(field or "text")
    if field_name in SPELLCHECK_SKIPPED_FIELDS:
        return ()

    source = str(text or "")
    if not source:
        return ()

    tokens: list[TextToken] = []
    index = 0
    length = len(source)

    while index < length:
        character = source[index]
        if character.isspace():
            index += 1
            continue

        if character.isdigit():
            surface, next_index = _read_number_token(source, index)
            kind = TOKEN_KIND_REFERENCE if _MARKER_REFERENCE_RE.match(surface) else TOKEN_KIND_NUMBER
            tokens.append(
                TextToken(
                    text=surface,
                    start=index,
                    length=len(surface),
                    kind=kind,
                )
            )
            index = next_index
            continue

        if _is_letter(character):
            word_start = index
            index += 1
            while index < length and _is_word_inner(source[index]):
                index += 1
            surface = _trim_word_edges(source[word_start:index])
            if not surface or not _is_letter(surface[0]):
                continue
            trimmed_start = word_start + source[word_start:index].index(surface[0])
            tokens.append(
                TextToken(
                    text=surface,
                    start=trimmed_start,
                    length=len(surface),
                    kind=TOKEN_KIND_WORD,
                )
            )
            continue

        index += 1

    return tuple(tokens)
