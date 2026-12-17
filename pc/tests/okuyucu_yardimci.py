"""Okuyucu (reader.py) testleri için ortak yardımcılar: sinyal kaydedici, betikli sunucu."""
from __future__ import annotations

import socket
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Slot

from panel.protocol import DataMsg, HelloMsg, encode

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sahte_arduino"))
from sahte_arduino import FakeArduino  # noqa: E402,F401  (testler buradan alır)


class Recorder(QObject):
    """Ana iş parçacığında yaşayan alıcı: sinyalleri ve geldikleri iş parçacığını kaydeder."""

    def __init__(self) -> None:
        super().__init__()
        self.statuses: list[str] = []
        self.errors: list[str] = []
        self.hellos: list[HelloMsg] = []
        self.data: list[tuple[DataMsg, float]] = []
        self.ping_replies: list[tuple[object, float]] = []
        self.counters: list[dict] = []
        self.slot_threads: set[QThread] = set()

    def connect_to(self, worker) -> None:
        worker.status.connect(self.on_status)
        worker.error.connect(self.on_error)
        worker.hello.connect(self.on_hello)
        worker.data.connect(self.on_data)
        worker.ping_reply.connect(self.on_ping_reply)
        worker.counters.connect(self.on_counters)

    def _mark(self) -> None:
        self.slot_threads.add(QThread.currentThread())

    @Slot(str)
    def on_status(self, state: str) -> None:
        self._mark()
        self.statuses.append(state)

    @Slot(str)
    def on_error(self, text: str) -> None:
        self._mark()
        self.errors.append(text)

    @Slot(object)
    def on_hello(self, msg: HelloMsg) -> None:
        self._mark()
        self.hellos.append(msg)

    @Slot(object, float)
    def on_data(self, msg: DataMsg, t: float) -> None:
        self._mark()
        self.data.append((msg, t))

    @Slot(object, float)
    def on_ping_reply(self, msg: object, t: float) -> None:
        self._mark()
        self.ping_replies.append((msg, t))

    @Slot(dict)
    def on_counters(self, counters: dict) -> None:
        self._mark()
        self.counters.append(counters)


def data_line(seq: int) -> str:
    """Geçerli bir $D satırı."""
    return encode(DataMsg(seq, seq * 50, 24.0, 50, 80.0, 0, 0, "M", 0))


class ScriptServer:
    """Tek bağlantıda verilen baytları sırayla yollayıp susan TCP sunucusu.

    script: (bekleme_sn, bayt) çiftleri. Ping'e cevap vermez (sessiz hat denemesi).
    """

    def __init__(self, script: list[tuple[float, bytes]]) -> None:
        self.script = script
        self._server = socket.create_server(("127.0.0.1", 0))
        self._server.settimeout(0.1)
        self.port = self._server.getsockname()[1]
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)

    @property
    def url(self) -> str:
        return f"socket://127.0.0.1:{self.port}"

    def start(self) -> ScriptServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)
        self._server.close()

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._server.accept()
            except (TimeoutError, socket.timeout):
                continue
            except OSError:
                return
            with conn:
                for delay, data in self.script:
                    time.sleep(delay)
                    conn.sendall(data)
                while not self._stop.is_set():   # bağlantıyı açık tutup sus
                    time.sleep(0.05)
                return
