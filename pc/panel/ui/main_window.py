"""Ana pencere: bağlantı paneli, göstergeler, eyleyiciler, grafikler, durum çubuğu (G15, G22, G25).

Okuyucu işçinin sinyalleri yalnız veri deposuna (PanelState) yazar; ekran 33 ms'lik
zamanlayıcıyla (≈30 Hz) toplu güncellenir, mesaj başına çizim yapılmaz (MIM-02).
"""
from __future__ import annotations

import time

from PySide6.QtCore import QThread, QTimer, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QVBoxLayout, QWidget

from panel.protocol import DataMsg, HelloMsg
from panel.reader import CLOSED, CONNECTED, CONNECTING, LOST, SerialWorker, start_worker, stop_worker
from panel.state import WINDOW_S, PanelState
from panel.ui.panels import ActuatorPanel, ConnectionPanel, SensorGauge
from panel.ui.plots import SensorPlots

WINDOW_TITLE = "Sensör İzleme ve Kontrol Paneli"
REDRAW_MS = 33                      # ≈30 Hz ekran yenileme
WINDOW_SIZE = (1200, 800)
LEFT_COLUMN_WIDTH = 260

STATUS_VIEW = {
    CLOSED: ("Kapalı", "gray"),
    CONNECTING: ("Bağlanıyor…", "yellow"),
    CONNECTED: ("Bağlı", "green"),
    LOST: ("Koptu, yeniden deneniyor…", "red"),
}
COLOR_HEX = {"gray": "#888888", "yellow": "#e0a800", "green": "#28a745", "red": "#d9534f"}
STATUS_STYLE = "QLabel {{ background: {color}; color: white; padding: 2px 10px; border-radius: 4px; }}"


