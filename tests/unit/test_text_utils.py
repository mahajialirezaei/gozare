"""TDD unit tests for Persian/English text normalization, tokenization, and language detection."""

from __future__ import annotations

import pytest

from core.text_utils import detect_language, normalize_text, tokenize


@pytest.mark.unit
def test_normalize_text_folds_arabic_variants_digits_and_diacritics() -> None:
    raw = "كِتَابٌ يَابِسٌ در سال ۱۴۰۵ و ١٤٠٥ با  فاصله\u200cگذاری"
    normalized = normalize_text(raw)
    assert "ک" in normalized
    assert "ك" not in normalized
    assert "ي" not in normalized
    assert "1405" in normalized
    # Diacritics stripped
    assert "\u0650" not in normalized
    assert "\u064e" not in normalized
    # Multiple spaces collapsed
    assert "  " not in normalized


@pytest.mark.unit
def test_normalize_text_handles_empty_whitespace_and_zwnj_removal() -> None:
    assert normalize_text("") == ""
    assert normalize_text("   \n\t  ") == ""
    assert normalize_text("\ufeffسلام\u200e \u200fدنیا") == "سلام دنیا"
    assert normalize_text("می\u200cشود", preserve_zwnj=False) == "می شود"
    assert tokenize("") == []


@pytest.mark.unit
def test_tokenize_handles_bilingual_persian_and_english() -> None:
    text = "سامانه Gozare از LangChain و Python 3.12 برای پرسش از اسناد استفاده می‌کند!"
    tokens = tokenize(text)
    assert "سامانه" in tokens
    assert "gozare" in tokens
    assert "langchain" in tokens
    assert "python" in tokens
    assert "اسناد" in tokens
    assert "!" not in tokens


@pytest.mark.unit
def test_detect_language_identifies_persian_and_english() -> None:
    assert detect_language("") == "en"
    assert detect_language("این یک سند آزمایشی به زبان فارسی است.") == "fa"
    assert detect_language("This is an English sample document about RAG.") == "en"
    assert detect_language("12345 ???") == "en"
