"""LED → LDR fiziksel uçtan uca gecikme ölçümü (Faz 9A M4; G63 / OLC-06).

LDR (A1) LED'e (D6) bakacak şekilde yerleştirilir. Bir deneme:
1. LED kapalı; ışık OFF_SETTLE_S oturur. Taban = son BASELINE_SAMPLES ışık değerinin ortancası.
2. `LED 255` gönderilir; gönderim anı (yazmadan hemen önce) kaydedilir.
3. Işığın tabandan en az RISE_PCT puan yüksek olduğu ilk veri mesajının geliş anı (okuyucu iş
   parçacığının damgası) ile gönderim anı arasındaki süre bir örnektir.
4. LED kapatılır, sonraki deneme.
Ölçülen süre: komutun gidişi + Arduino'nun uygulaması + LED'in yanması + LDR'nin tepkisi +
örnekleme (10 ms) + veri mesajı bekleyişi (hız 100 Hz'de en çok 10 ms) + dönüş. Onay beklenmez.
Işık TRIAL_TIMEOUT_S içinde yükselmezse deneme başarısız; MAX_FAILS art arda başarısızlıkta durulur
(LDR büyük olasılıkla LED'i görmüyor).

Qt'siz: ana pencere komutları gönderir, veri ve zaman damgalarını buraya verir.
"""
from __future__ import annotations

import statistics

from panel.measure import summarize

TRIALS = 20                    # OLC-06 kabul ölçütü: 20 deneme, ortanca
RATE_HZ = 100                  # çözünürlük: veri mesajı bekleyişi en çok 10 ms
OFF_SETTLE_S = 0.6             # LED kapandıktan sonra ışığın oturması (LDR düşüşü ≈30 ms; bolca pay)
BASELINE_SAMPLES = 5
RISE_PCT = 5                   # taban üstü bu kadar puan: gürültüden (±1) belirgin ilk yükseliş
TRIAL_TIMEOUT_S = 1.0
MAX_FAILS = 3
LED_FULL = 255

_SETTLE, _FIRE, _WAIT, _DONE = "settle", "fire", "wait", "done"


class LedLdrMeter:
    def __init__(self, trials: int = TRIALS) -> None:
        self.trials = trials
        self.samples: list[float] = []          # ms
        self._times: list[float] = []           # her örneğin veri geliş anı (CSV zaman_s)
        self.done = False
        self.ok = False
        self._state = _DONE
        self._phase_start = 0.0
        self._recent: list[int] = []
        self._baseline: float | None = None
        self._t_on: float | None = None
        self._fails = 0
        self._message = ""

    # --- Ana pencerenin çağırdıkları ---------------------------------------------------------
    def start(self, now: float) -> list[tuple]:
        self.samples, self.done, self.ok, self._fails, self._message = [], False, False, 0, ""
        self._times = []
        return self._begin_settle(now)

    def tick(self, now: float) -> list[tuple]:
        if self._state == _SETTLE:
            if now - self._phase_start >= OFF_SETTLE_S and len(self._recent) >= BASELINE_SAMPLES:
                self._baseline = statistics.median(self._recent[-BASELINE_SAMPLES:])
                self._state, self._t_on = _FIRE, None
                return [("LED", LED_FULL)]
        elif self._state == _WAIT and self._t_on is not None and now - self._t_on >= TRIAL_TIMEOUT_S:
            self._fails += 1
            if self._fails >= MAX_FAILS:
                return self._finish(False, f"Işık {MAX_FAILS} denemede değişmedi: LDR LED'e bakıyor mu? "
                                           "(LDR'yi LED'e yöneltip üstünü kapatın)")
            return self._begin_settle(now)
        return []

    def led_on_sent(self, t_sent: float) -> None:
        """`LED 255` porta yazılmadan hemen önceki an."""
        if self._state == _FIRE:
            self._state, self._t_on = _WAIT, t_sent

    def on_data(self, light: int | None, t_arrival: float) -> list[tuple]:
        if light is None:
            return []
        if self._state == _SETTLE:
            self._recent.append(light)
            del self._recent[:-BASELINE_SAMPLES]
        elif self._state == _WAIT and self._t_on is not None and t_arrival >= self._t_on \
                and light >= self._baseline + RISE_PCT:
            self.samples.append((t_arrival - self._t_on) * 1000.0)
            self._times.append(t_arrival)
            self._fails = 0
            if len(self.samples) >= self.trials:
                return self._finish(True, "")
            return self._begin_settle(t_arrival)
        return []

    def items(self) -> list[tuple[float, float]]:
        """(veri geliş anı, ms) çiftleri: ölçüm CSV'si (measure.write_csv)."""
        return list(zip(self._times, self.samples))

    def cancel(self, reason: str) -> list[tuple]:
        if self.done:
            return []
        return self._finish(False, reason)

    def result_text(self) -> str:
        s = summarize(self.samples)
        stats = "" if s is None else (f"ortanca {s.median:.1f} ms · %95 {s.p95:.1f} ms · "
                                      f"en az {s.min:.1f} ms · en çok {s.max:.1f} ms (n={s.n})")
        if self.ok:
            return stats
        return self._message + (f" · tamamlanan: {stats}" if stats else "")

    # --- İç -------------------------------------------------------------------------------------
    def _begin_settle(self, now: float) -> list[tuple]:
        self._state, self._phase_start, self._recent = _SETTLE, now, []
        return [("LED", 0)]

    def _finish(self, ok: bool, message: str) -> list[tuple]:
        self._state, self.done, self.ok, self._message = _DONE, True, ok, message
        return [("LED", 0)]
