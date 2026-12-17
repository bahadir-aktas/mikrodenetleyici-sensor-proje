"""Ekrandaki alarm eşikleri: doğrulama ve değerlendirme (G23 / ESK-01..03).

Qt'siz. Bu eşikler yalnız bilgisayarda kullanılır; Arduino'nun otomatik kuralı (THR)
ayrı bir şeydir (protokol 5.2 "Ekrandaki alarm ile bu kural aynı şey mi?").
Histerezis ve süre koşulu (ESK-04) Faz 6'da eklenir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class SensorInfo:
    label: str      # ekranda görünen ad
    unit: str
    low: float      # sensörün ölçebildiği en küçük değer (protokol $D tablosu)
    high: float


SENSORS: dict[str, SensorInfo] = {
    "temp": SensorInfo("Sıcaklık", "°C", 2.0, 110.0),
    "light": SensorInfo("Işık", "%", 0.0, 100.0),
    "dist": SensorInfo("Mesafe", "cm", 2.0, 400.0),
}


@dataclass(frozen=True)
class Threshold:
    """Alt ve/veya üst eşik; None = o tarafta eşik yok."""

    low: float | None = None
    high: float | None = None


class AlarmState(Enum):
    NORMAL = "normal"
    LOW = "alt eşiğin altında"
    HIGH = "üst eşiğin üstünde"
    NO_DATA = "veri yok"

    @property
    def is_alarm(self) -> bool:
        return self in (AlarmState.LOW, AlarmState.HIGH)


def _num(value: float) -> str:
    return f"{value:g}"


def _parse_side(info: SensorInfo, side: str, text: str, errors: list[str]) -> float | None:
    """Bir giriş kutusunu çözer; boşsa None, hatalıysa errors'a ekleyip None."""
    text = text.strip()
    if not text:
        return None
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        errors.append(f"{info.label} {side} eşiği sayı olmalı: {text!r}")
        return None
    if not info.low <= value <= info.high:
        errors.append(f"{info.label} {side} eşiği {_num(info.low)}–{_num(info.high)} {info.unit} "
                      f"aralığında olmalı: {_num(value)}")
        return None
    return value


def parse_threshold(sensor: str, low_text: str, high_text: str) -> tuple[Threshold | None, list[str]]:
    """Giriş kutularından eşik üretir (ESK-02).

    Geçerliyse (Threshold, []); değilse (None, Türkçe hata listesi) ve çağıran eski
    eşiği korur. Ondalık için nokta ya da virgül kabul edilir.
    """
    info = SENSORS[sensor]
    errors: list[str] = []
    low = _parse_side(info, "alt", low_text, errors)
    high = _parse_side(info, "üst", high_text, errors)
    if errors:
        return None, errors
    if low is not None and high is not None and low >= high:
        return None, [f"{info.label} alt eşiği üst eşikten küçük olmalı ({_num(low)} ≥ {_num(high)})"]
    return Threshold(low, high), []


def evaluate(value: float | None, threshold: Threshold) -> AlarmState:
    """Değeri eşikle karşılaştırır; eşik 'aşılınca' alarm (tam eşik değeri normal)."""
    if value is None or math.isnan(value):
        return AlarmState.NO_DATA
    if threshold.high is not None and value > threshold.high:
        return AlarmState.HIGH
    if threshold.low is not None and value < threshold.low:
        return AlarmState.LOW
    return AlarmState.NORMAL
