"""TDD unit tests for bilingual Persian/English i18n catalogs."""

from __future__ import annotations

import array
import ast
import shutil
import struct
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.utils import translation


def _compile_po_to_mo_python(po_path: Path, mo_path: Path) -> None:
    """Pure-Python GNU .po -> .mo compiler fallback when msgfmt is absent on Windows."""
    messages: dict[str, str] = {}
    current_id: list[str] = []
    current_str: list[str] = []
    section: str | None = None

    def _flush() -> None:
        if current_id:
            msgid = "".join(current_id)
            msgstr = "".join(current_str)
            if msgstr or msgid == "":
                messages[msgid] = msgstr

    for raw_line in po_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("msgid "):
            _flush()
            current_id = [ast.literal_eval(line[6:].strip())]
            current_str = []
            section = "id"
        elif line.startswith("msgstr "):
            current_str = [ast.literal_eval(line[7:].strip())]
            section = "str"
        elif line.startswith('"'):
            piece = ast.literal_eval(line)
            if section == "id":
                current_id.append(piece)
            elif section == "str":
                current_str.append(piece)
    _flush()

    keys = sorted(messages.keys())
    offsets: list[tuple[int, int, int, int]] = []
    ids_bytes = b""
    strs_bytes = b""
    for key in keys:
        k_b = key.encode("utf-8")
        v_b = messages[key].encode("utf-8")
        offsets.append((len(ids_bytes), len(k_b), len(strs_bytes), len(v_b)))
        ids_bytes += k_b + b"\x00"
        strs_bytes += v_b + b"\x00"

    keystart = 7 * 4 + 16 * len(keys)
    valuestart = keystart + len(ids_bytes)
    koffsets: list[int] = []
    voffsets: list[int] = []
    for o1, l1, o2, l2 in offsets:
        koffsets.extend([l1, o1 + keystart])
        voffsets.extend([l2, o2 + valuestart])

    output = struct.pack(
        "Iiiiiii",
        0x950412DE,
        0,
        len(keys),
        7 * 4,
        7 * 4 + len(keys) * 8,
        0,
        0,
    )
    output += array.array("i", koffsets).tobytes()
    output += array.array("i", voffsets).tobytes()
    output += ids_bytes + strs_bytes
    mo_path.write_bytes(output)


@pytest.mark.unit
def test_locale_po_files_exist_compile_and_translate_core_strings() -> None:
    base_dir = Path(settings.BASE_DIR)
    fa_po = base_dir / "locale" / "fa" / "LC_MESSAGES" / "django.po"
    en_po = base_dir / "locale" / "en" / "LC_MESSAGES" / "django.po"

    assert fa_po.is_file(), "Persian locale/fa/LC_MESSAGES/django.po must exist"
    assert en_po.is_file(), "English locale/en/LC_MESSAGES/django.po must exist"

    fa_text = fa_po.read_text(encoding="utf-8")
    assert "fuzzy" not in fa_text.lower(), "Catalog must not contain fuzzy entries"

    if shutil.which("msgfmt"):
        call_command("compilemessages", locale=["fa", "en"], verbosity=0)
    else:
        _compile_po_to_mo_python(fa_po, fa_po.with_suffix(".mo"))
        _compile_po_to_mo_python(en_po, en_po.with_suffix(".mo"))

    fa_mo = fa_po.with_suffix(".mo")
    en_mo = en_po.with_suffix(".mo")
    assert fa_mo.is_file()
    assert en_mo.is_file()

    # Clear gettext cache so newly compiled .mo files are picked up
    translation.trans_real._translations.clear()

    with translation.override("fa"):
        assert translation.gettext("Document") != "Document"
        assert translation.gettext("Question") != "Question"
        assert translation.gettext("Answer") != "Answer"
        assert (
            translation.gettext("Validation failed. Please check the submitted fields.")
            != "Validation failed. Please check the submitted fields."
        )
        assert (
            translation.gettext("Upstream language model service is temporarily unavailable.")
            != "Upstream language model service is temporarily unavailable."
        )
        assert translation.gettext("Theme") == "تم"

    with translation.override("en"):
        assert translation.gettext("Theme") == "Theme"

