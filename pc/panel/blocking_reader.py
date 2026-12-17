"""BİLEREK YANLIŞ TASARIM: okuma ana iş parçacığında (G35 / OLC-07 karşılaştırması için).

Programın kendisi bunu kullanmaz (MIM-01: okuma QThread'de). Bu sınıf yalnız
"bloke eden ↔ etmeyen" deneyinde aynı koşulda kıyas yapmak için var: zamanlayıcı her
turda `readline()` çağırır; satır gelene kadar (en çok okuma zaman aşımı kadar) ana döngü
bekler, bu sırada ekran çizilemez, tıklamalar işlenemez.

SerialWorker'ın çözme, sayaç, kalp atışı ve gönderme kodunu aynen kullanır; yalnız okuma
döngüsünün nerede çalıştığı farklıdır. Sinyaller aynı iş parçacığında doğrudan iletilir.
"""
from __future__ import annotations

import time

import serial
from PySide6.QtCore import QTimer, Slot

from panel.connection import PortOpenError, SafeWriter, open_port
from panel.reader import (
    CLOSED,
    CONNECTED,
    CONNECTING,
    COUNTERS_INTERVAL_S,
    LOST,
    NO_HELLO_MESSAGE,
    SerialWorker,
    _LineReader,
)

POLL_MS = 1             # zamanlayıcı aralığı: boşta kalan her fırsatta okumaya gider


class BlockingWorker(SerialWorker):
    """Ana iş parçacığında, zamanlayıcıyla readline çağıran okuyucu (yalnız deney)."""

    def __init__(self, url: str, **options) -> None:
        super().__init__(url, **options)
        self._port = None
        self._last_valid = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll)

    def start(self) -> None:
        """Portu açar, "hazırım"ı bekler (ana döngü bu sırada da bekler), okumayı başlatır."""
        self._set_state(CONNECTING)
        try:
            port = open_port(self.url)
        except PortOpenError as exc:
            self.error.emit(str(exc))
            self._finish()
            return
        if not self._wait_hello(_LineReader(port)):
            self.error.emit(NO_HELLO_MESSAGE)
            port.close()
            self._finish()
            return
        self._port = port
        with self._send_lock:
            self._writer = SafeWriter(port)
        # Kilit dışında: sinyal doğrudan (aynı iş parçacığı) iletilir; pencere "Bağlı"da
        # hemen komut (THR) gönderir ve send_command aynı kilidi ister.
        self._set_state(CONNECTED)
        self._last_valid = time.perf_counter()
        self._timer.start()

    def stop(self) -> None:
        super().stop()
        if self._timer.isActive() or self._port is not None:
            self._finish()

    @Slot()
    def _poll(self) -> None:
        try:
            line = self._port.readline()               # ← ana döngüyü bloke eden çağrı
        except (serial.SerialException, OSError):
            self._lost()
            return
        t_arrival = time.perf_counter()
        if line:
            if self._handle(line.rstrip(b"\n"), t_arrival):
                self._last_valid = t_arrival
            if self.slow_reader_ms:
                time.sleep(self.slow_reader_ms / 1000.0)
        now = time.perf_counter()
        if now - self._last_valid > self.link_lost_s or not self._heartbeat(now):
            self._lost()
            return
        if now - self._counters_sent_at >= COUNTERS_INTERVAL_S:
            self._emit_counters(now)

    def _lost(self) -> None:
        """Deney aracı: yeniden bağlanmaz, KOPTU gösterip kapanır."""
        self._counters.disconnects += 1
        self._set_state(LOST)
        self._finish()

    def _finish(self) -> None:
        self._timer.stop()
        with self._send_lock:
            self._writer = None
        if self._port is not None:
            self._port.close()
            self._port = None
        self._set_state(CLOSED)
        self.finished.emit()
