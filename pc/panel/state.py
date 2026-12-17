"""Son değerler, halka tamponlar ve hata sayaçları (G21).

Arayüz tarafında (ana iş parçacığı) PanelState tutulur; okuyucu işçi kendi Counters
nesnesini sayar ve anlık kopyasını sinyalle gönderir. Bellek sabittir: tampon dolunca
en eski örneğin üstüne yazılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from panel.protocol import DataMsg, ErrorKind, seq_gap

WINDOW_S = 60.0                         # ekranda tutulan süre
MAX_RATE_HZ = 100                       # RATE en çok 100
CAPACITY = int(WINDOW_S * MAX_RATE_HZ)  # 6000 örnek: en yüksek hızda bile 60 sn
COLUMNS = ("t", "temp", "light", "dist")  # t: varış anı (perf_counter, sn)


class RingBuffer:
    """Sabit boyutlu numpy halka tampon (satır = örnek, sütun = alan)."""

    def __init__(self, capacity: int, width: int) -> None:
        if capacity <= 0 or width <= 0:
            raise ValueError("Kapasite ve genişlik pozitif olmalı")
        self._data = np.full((capacity, width), np.nan)
        self._next = 0          # sıradaki yazma yeri
        self._count = 0

    @property
    def capacity(self) -> int:
        return self._data.shape[0]

    @property
    def width(self) -> int:
        return self._data.shape[1]

    @property
    def nbytes(self) -> int:
        """Ayrılan bellek (bayt); hiç değişmez."""
        return self._data.nbytes

    def __len__(self) -> int:
        return self._count

    def append(self, row: tuple[float, ...]) -> None:
        """Bir örnek ekler; tampon doluysa en eskisinin üstüne yazar."""
        if len(row) != self.width:
            raise ValueError(f"Satır {self.width} değer içermeli: {len(row)}")
        self._data[self._next] = row
        self._next = (self._next + 1) % self.capacity
        self._count = min(self._count + 1, self.capacity)

    def snapshot(self) -> np.ndarray:
        """Eskiden yeniye sıralı kopya (count × width)."""
        if self._count < self.capacity:
            return self._data[: self._count].copy()
        return np.concatenate((self._data[self._next:], self._data[: self._next]))

    def clear(self) -> None:
        self._data.fill(np.nan)
        self._next = 0
        self._count = 0


@dataclass
class Counters:
    """Okuyucunun saydıkları: gelen veri, bozuk ve kayıp mesaj, kopma, onaysız komut."""

    received: int = 0
    bad: int = 0
    bad_by_kind: dict[str, int] = field(default_factory=dict)
    lost: int = 0
    disconnects: int = 0
    unacked: int = 0                    # Faz 4b'de onay takibiyle artırılır
    _last_seq: int | None = None

    def count_data(self, seq: int) -> int:
        """Bir $D sayar; önceki sıra numarasına göre kaybolanları ekleyip döndürür."""
        gap = 0 if self._last_seq is None else seq_gap(self._last_seq, seq)
        self._last_seq = seq
        self.received += 1
        self.lost += gap
        return gap

    def count_bad(self, kind: ErrorKind) -> None:
        """Reddedilen bir satırı türüyle sayar."""
        self.bad += 1
        self.bad_by_kind[kind.name] = self.bad_by_kind.get(kind.name, 0) + 1

    def new_session(self) -> None:
        """Kart yeniden başladı ($H): sıra 0'dan başlar, kayıp sayılmaz."""
        self._last_seq = None

    def as_dict(self) -> dict:
        """Sinyalle gönderilecek bağımsız kopya."""
        return {"received": self.received, "bad": self.bad,
                "bad_by_kind": dict(self.bad_by_kind), "lost": self.lost,
                "disconnects": self.disconnects, "unacked": self.unacked}


class PanelState:
    """Arayüzün veri deposu: son 60 sn örnekleri, son mesaj, son sayaçlar."""

    def __init__(self, capacity: int = CAPACITY) -> None:
        self.buffer = RingBuffer(capacity, len(COLUMNS))
        self.last: DataMsg | None = None
        self.last_arrival: float | None = None
        self.counters: dict = {}

    def on_data(self, msg: DataMsg, t_arrival: float) -> None:
        """Veri mesajını saklar; ölçülemeyen değer NaN olur (0 değil)."""
        self.buffer.append((t_arrival, _num(msg.temp), _num(msg.light), _num(msg.dist)))
        self.last = msg
        self.last_arrival = t_arrival

    def mark_gap(self, t: float) -> None:
        """Bağlantı kesintisi: NaN satırı ekler, grafik çizgisi burada kesilir.

        Tampon boşsa ya da son satır zaten kesinti işaretiyse eklenmez.
        """
        rows = self.buffer.snapshot()
        if len(rows) == 0 or np.isnan(rows[-1, 1:]).all():
            return
        self.buffer.append((t, np.nan, np.nan, np.nan))

    def on_counters(self, counters: dict) -> None:
        self.counters = counters

    def samples(self) -> np.ndarray:
        """Tampondaki tüm örnekler (eskiden yeniye)."""
        return self.buffer.snapshot()

    def window(self, seconds: float, now: float | None = None) -> np.ndarray:
        """Son `seconds` saniyenin örnekleri; now verilmezse son örneğin anı."""
        rows = self.buffer.snapshot()
        if len(rows) == 0:
            return rows
        end = rows[-1, 0] if now is None else now
        return rows[rows[:, 0] >= end - seconds]


def _num(value: float | int | None) -> float:
    return np.nan if value is None else float(value)
