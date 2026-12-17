"""Ayar dosyası (G41 / ESK-07): ekran alarm eşikleri ve otomatik kural (THR) değerleri. Qt'siz.

Program kapanınca eşikler kaybolmasın diye JSON dosyasında tutulur (B5: bilgisayarda).
Dosya yalnız bu bilgisayara özeldir, depoya girmez (`pc/ayarlar.json`, .gitignore).
Değerlerin geçerliliğini panel denetler (yüklenen değerler kutulara yazılıp Uygula'dan geçer).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from panel.alarms import Threshold

SETTINGS_VERSION = 1
SETTINGS_FILE = Path(__file__).resolve().parents[1] / "ayarlar.json"   # pc/ayarlar.json

Alarms = dict[str, Threshold]
Rules = dict[str, tuple]


def save_settings(path: str | Path, alarms: Alarms, rules: Rules) -> None:
    """Önce geçici dosyaya yazar, sonra yerine koyar (yazım yarıda kalırsa eski dosya sağlam kalır)."""
    path = Path(path)
    data = {
        "surum": SETTINGS_VERSION,
        "alarm_esikleri": {name: {"alt": t.low, "ust": t.high} for name, t in alarms.items()},
        "otomatik_kural": {kind: list(values) for kind, values in rules.items()},
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load_settings(path: str | Path) -> tuple[tuple[Alarms, Rules] | None, str | None]:
    """((alarm eşikleri, kurallar), None); dosya yoksa (None, None); bozuksa (None, hata metni)."""
    path = Path(path)
    if not path.exists():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        alarms = {name: Threshold(_number(v["alt"]), _number(v["ust"]))
                  for name, v in data["alarm_esikleri"].items()}
        rules = {kind: tuple(_number(x) for x in values)
                 for kind, values in data["otomatik_kural"].items()}
        if any(len(values) != 2 for values in rules.values()):
            raise ValueError("kural iki değer olmalı")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return None, f"Ayar dosyası okunamadı ({path.name}): {exc}"
    return (alarms, rules), None


def _number(value):
    """JSON sayısı ya da null; başka tür hata."""
    if value is None or (isinstance(value, (int, float)) and not isinstance(value, bool)):
        return value
    raise ValueError(f"sayı bekleniyordu: {value!r}")
