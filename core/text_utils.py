"""Persian and English text normalization, tokenization, and language detection."""

from __future__ import annotations

import re
import unicodedata

_CHAR_TRANSLATION = str.maketrans(
    {
        # Arabic-to-Persian letter folding
        "ي": "ی",
        "ى": "ی",
        "ك": "ک",
        "ة": "ه",
        "ۀ": "ه",
        "أ": "ا",
        "إ": "ا",
        "ٱ": "ا",
        # Persian & Arabic-Indic digits -> ASCII
        "۰": "0",
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9",
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9",
    }
)

_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640\u200e\u200f\ufeff]")
_ZWNJ_SPACES_RE = re.compile(r"\s*\u200c+\s*")
_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[0-9A-Za-z\u0600-\u06FF]+")
_PERSIAN_LETTER_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_LETTER_RE = re.compile(r"[A-Za-z]")


def normalize_text(text: str, *, preserve_zwnj: bool = True) -> str:
    """Normalize Persian/Arabic variants, digits, diacritics, and whitespace."""
    if not text:
        return ""

    normalized = unicodedata.normalize("NFC", text)
    normalized = _DIACRITICS_RE.sub("", normalized)
    normalized = normalized.translate(_CHAR_TRANSLATION)
    if preserve_zwnj:
        normalized = _ZWNJ_SPACES_RE.sub("\u200c", normalized)
    else:
        normalized = normalized.replace("\u200c", " ")
    return _WHITESPACE_RE.sub(" ", normalized).strip()


def tokenize(text: str) -> list[str]:
    """Normalize and extract lowercase bilingual (Persian + English) word tokens."""
    normalized = normalize_text(text, preserve_zwnj=False).lower()
    if not normalized:
        return []
    return _TOKEN_RE.findall(normalized)


def detect_language(text: str) -> str:
    """Heuristically detect whether text is predominantly Persian ('fa') or English ('en')."""
    if not text:
        return "en"
    persian_count = len(_PERSIAN_LETTER_RE.findall(text))
    latin_count = len(_LATIN_LETTER_RE.findall(text))
    if persian_count > 0 and persian_count >= latin_count:
        return "fa"
    return "en"
