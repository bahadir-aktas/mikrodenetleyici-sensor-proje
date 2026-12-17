"""Sensör verisinin CSV'ye kaydı (G42 / KAY-01; rapor grafikleri için). Qt'siz.

Ana iş parçacığında kullanılır: add() yalnız satırı belleğe ekler (ucuz), flush() biriken
satırları tek seferde dosyaya yazar (toplu yazım; pencere saniyede bir çağırır). Böylece
yüksek veri hızında bile mesaj başına disk işlemi olmaz, ekran yenilemesi aksamaz.
Dosya Türkçe Excel biçiminde (csvio).
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from panel import csvio
from panel.protocol import DataMsg

DATA_COLUMNS = ["zaman_s", "saat", "sira", "arduino_ms", "sicaklik_c", "isik_yuzde", "mesafe_cm",
                "led", "fan", "mod", "hata"]
_INT_COLUMNS = {"sira", "arduino_ms", "isik_yuzde", "led", "fan", "hata"}
_TEXT_COLUMNS = {"saat", "mod"}


class DataRecorder:
    """Bir kayıt dosyası. zaman_s: ilk satırın varışından bu yana saniye (perf_counter)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._file = open(self.path, "w", newline="", encoding=csvio.ENCODING)
        self._writer = csvio.writer(self._file)
        self._writer.writerow(DATA_COLUMNS)
        self._file.flush()
        self._pending: list[tuple[DataMsg, float, float]] = []
        self._t0: float | None = None
        self.count = 0

    @property
    def closed(self) -> bool:
        return self._file is None

    def add(self, msg: DataMsg, t_arrival: float) -> None:
        if self._file is None:
            return
        if self._t0 is None:
            self._t0 = t_arrival
        self._pending.append((msg, t_arrival, time.time()))
        self.count += 1

    def flush(self) -> None:
        """Biriken satırları dosyaya yazar."""
        if self._file is None or not self._pending:
            return
        rows = [self._row(msg, t, wall) for msg, t, wall in self._pending]
        self._writer.writerows(rows)
        self._file.flush()
        self._pending.clear()                 # yalnız yazım başarılıysa: hatada satırlar kalır

    def close(self) -> None:
        """Kalanları yazar ve dosyayı kapatır; yazım hata verse de dosya kapanır (hata yükselir)."""
        if self._file is None:
            return
        try:
            self.flush()
        finally:
            self._release()

    def abort(self) -> None:
        """Yazım hatasından sonra: yazmayı denemeden dosyayı bırakır, hata yükseltmez."""
        self._release()

    def _release(self) -> None:
        file, self._file = self._file, None
        if file is not None:
            try:
                file.close()
            except OSError:
                pass                          # kapanırken arabelleği boşaltamadı: zaten hata bildirildi

    def _row(self, msg: DataMsg, t_arrival: float, wall: float) -> list[str]:
        f = csvio.format_number
        return [f(t_arrival - self._t0), datetime.fromtimestamp(wall).isoformat(timespec="milliseconds"),
                str(msg.seq), str(msg.millis), f(msg.temp), f(msg.light), f(msg.dist),
                str(msg.led), str(msg.fan), msg.mode, str(msg.err_mask)]


def read_data_csv(path: str | Path) -> list[dict]:
    """DataRecorder'ın yazdığını geri okur (test ve rapor için): sütun adı → değer."""
    with open(path, newline="", encoding=csvio.ENCODING) as f:
        rows = list(csvio.reader(f))
    result = []
    for values in rows[1:]:
        row: dict = {}
        for name, text in zip(rows[0], values):
            if name in _TEXT_COLUMNS:
                row[name] = text
            else:
                number = csvio.parse_number(text)
                row[name] = int(number) if number is not None and name in _INT_COLUMNS else number
        result.append(row)
    return result
