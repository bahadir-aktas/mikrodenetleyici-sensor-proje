"""docs/protokol.md içindeki tam (doğrulama kodlu) örnek mesajları otomatik çıkarır.

Belge değişince testler kendiliğinden güncellenir; belge esastır.
"""
import re
from pathlib import Path

PROTOCOL_DOC = Path(__file__).resolve().parents[2] / "docs" / "protokol.md"

# `$` + tür harfi + boşluksuz gövde + `*` + iki onaltılık hane
EXAMPLE_PATTERN = re.compile(r"\$[A-Z][^\s`*$]*\*[0-9A-Fa-f]{2}(?![0-9A-Za-z])")


def doc_examples() -> list[str]:
    """Belgedeki tekrarsız örnek satırları, ilk görülme sırasıyla döndürür."""
    text = PROTOCOL_DOC.read_text(encoding="utf-8")
    return list(dict.fromkeys(EXAMPLE_PATTERN.findall(text)))
