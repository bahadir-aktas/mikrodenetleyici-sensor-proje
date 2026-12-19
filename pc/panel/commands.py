"""Gönderilen komutların takibi: onay/ret eşlemesi ve 500 ms zaman aşımı (G24 / KMT-02, KMT-03).

Qt'siz; ana iş parçacığında (pencere) kullanılır. Komut numarasını okuyucu işçi verir
(`SerialWorker.send_command`); burada yalnız numara → komut eşlemesi tutulur.
Onay gecikmesi (latency_s) Faz 5'te komut gecikmesi ölçümünde (OLC-02) kullanılır.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from panel.protocol import (
    REASON_AUTO_MODE,
    REASON_BAD_CHECKSUM,
    REASON_BAD_VALUE,
    REASON_OUT_OF_RANGE,
    REASON_TOO_LONG,
    REASON_UNKNOWN_COMMAND,
    AckMsg,
)

ACK_TIMEOUT_S = 0.5     # protokol bölüm 6: onay bekleme süresi

REASON_TEXTS: dict[int, str] = {
    REASON_UNKNOWN_COMMAND: "Arduino bu komutu tanımıyor",
    REASON_BAD_VALUE: "Eksik ya da hatalı değer",
    REASON_BAD_CHECKSUM: "Komut yolda bozuldu (doğrulama kodu tutmadı)",
    REASON_TOO_LONG: "Komut çok uzun (en çok 48 karakter)",
    REASON_OUT_OF_RANGE: "Değer izin verilen aralığın dışında ya da kurala aykırı",
    REASON_AUTO_MODE: "Otomatik moddayken elle komut verilemez",
}


@dataclass(frozen=True)
class PendingCommand:
    cmd_id: int
    name: str
    values: tuple
    sent_at: float          # perf_counter


@dataclass(frozen=True)
class CommandResult:
    cmd_id: int
    name: str
    values: tuple
    ok: bool
    reason: int | None      # ret kodu; onay geldiyse ya da zaman aşımında None
    timed_out: bool
    latency_s: float | None  # gönderim → onay; zaman aşımında None

    @property
    def text(self) -> str:
        """Komutun okunur hali: 'LED 255', 'THR T 30.0 28.0'."""
        return " ".join([self.name, *(_fmt(v) for v in self.values)])

    @property
    def message(self) -> str:
        if self.ok:
            return f"{self.text} uygulandı"
        if self.timed_out:
            return (f"{self.text} uygulanamadı: Arduino {ACK_TIMEOUT_S * 1000:.0f} ms "
                    "içinde onay vermedi")
        reason = REASON_TEXTS.get(self.reason, f"ret kodu {self.reason}")
        return f"{self.text} uygulanmadı: {reason}"


def _fmt(value) -> str:
    return f"{value:.1f}" if isinstance(value, float) else str(value)


class CommandTracker:
    """Onayı beklenen komutlar; `unacked` zaman aşımına uğrayanların sayısı (HAT-02)."""

    def __init__(self, timeout_s: float = ACK_TIMEOUT_S, uncounted: tuple[str, ...] = ()) -> None:
        """uncounted: zaman aşımı `unacked`a katılmayan komut adları (arka plan göstergeleri)."""
        self.timeout_s = timeout_s
        self.uncounted = uncounted
        self.unacked = 0
        self._pending: dict[int, PendingCommand] = {}

    def sent(self, cmd_id: int, name: str, values: tuple, t: float) -> None:
        """Gönderilen komutu kaydeder (aynı numara varsa yenisi geçer: 65535 → 1 dönüşü)."""
        self._pending.pop(cmd_id, None)
        self._pending[cmd_id] = PendingCommand(cmd_id, name, tuple(values), t)

    def on_ack(self, ack: AckMsg, t: float) -> CommandResult | None:
        """Onayı bekleyen komutla eşler; bekleyen yoksa (geç onay, numara 0) None."""
        cmd = self._pending.pop(ack.cmd_id, None)
        if cmd is None:
            return None
        return CommandResult(cmd.cmd_id, cmd.name, cmd.values, ack.ok,
                             None if ack.ok else ack.reason, False, t - cmd.sent_at)

    def expire(self, now: float) -> list[CommandResult]:
        """Süresi dolan komutları çıkarıp 'uygulanamadı' sonucu döndürür (gönderim sırasıyla)."""
        expired = [c for c in self._pending.values() if now - c.sent_at >= self.timeout_s]
        for cmd in expired:
            del self._pending[cmd.cmd_id]
        self.unacked += sum(1 for c in expired if c.name not in self.uncounted)
        return [CommandResult(c.cmd_id, c.name, c.values, False, None, True, None) for c in expired]

    def pending(self) -> list[PendingCommand]:
        return list(self._pending.values())

    def clear(self) -> None:
        """Bağlantı kesildi: bekleyenler silinir, onaysız sayılmaz (kopma ayrı sayılır)."""
        self._pending.clear()


# --- Otomatik kural değerleri (G38 / KMT-04, ESK-05) -----------------------------------------
# THR,T,açma,kapama: fan kuralı (sıcaklık; açma > kapama, 1 ondalık)
# THR,L,açma,kapama: LED kuralı (ışık; açma < kapama, tam sayı) — protokol 5.2
RULE_DEFAULTS: dict[str, tuple[float, float] | tuple[int, int]] = {
    "T": (30.0, 28.0),                 # protokol bölüm 7: Arduino açılınca bu değerler
    "L": (20, 30),
}
RULE_TEMP_MIN, RULE_TEMP_MAX = 2.0, 110.0    # LM35 + 100 kΩ ölçüm aralığı (protokol $D)
RULE_LIGHT_MAX = 100


def _rule_number(label: str, text: str, integer: bool, errors: list[str]) -> float | int | None:
    text = text.strip().replace(",", ".")
    if not text:
        errors.append(f"{label} boş bırakılamaz")
        return None
    try:
        value = float(text)
    except ValueError:
        errors.append(f"{label} sayı olmalı: {text!r}")
        return None
    if not math.isfinite(value):
        errors.append(f"{label} sayı olmalı: {text!r}")
        return None
    if integer:
        if value != int(value):
            errors.append(f"{label} tam sayı olmalı: {text!r}")
            return None
        return int(value)
    return round(value, 1)


def parse_rule(kind: str, on_text: str, off_text: str) -> tuple[tuple | None, list[str]]:
    """Otomatik kural kutularını çözer. Geçerliyse ((açma, kapama), []), değilse (None, hatalar).

    Kurallar Arduino'daki denetimle aynıdır (geçersiz değer gönderilip ret yenmesin).
    """
    if kind == "T":
        label, integer, low, high, unit = "Fan kuralı", False, RULE_TEMP_MIN, RULE_TEMP_MAX, "°C"
    elif kind == "L":
        label, integer, low, high, unit = "LED kuralı", True, 0, RULE_LIGHT_MAX, "%"
    else:
        raise ValueError(f"Bilinmeyen kural: {kind!r}")
    errors: list[str] = []
    on = _rule_number(f"{label} açma değeri", on_text, integer, errors)
    off = _rule_number(f"{label} kapama değeri", off_text, integer, errors)
    if errors:
        return None, errors
    if not (low <= on <= high and low <= off <= high):
        return None, [f"{label} değerleri {low:g}–{high:g} {unit} aralığında olmalı"]
    if kind == "T" and not on > off:
        return None, [f"{label}: açma değeri kapamadan büyük olmalı (sıcakta fan açılır)"]
    if kind == "L" and not on < off:
        return None, [f"{label}: açma değeri kapamadan küçük olmalı (karanlıkta LED yanar)"]
    return (on, off), []