class MainWindow(QMainWindow):
    """Programın ana penceresi. Okuyucu işçiyi başlatır, durdurur ve gösterir."""

    def __init__(self, state: PanelState | None = None) -> None:
        super().__init__()
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(*WINDOW_SIZE)
        self.state = state if state is not None else PanelState()
        self._worker: SerialWorker | None = None
        self._thread: QThread | None = None
        self._retired: list[tuple[SerialWorker, QThread]] = []   # durması beklenen eski işçiler
        self._status = CLOSED
        self._status_color = "gray"

        self.connection = ConnectionPanel()
        self.gauges = {
            "temp": SensorGauge("Sıcaklık", "°C", 1),
            "light": SensorGauge("Işık", "%", 0),
            "dist": SensorGauge("Mesafe", "cm", 1),
        }
        self.actuators = ActuatorPanel()
        self.plots = SensorPlots()
        self._build_layout()

        self._status_label = QLabel()
        self._error_label = QLabel()
        self._info_label = QLabel()
        self.statusBar().addWidget(self._status_label)
        self.statusBar().addWidget(self._error_label, 1)
        self.statusBar().addPermanentWidget(self._info_label)

        self.connection.connect_requested.connect(self.connect_to)
        self.connection.disconnect_requested.connect(self.disconnect)
        self.timer = QTimer(self)
        self.timer.setInterval(REDRAW_MS)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self._show_status(CLOSED)

    def _build_layout(self) -> None:
        left = QVBoxLayout()
        for gauge in self.gauges.values():
            left.addWidget(gauge)
        left.addWidget(self.actuators)
        left.addStretch(1)
        left_box = QWidget()
        left_box.setLayout(left)
        left_box.setFixedWidth(LEFT_COLUMN_WIDTH)
        body = QHBoxLayout()
        body.addWidget(left_box)
        body.addWidget(self.plots, 1)
        root = QVBoxLayout()
        root.addWidget(self.connection)
        root.addLayout(body, 1)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

    # --- Bağlan / Kes -------------------------------------------------------------------------
    @Slot(str)
    def connect_to(self, url: str) -> None:
        """Varsa eski bağlantıyı kapatır, yeni okuyucu işçiyi başlatır."""
        self.disconnect()
        self._error_label.clear()
        worker = SerialWorker(url)
        worker.status.connect(self.on_status)
        worker.hello.connect(self.on_hello)
        worker.data.connect(self.on_data)
        worker.error.connect(self.on_error)
        worker.counters.connect(self.on_counters)
        self._worker = worker
        self._thread = start_worker(worker)
        self.connection.set_port(url)
        self.connection.set_connected(True)

    @Slot()
    def disconnect(self) -> None:
        """Okuyucuya dur der, beklemeden döner (arayüz donmaz).

        İşçi port açmaya çalışıyorsa bitmesi ≈2 sn sürebilir; o zamana kadar iş parçacığı
        _retired listesinde tutulur, geç gelen sinyalleri yok sayılır.
        """
        if self._worker is None or self._thread is None:
            return
        worker, thread = self._worker, self._thread
        self._worker = None
        self._thread = None
        worker.stop()
        self._retired.append((worker, thread))
        thread.finished.connect(self._reap_retired)
        self._show_status(CLOSED)

    @Slot()
    def _reap_retired(self) -> None:
        """Biten eski iş parçacıklarını listeden çıkarır."""
        self._retired = [(w, t) for w, t in self._retired if not t.isFinished()]

    def worker_stopped(self) -> bool:
        """Çalışan okuyucu iş parçacığı (şimdiki ya da eski) kalmadı mı."""
        current_done = self._thread is None or self._thread.isFinished()
        return current_done and all(t.isFinished() for _, t in self._retired)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Pencere kapanırken bütün okuyucuların bitmesi beklenir (asılı iş parçacığı kalmasın)."""
        self.timer.stop()
        self.disconnect()
        for worker, thread in self._retired:
            stop_worker(worker, thread)
        self._reap_retired()
        super().closeEvent(event)

    # --- İşçiden gelen sinyaller (ana iş parçacığında çalışır) -------------------------------------
    def _from_current_worker(self) -> bool:
        """Sinyal şu anki işçiden mi (eski işçinin geç gelen sinyali yok sayılır).

        Doğrudan çağrıda (test) sender() None'dır ve kabul edilir. Pencerenin kendi
        iç güncellemeleri bu denetimi kullanmaz (_show_status): başka bir sinyalin
        yuvası içinden çağrılınca sender() o sinyalin sahibini döndürür.
        """
        sender = self.sender()
        return sender is None or sender is self._worker

    @Slot(str)
    def on_status(self, state: str) -> None:
        if self._from_current_worker():
            self._show_status(state)

    def _show_status(self, state: str) -> None:
        """Durum çubuğunu ve düğmeleri günceller."""
        self._status = state
        text, color = STATUS_VIEW.get(state, (state, "gray"))
        self._status_color = color
        self._status_label.setText(text)
        self._status_label.setStyleSheet(STATUS_STYLE.format(color=COLOR_HEX[color]))
        if state in (CLOSED, LOST):
            self.state.mark_gap(time.perf_counter())   # kesinti grafikte çizgiyle birleşmesin
        if state == CLOSED:
            self.connection.set_connected(False)

    @Slot(object)
    def on_hello(self, msg: HelloMsg) -> None:
        if self._from_current_worker():
            self.state.mark_gap(time.perf_counter())   # kart yeniden başladı
            self._info_label.setText(f"Arduino yazılımı {msg.fw} · protokol {msg.proto}")

    @Slot(object, float)
    def on_data(self, msg: DataMsg, t_arrival: float) -> None:
        """Yalnız veri deposuna yazar; ekran zamanlayıcıyla güncellenir."""
        if self._from_current_worker():
            self.state.on_data(msg, t_arrival)

    @Slot(str)
    def on_error(self, text: str) -> None:
        if self._from_current_worker():
            self._error_label.setText(text)

    @Slot(dict)
    def on_counters(self, counters: dict) -> None:
        if self._from_current_worker():
            self.state.on_counters(counters)

    # --- Ekran yenileme (zamanlayıcı) -----------------------------------------------------------
    @Slot()
    def refresh(self, now: float | None = None) -> None:
        """Grafikleri ve göstergeleri tampondaki son duruma göre bir kerede günceller."""
        now = time.perf_counter() if now is None else now
        self.plots.update_from(self.state.window(WINDOW_S, now=now), now)
        last = self.state.last
        if last is not None:
            self.gauges["temp"].set_value(last.temp, last.temp_error)
            self.gauges["light"].set_value(last.light, last.light_error)
            self.gauges["dist"].set_value(last.dist, last.dist_error)
            self.actuators.set_state(last.led, last.fan, last.mode)

    # --- Test ve ölçüm yardımcıları -------------------------------------------------------------
    def status_text(self) -> str:
        return self._status_label.text()

    def status_color(self) -> str:
        return self._status_color

    def error_text(self) -> str:
        return self._error_label.text()
