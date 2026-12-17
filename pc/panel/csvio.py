"""Türkçe Excel'in doğrudan açabildiği CSV biçimi (Qt'siz; ölçüm ve veri kayıtları ortak kullanır).

Türkçe Windows'ta Excel CSV'yi ';' ile böler ve ondalık ayırıcı olarak virgül bekler; BOM'suz
UTF-8'de ı, ş, ° bozuk görünür. Bu yüzden: BOM'lu UTF-8, ';' ayırıcı, ondalık virgül.
"""
from __future__ import annotations

import csv
from typing import IO

ENCODING = "utf-8-sig"      # yazarken BOM ekler, okurken atlar
DELIMITER = ";"


def format_number(value: float | int | None) -> str:
    """Sayıyı kayıpsız yazar (repr), noktayı virgüle çevirir; None boş."""
    if value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    return repr(float(value)).replace(".", ",")


def parse_number(text: str) -> float | None:
    """format_number'ın tersi; boş metin None."""
    text = text.strip()
    if not text:
        return None
    return float(text.replace(",", "."))


def writer(f: IO[str]):
    return csv.writer(f, delimiter=DELIMITER)


def reader(lines):
    return csv.reader(lines, delimiter=DELIMITER)
