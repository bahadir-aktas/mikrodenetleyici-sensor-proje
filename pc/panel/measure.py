"""Ölçüm araçları (G28–G31, G35; OLC-01..04, OLC-07, MIM-01).

Saf kısım (Qt'siz): istatistik, histogram, zaman pencereli kayıt, FPS sayacı, CSV,
saat farkı tahmini ve veri yaşı (G62 / OLC-05).
Qt'li kısım: ping ile gidiş-dönüş ölçümü (PingMeter) ve olay döngüsü gecikmesi (LoopLagMeter).
Bütün zamanlar time.perf_counter() saniyesi, bütün süreler milisaniye.
"""
from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from panel import csvio

WINDOW_S = 60.0                  # canlı dağılımlar için son 60 sn (OLC-03)
LOOP_LAG_INTERVAL_MS = 10        # olay döngüsü gecikmesi ölçen zamanlayıcının aralığı
PING_TIMEOUT_S = 1.0             # bu kadar sürede cevaplanmayan ping kayıp sayılır
PING_METHOD = "dur-bekle (yolda tek ping; sonraki cevap ya da 1 sn zaman aşımından sonra)"
CLOCK_WINDOW_S = 10.0            # saat farkı için bu kadar eski ping örnekleri kullanılır (OLC-05)
CLOCK_DRIFT = 0.005              # Arduino saat kayması üst sınırı (seramik rezonatör ±%0,5)
CSV_COMMENT = "# "
CSV_SERIES = "#diziler: "        # dizi adları (örneği olmayan dizi de geri okunsun)


# --- İstatistik ---------------------------------------------------------------------------------
@dataclass(frozen=True)
class Stats:
    """Bir ölçüm dizisinin özeti (OLC-01: en küçük, ortalama, ortanca, %95, en büyük)."""

    n: int
    min: float
    mean: float
    median: float
    p95: float
    max: float


def summarize(values: Iterable[float]) -> Stats | None:
    """Boş dizide None. %95 doğrusal ara değerle (numpy varsayılanı)."""
    arr = np.asarray(list(values), dtype=float)
    if arr.size == 0:
        return None
    return Stats(int(arr.size), float(arr.min()), float(arr.mean()), float(np.median(arr)),
                 float(np.percentile(arr, 95)), float(arr.max()))


def histogram(values: Iterable[float], bins: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """(kutu sayıları, kutu sınırları). Boş dizide iki boş dizi."""
    arr = np.asarray(list(values), dtype=float)
    if arr.size == 0:
        return np.array([], dtype=int), np.array([], dtype=float)
    return np.histogram(arr, bins=bins)


class RateMeter:
    """Gelen veri mesajlarının ölçülen hızı (G40 / KMT-05, OLC-08): varış anları, sınırlı bellek."""

    def __init__(self, max_items: int = 2000) -> None:      # 100 Hz'de 20 sn
        self._times: deque[float] = deque(maxlen=max_items)
        self._dropped = False                                 # bellekten düşen varış oldu mu

    @classmethod
    def for_duration(cls, rate_hz: float, seconds: float, margin: float = 1.5) -> RateMeter:
        """rate_hz'de en az seconds saniyeyi (payla) tutan sayaç (uzun ölçüm araçları için)."""
        return cls(max_items=max(2000, int(rate_hz * seconds * margin) + 100))

    def __len__(self) -> int:
        return len(self._times)

    def add(self, t: float) -> None:
        if len(self._times) == self._times.maxlen:
            self._dropped = True
        self._times.append(t)

    def count_between(self, t0: float, t1: float) -> int:
        """[t0, t1) aralığında gelen mesaj sayısı. Aralığın başı bellekten düşmüşse ValueError
        (eksik sayıp hızı düşük göstermek yerine)."""
        if self._dropped and self._times and t0 < self._times[0]:
            raise ValueError(f"RateMeter belleği ({self._times.maxlen} varış) {t0:.3f} anını "
                             f"kapsamıyor; RateMeter.for_duration ile daha büyük sayaç kullanın")
        return sum(1 for t in self._times if t0 <= t < t1)

    def rate(self, now: float, window_s: float = 2.0) -> float:
        """Son window_s saniyedeki mesaj/sn."""
        return sum(1 for t in self._times if now - window_s < t <= now) / window_s


class SeriesLog:
    """(zaman, değer) kaydı; window_s verilirse yalnız son window_s saniye tutulur."""

    def __init__(self, window_s: float | None = WINDOW_S) -> None:
        self.window_s = window_s
        self._items: deque[tuple[float, float]] = deque()

    def add(self, t: float, value: float) -> None:
        self._items.append((t, value))
        if self.window_s is not None:
            limit = t - self.window_s
            while self._items and self._items[0][0] < limit:
                self._items.popleft()

    def items(self) -> list[tuple[float, float]]:
        return list(self._items)

    def values(self) -> list[float]:
        return [v for _, v in self._items]

    def clear(self) -> None:
        self._items.clear()


class ClockSync:
    """Arduino saati (millis) ile bilgisayar saati arasındaki farkın tahmini (G62 / OLC-05).

    Her ping cevabı bir örnektir: (gönderim anı, varış anı, cevaptaki millis). Arduino millis'i
    gidiş-dönüşün ortasında okudu varsayılır; hata en çok RTT/2'dir. Arduino saati kayar
    (Uno'nun seramik rezonatörü ±%0,5 → saniyede 5 ms'ye kadar), bu yüzden örneğin belirsizliği
    yaşıyla büyür: RTT/2 + CLOCK_DRIFT × (şimdi − varış). En küçük belirsizlikli örnek seçilir.
    Kart yeniden başlayınca (millis sıfırlanır) reset() çağrılır.
    """

    def __init__(self, window_s: float = CLOCK_WINDOW_S, max_items: int = 256) -> None:
        self.window_s = window_s
        self._samples: deque[tuple[float, float, float]] = deque(maxlen=max_items)

    def add(self, t_send: float, t_recv: float, millis: int) -> None:
        self._samples.append((t_send, t_recv, millis / 1000.0))

    def reset(self) -> None:
        self._samples.clear()

    def estimate(self, now: float) -> tuple[float, float] | None:
        """(saat farkı sn, belirsizlik sn): bilgisayar anı = millis/1000 + saat farkı. Örnek yoksa None."""
        best: tuple[float, float] | None = None
        for t_send, t_recv, arduino_s in self._samples:
            if now - t_recv > self.window_s:
                continue
            uncertainty = (t_recv - t_send) / 2.0 + CLOCK_DRIFT * max(0.0, now - t_recv)
            if best is None or uncertainty < best[1]:
                best = ((t_send + t_recv) / 2.0 - arduino_s, uncertainty)
        return best


def data_age_ms(millis: int, arrival: float, shown: float, offset: float) -> float:
    """Veri yaşı: ölçüm anı (millis + saat farkı) ile ekranda görünme anı arasındaki süre (ms).

    Ölçüm varıştan önce yapılmıştır; saat farkı hatası ölçümü varıştan sonraya koyarsa yaş en az
    varıştan ekrana kadar geçen süre alınır (negatif yaş çıkmaz).
    """
    measured_at = min(millis / 1000.0 + offset, arrival)
    return (shown - measured_at) * 1000.0


class FrameMeter:
    """Ekran turlarını sayar: FPS (son 1 sn'deki tur) ve turlar arası süre (OLC-03)."""

    def __init__(self, window_s: float = WINDOW_S) -> None:
        self.intervals = SeriesLog(window_s)          # ms
        self._ticks: deque[float] = deque()
        self._last: float | None = None

    def tick(self, t: float) -> None:
        if self._last is not None:
            self.intervals.add(t, (t - self._last) * 1000.0)
        self._last = t
        self._ticks.append(t)
        while self._ticks and self._ticks[0] <= t - 1.0:
            self._ticks.popleft()

    def fps(self, now: float) -> float:
        """now'dan geriye 1 sn içindeki tur sayısı."""
        return float(sum(1 for t in self._ticks if now - 1.0 < t <= now))


# --- CSV (OLC-04) --------------------------------------------------------------------------------
def write_csv(path: str | Path, series: dict[str, list[tuple[float, float]]],
              conditions: dict[str, str]) -> None:
    """Uzun biçim: `olcum;zaman_s;deger`; koşullar başta `# anahtar: değer` satırları.

    Türkçe Excel biçiminde (csvio). Dizi adları ayrıca `#diziler:` satırında: örneği olmayan
    dizi de geri okunur.
    """
    with open(path, "w", newline="", encoding=csvio.ENCODING) as f:
        for key, value in conditions.items():
            f.write(f"{CSV_COMMENT}{key}: {value}\n")
        f.write(f"{CSV_SERIES}{csvio.DELIMITER.join(series)}\n")
        writer = csvio.writer(f)
        writer.writerow(["olcum", "zaman_s", "deger"])
        for name, items in series.items():
            for t, value in items:
                writer.writerow([name, csvio.format_number(float(t)), csvio.format_number(float(value))])


def read_csv(path: str | Path) -> tuple[dict[str, str], dict[str, list[tuple[float, float]]]]:
    """write_csv'nin yazdığını geri okur: (koşullar, ölçüm adı → [(zaman, değer)])."""
    conditions: dict[str, str] = {}
    series: dict[str, list[tuple[float, float]]] = {}
    with open(path, newline="", encoding=csvio.ENCODING) as f:
        rows = []
        for line in f:
            if line.startswith(CSV_SERIES):
                names = line[len(CSV_SERIES):].rstrip("\r\n").split(csvio.DELIMITER)
                series.update({name: [] for name in names if name})
            elif line.startswith(CSV_COMMENT):
                key, _, value = line[len(CSV_COMMENT):].rstrip("\r\n").partition(": ")
                conditions[key] = value
            else:
                rows.append(line)
    reader = csvio.reader(rows)
    next(reader, None)                                 # başlık
    for name, t, value in reader:
        series.setdefault(name, []).append((csvio.parse_number(t), csvio.parse_number(value)))
    return conditions, series


# --- Qt'li ölçerler ------------------------------------------------------------------------------
class PingMeter(QObject):
    """Ping gönderir, cevapların gidiş-dönüş süresini toplar (OLC-01).

    Dur ve bekle: aynı anda yalnız bir ping yoldadır; sonraki ping, cevap geldikten ya da
    süresi dolduktan sonraki ilk zamanlayıcı turunda gider (en sık interval_ms'de bir).
    Üst üste ping atılsaydı gerçek kartta (64 baytlık alma belleği, mesafe ölçümünde 25 ms'ye
    kadar meşgul) ping'ler kuyrukta bekler, ölçülen süre gidiş-dönüş değil kuyruk olurdu.

    sender(): (ping numarası, gönderim anı) ya da gönderilemediyse None (SerialWorker.send_ping).
    Cevaplar on_reply'a bağlanır; yalnız bu ölçerin gönderdiği numaralar sayılır (kalp atışı
    pingleri karışmaz). Varış anı okuyucu iş parçacığında alınır: ana döngünün yükü ölçüme girmez.
    """

    finished = Signal()

    def __init__(self, sender: Callable[[], tuple[int, float] | None], count: int = 1000,
                 interval_ms: int = 5, timeout_s: float = PING_TIMEOUT_S) -> None:
        super().__init__()
        self._sender = sender
        self.count = count
        self.timeout_s = timeout_s
        self.rtts_ms: list[float] = []
        self.samples: list[tuple[float, float]] = []   # (gönderim anı, rtt ms)
        self.lost = 0
        self._sent = 0
        self._outstanding: dict[int, float] = {}
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._on_timer)

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def running(self) -> bool:
        return self._timer.isActive()

    def done(self) -> bool:
        return self._sent >= self.count and not self._outstanding

    @Slot()
    def _on_timer(self) -> None:
        self._expire(time.perf_counter())
        if self._sent < self.count and not self._outstanding:    # dur ve bekle
            self._send_next()
        self._finish_if_done()

    def _send_next(self) -> None:
        result = self._sender()
        if result is None:                             # bağlı değil: denemeyi say, kayıp yaz
            self._sent += 1
            self.lost += 1
            return
        ping_id, t_sent = result
        self._outstanding[ping_id] = t_sent
        self._sent += 1

    def _expire(self, now: float) -> None:
        for ping_id, t_sent in list(self._outstanding.items()):
            if now - t_sent > self.timeout_s:
                del self._outstanding[ping_id]
                self.lost += 1

    @Slot(object, float)
    def on_reply(self, reply, t_arrival: float) -> None:
        t_sent = self._outstanding.pop(reply.ping_id, None)
        if t_sent is None:
            return                                     # kalp atışı ya da geç kalmış cevap
        rtt = (t_arrival - t_sent) * 1000.0
        self.rtts_ms.append(rtt)
        self.samples.append((t_sent, rtt))
        self._finish_if_done()

    def _finish_if_done(self) -> None:
        if self.done() and self._timer.isActive():
            self._timer.stop()
            self.finished.emit()


class LoopLagMeter(QObject):
    """Olay döngüsü gecikmesi (MIM-01, OLC-07): 10 ms'lik zamanlayıcı ne kadar geç çalışıyor.

    Her tetiklemede gecikme = (iki tetikleme arası süre) − 10 ms (eksiye düşerse 0).
    Ana döngü bir işle meşgulse (ör. bloke eden okuma) tetikleme gecikir ve değer büyür.
    """

    def __init__(self, interval_ms: int = LOOP_LAG_INTERVAL_MS, window_s: float = WINDOW_S,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.interval_ms = interval_ms
        self.log = SeriesLog(window_s)                 # ms
        self._last: float | None = None
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._on_timer)

    def start(self) -> None:
        self._last = None
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    @Slot()
    def _on_timer(self) -> None:
        now = time.perf_counter()
        if self._last is not None:
            lag = (now - self._last) * 1000.0 - self.interval_ms
            self.log.add(now, max(0.0, lag))
        self._last = now
