"""Ana pencere: bağlantı, göstergeler, eyleyiciler, grafikler, eşik/komut/hata panelleri
(G15, G22, G23, G24, G25, G26; G38 otomatik kural, G39 alarm histerezisi).

Okuyucu işçinin sinyalleri yalnız veri deposuna (PanelState) ve komut takipçisine yazar;
ekran 33 ms'lik zamanlayıcıyla (≈30 Hz) toplu güncellenir, mesaj başına çizim yapılmaz
(MIM-02). Alarm değerlendirmesi, sensör hata durumu ve onay zaman aşımı da bu turda yapılır.
"""
from __future__ import annotations

import time
from collections import deque
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QFrame,
    QPushButton,
    QScrollArea,
    QStyle,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from panel.alarms import SENSORS, AlarmState, AlarmTracker, Threshold
from panel.blocking_reader import BlockingWorker
from panel.commands import CommandResult, CommandTracker
from panel.indicators import INDICATOR_COMMANDS, REASON_UNKNOWN_COMMAND, Indicators
from panel.led_ldr import RATE_HZ as LDR_RATE_HZ
from panel.led_ldr import TRIALS as LDR_TRIALS
from panel.led_ldr import LedLdrMeter
from panel.measure import (
    PING_METHOD,
    ClockSync,
    FrameMeter,
    LoopLagMeter,
    PingMeter,
    RateMeter,
    SeriesLog,
    data_age_ms,
    histogram,
    summarize,
    write_csv,
)
from panel.protocol import MODE_MANUAL, AckMsg, DataMsg, EventMsg, HelloMsg
from panel.reader import CLOSED, CONNECTED, CONNECTING, LOST, SerialWorker, start_worker, stop_worker
from panel.recorder import DataRecorder
from panel.settings import load_settings, save_settings
from panel.state import WINDOW_S, PanelState
from panel.ui.panels import (
    DEFAULT_RATE_HZ,
    EVENT_TEXTS,
    ActuatorPanel,
    AutoRulePanel,
    CommandPanel,
    ConnectionPanel,
    ErrorPanel,
    EventLog,
    MeasurePanel,
    SensorGauge,
    ThresholdPanel,
)
from panel.ui.plots import SensorPlots

WINDOW_TITLE = "Sensör İzleme ve Kontrol Paneli"
REDRAW_MS = 33                      # ≈30 Hz ekran yenileme
WINDOW_SIZE = (1400, 860)
LEFT_COLUMN_WIDTH = 260
RIGHT_COLUMN_WIDTH = 340
STALE_S = 2.0                       # bu kadar süre veri gelmezse sensörler "veri gelmiyor" (HAT-01)
BLINK_S = 0.5                       # alarm yazısının yanıp sönme yarım periyodu
EVENT_FAILSAFE_ON, EVENT_FAILSAFE_OFF = 20, 21

STATUS_VIEW = {
    CLOSED: ("Kapalı", "gray"),
    CONNECTING: ("Bağlanıyor…", "yellow"),
    CONNECTED: ("Bağlı", "green"),
    LOST: ("Koptu, yeniden deneniyor…", "red"),
}
STATUS_LOG = {
    CLOSED: "Bağlantı kapatıldı",
    CONNECTED: "Bağlandı",
    LOST: "Bağlantı koptu, yeniden deneniyor",
}
COLOR_HEX = {"gray": "#888888", "yellow": "#e0a800", "green": "#28a745", "red": "#d9534f"}
STATUS_STYLE = "QLabel {{ background: {color}; color: white; padding: 2px 10px; border-radius: 4px; }}"
GAUGE_DECIMALS = {"temp": 1, "light": 0, "dist": 1}
ALARM_TEXT = {AlarmState.HIGH: "ÜST EŞİK AŞILDI", AlarmState.LOW: "ALT EŞİĞİN ALTINDA"}
ALARM_LOG = {AlarmState.HIGH: "üst eşiği aştı", AlarmState.LOW: "alt eşiğin altına indi"}
READER_THREAD, READER_BLOCKING = "thread", "bloke"
PING_COUNT = 1000                  # "Ölç" düğmesinin gönderdiği ping sayısı (OLC-01)
HIST_BINS = 20                      # ekrandaki dağılım grafiğinin kutu sayısı (OLC-03)
MEASURE_TEXT_S = 0.5                # ölçüm paneli yazılarının yenilenme aralığı
AGE_PENDING_MAX = 1000              # yaşı ölçülmeyi bekleyen en çok mesaj (100 Hz'de 10 sn)
CLOCK_WAIT_TEXT = "saat eşitleniyor (ilk ping cevabı bekleniyor)"
NOT_CONNECTED_TEXT = "Bağlı değil"          # elle kapatınca sensör satırları (hata sayılmaz)
BOARD_RESTART_LOG = ("Arduino yeniden başladı: mod Manuel'e döndü, LED ve fan kapandı; "
                     "kurallar yeniden gönderildi")
LDR_NEEDS_MANUAL = "Otomatik modda ölçülemez (LED'i kural yönetir): önce Manuel'e geçin"
NOT_CONNECTED_MEASURE = "Bağlı değil: ölçüm yapılamadı"
SIMULATED_PREFIXES = ("socket://", "rfc2217://")    # sahte / sanal Arduino / Wokwi
NOTE_SIMULATED = "gerçek kart değil (sahte/sanal Arduino): sayılar geçici, gerçek kart ölçümü Faz 9'da"
NOTE_REAL = "gerçek kart"
RECORD_TEXT = "Veriyi kaydet"
RECORD_FLUSH_S = 1.0                # veri kaydı toplu yazım aralığı (KAY-01)
COUNT_LOG_S = 5.0                   # bozuk/kayıp mesajlar olay listesine en sık bu aralıkla (HAT-03)
COUNT_LOG_TEXT = {"bad": "Bozuk mesaj", "lost": "Kayıp mesaj"}


def _box_text(value: float | int | None) -> str:
    """Ayar dosyasındaki değerin giriş kutusundaki yazımı (None boş)."""
    if value is None:
        return ""
    return f"{value:g}"


def _stats_text(values_ms) -> str:
    """Panel için kısa özet: ortanca, %95, en çok, örnek sayısı."""
    s = summarize(values_ms)
    if s is None:
        return "—"
    return f"ortanca {s.median:.1f} ms · %95 {s.p95:.1f} ms · en çok {s.max:.1f} ms (n={s.n})"


class MainWindow(QMainWindow):
    """Programın ana penceresi. Okuyucu işçiyi başlatır, durdurur ve gösterir.

    reader_options: SerialWorker'a geçen ek ayarlar (ör. test modu slow_reader_ms).
    reader_mode: "thread" (program böyle çalışır) ya da "bloke" (bilerek yanlış: okuma ana
    iş parçacığında; yalnız OLC-07 karşılaştırma deneyi için).
    """

    redrawn = Signal(float)          # her ekran turunun sonunda (tur anı, perf_counter)

    def __init__(self, state: PanelState | None = None, reader_options: dict | None = None,
                 reader_mode: str = READER_THREAD, settings_path: str | Path | None = None) -> None:
        if reader_mode not in (READER_THREAD, READER_BLOCKING):
            raise ValueError(f"Bilinmeyen okuma modu: {reader_mode!r}")
        super().__init__()
        self.reader_mode = reader_mode
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(*WINDOW_SIZE)
        self.state = state if state is not None else PanelState()
        self.reader_options = dict(reader_options or {})
        self.tracker = CommandTracker(uncounted=INDICATOR_COMMANDS)   # göstergeler sayılmaz (Faz 9A M3)
        self.command_latency = SeriesLog(window_s=None)   # gönderim → onay, ms (OLC-02)
        self.data_rate = RateMeter()                       # gelen $D/sn (KMT-05, OLC-08)
        self.frames = FrameMeter()                         # FPS, turlar arası süre (OLC-03)
        self.clock = ClockSync()                           # Arduino ↔ bilgisayar saat farkı (OLC-05)
        self.data_age = SeriesLog()                        # ölçüm → ekranda görünme, ms (OLC-05)
        self._age_pending: deque[tuple[int, float]] = deque(maxlen=AGE_PENDING_MAX)  # (millis, varış)
        self._age_uncertainty_ms: float | None = None      # son saat farkı tahmininin belirsizliği
        self.loop_lag = LoopLagMeter(parent=self)          # olay döngüsü gecikmesi (MIM-01)
        self.ping_meter: PingMeter | None = None           # son "Ölç" (OLC-01)
        self.led_ldr: LedLdrMeter | None = None            # son "LED → LDR ölç" (OLC-06)
        self._ldr_active = False
        self._ldr_clock = time.perf_counter                # LED 255 gönderim anı (testte değiştirilir)
        self.ping_count = PING_COUNT
        self._ping_worker: SerialWorker | None = None      # süren ölçümün bağlı olduğu okuyucu
        self._url = ""
        self._measure_text_at = float("-inf")
        self._worker: SerialWorker | None = None
        self._thread: QThread | None = None
        self._retired: list[tuple[SerialWorker, QThread]] = []   # durması beklenen eski işçiler
        self._status = CLOSED
        self._status_color = "gray"
        self.alarm_tracker = AlarmTracker()                # histerezis + 0,5 sn (ESK-04)
        self.indicators = Indicators()                     # karttaki RGB rengi ve buzzer (Faz 9A M3)
        self._alarms: dict[str, AlarmState] = {name: AlarmState.NO_DATA for name in SENSORS}
        self._known: dict[str, AlarmState] = {name: AlarmState.NORMAL for name in SENSORS}  # son bilinen
        self._alarm_since: dict[str, float | None] = {name: None for name in SENSORS}
        # Ayar dosyası (ESK-07): None ise hiçbir dosya okunmaz/yazılmaz (testler, araçlar)
        self.settings_path = Path(settings_path) if settings_path is not None else None
        self._settings_ready = False          # yükleme bitmeden kaydetme (dosyayı ezmesin)
        self.recorder: DataRecorder | None = None          # veri kaydı (KAY-01)
        self._recorder_flushed_at = 0.0
        self._gap_logged = False                           # "veri gelmiyor" olay listesine yazıldı mı
        self._logged_counts = {"bad": 0, "lost": 0}        # olay listesine yazılmış toplamlar
        self._counts_logged_at = float("-inf")

        self.connection = ConnectionPanel()
        self.gauges = {name: SensorGauge(info.label, info.unit, GAUGE_DECIMALS[name])
                       for name, info in SENSORS.items()}
        for name, gauge in self.gauges.items():
            gauge.ack_requested.connect(lambda name=name: self.acknowledge_alarm(name))
        self.actuators = ActuatorPanel()
        self.plots = SensorPlots()
        self.thresholds = ThresholdPanel()
        self.commands = CommandPanel()
        self.auto_rules = AutoRulePanel()
        self.errors = ErrorPanel()
        self.event_log = EventLog()
        self.measure_panel = MeasurePanel()
        self.record_button = QPushButton(RECORD_TEXT)
        self.record_button.clicked.connect(self._toggle_recording)
        self._build_layout()

        self._status_label = QLabel()
        self._error_label = QLabel()
        self._info_label = QLabel()
        self.statusBar().addWidget(self._status_label)
        self.statusBar().addWidget(self._error_label, 1)
        self.statusBar().addPermanentWidget(self._info_label)

        self.connection.connect_requested.connect(self.connect_to)
        self.connection.disconnect_requested.connect(self.disconnect)
        self.thresholds.changed.connect(self._on_thresholds)
        self.commands.command_requested.connect(self._on_command_requested)
        self.auto_rules.changed.connect(self._on_auto_rules)
        self.measure_panel.measure_requested.connect(self.start_ping_measurement)
        self.measure_panel.save_requested.connect(self._ask_save_measurements)
        self.measure_panel.ldr_requested.connect(lambda: self.start_led_ldr_measurement())
        self.timer = QTimer(self)
        self.timer.setInterval(REDRAW_MS)
        # Kaba zamanlayıcı Windows'ta 15,6 ms adıma yuvarlar: 33 ms → ≈47 ms (≈21 FPS, hedef ≥ 25)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.loop_lag.start()
        self._show_status(CLOSED)
        self._load_settings()

    def _build_layout(self) -> None:
        left = QVBoxLayout()
        for gauge in self.gauges.values():
            left.addWidget(gauge)
        left.addWidget(self.actuators)
        left.addWidget(self.auto_rules)       # sağ sütun dolu; eyleyicilerin kuralı yanlarında
        left.addStretch(1)
        left_box = QWidget()
        left_box.setLayout(left)
        left_box.setFixedWidth(LEFT_COLUMN_WIDTH)
        right = QVBoxLayout()
        for panel in (self.thresholds, self.commands, self.errors):
            right.addWidget(panel)
        # Olay listesi ve ölçümler sekmeli: olay listesi sütunun kalan yüksekliğini alır (HAT-03)
        self.side_tabs = QTabWidget()
        self.side_tabs.addTab(self.event_log, "Olaylar")
        self.side_tabs.addTab(self.measure_panel, "Ölçümler")
        right.addWidget(self.side_tabs, 1)
        right_box = QWidget()
        right_box.setLayout(right)
        right_box.setFixedWidth(RIGHT_COLUMN_WIDTH)
        body = QHBoxLayout()
        body.addWidget(self._scroll_column(left_box))
        body.addWidget(self.plots, 1)
        body.addWidget(self._scroll_column(right_box))
        top = QHBoxLayout()
        top.addWidget(self.connection, 1)
        top.addWidget(self.record_button)
        root = QVBoxLayout()
        root.addLayout(top)
        root.addLayout(body, 1)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

    def _scroll_column(self, box: QWidget) -> QScrollArea:
        """Yan sütunu dikey kaydırılabilir yapar: ekran kısaysa pencere sığar, alt kısım
        kaydırılarak görülür (1920×1080'de sütunlar ≈1060 px istiyordu, 2026-12-18)."""
        area = QScrollArea()
        area.setWidget(box)
        area.setWidgetResizable(True)                 # yer varsa sütun tüm yüksekliği alır
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bar = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
        area.setFixedWidth(box.width() + bar)         # kaydırma çubuğu içeriği daraltmasın
        return area

    # --- Bağlan / Kes -------------------------------------------------------------------------
    @Slot(str)
    def connect_to(self, url: str) -> None:
        """Varsa eski bağlantıyı kapatır, yeni okuyucu işçiyi başlatır."""
        self.disconnect()
        self._error_label.clear()
        blocking = self.reader_mode == READER_BLOCKING
        worker = (BlockingWorker if blocking else SerialWorker)(url, **self.reader_options)
        worker.status.connect(self.on_status)
        worker.hello.connect(self.on_hello)
        worker.data.connect(self.on_data)
        worker.ack.connect(self.on_ack)
        worker.clock_sample.connect(self.on_clock_sample)
        worker.event.connect(self.on_event)
        worker.error.connect(self.on_error)
        worker.counters.connect(self.on_counters)
        self._worker = worker
        self._url = url
        self.connection.set_port(url)
        self.connection.set_connected(True)
        if blocking:
            worker.start()                    # bilerek ana iş parçacığında (yalnız OLC-07 deneyi)
        else:
            self._thread = start_worker(worker)

    @Slot()
    def disconnect(self) -> None:
        """Okuyucuya dur der, beklemeden döner (arayüz donmaz).

        İşçi port açmaya çalışıyorsa bitmesi ≈2 sn sürebilir; o zamana kadar iş parçacığı
        _retired listesinde tutulur, geç gelen sinyalleri yok sayılır.
        Süren ping ölçümü yarıda kesilir.
        """
        self._end_ping_measurement(interrupted=True)
        if isinstance(self._worker, BlockingWorker):   # bloke eden mod: iş parçacığı yok, hemen durur
            worker, self._worker = self._worker, None
            worker.stop()
            self._show_status(CLOSED)
            return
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
        self.loop_lag.stop()
        self.disconnect()
        self.stop_recording()                     # kalan satırlar yazılır
        for worker, thread in self._retired:
            stop_worker(worker, thread)
        self._reap_retired()
        super().closeEvent(event)

    # --- Komutlar (ana iş parçacığı) ------------------------------------------------------------
    @Slot(str, tuple)
    def _on_command_requested(self, name: str, values: tuple) -> None:
        if name == "RATE" and self._status != CONNECTED:
            return                                # seçim listede kalır, bağlanınca gider
        self.send_command(name, *values)

    def send_command(self, name: str, *values, quiet: bool = False) -> int | None:
        """Komutu okuyucu üzerinden gönderir ve onay takibine alır. Bağlı değilse None.
        quiet: gösterge komutu (RGB, BUZ); komut panelinin sonuç yazısına dokunmaz."""
        worker = self._worker
        t_sent = time.perf_counter()          # yazmadan önce: hızlı onayda gecikme eksi çıkmasın
        cmd_id = worker.send_command(name, *values) if worker is not None else None
        if quiet:
            if cmd_id is not None:
                self.tracker.sent(cmd_id, name, values, t_sent)
            return cmd_id
        if cmd_id is None:
            self.commands.show_result("Bağlı değil: komut gönderilemedi", False)
            self.commands.revert(name)            # kaydırıcı hemen gerçek değere döner
            return None
        self.tracker.sent(cmd_id, name, values, t_sent)
        text = " ".join([name, *(str(v) for v in values)])
        self.commands.show_result(f"{text} gönderildi, onay bekleniyor…", None)
        return cmd_id

    def send_board_setup(self) -> None:
        """Bağlanınca / kart yeniden başlayınca: kurallar ve (varsayılan değilse) seçili veri hızı."""
        self.send_rules()
        rate = self.commands.selected_rate()
        if rate != DEFAULT_RATE_HZ:
            self.send_command("RATE", rate)

    def send_rules(self, rules: dict[str, tuple] | None = None) -> None:
        """Otomatik kural değerlerini (THR; verilmezse hepsini) Arduino'ya gönderir.
        Ekran alarm eşikleri gönderilmez (B5)."""
        for kind, (on, off) in (rules if rules is not None else self.auto_rules.values()).items():
            self.send_command("THR", kind, on, off)

    @Slot(object)
    def _on_auto_rules(self, applied: dict) -> None:
        """Bağlıysa uygulanan kurallar hemen gider; değilse saklanır, bağlanınca hepsi gider."""
        if self._status == CONNECTED:
            self.send_rules(applied)
        self._save_settings()

    def _show_command_result(self, result: CommandResult) -> None:
        if result.name in INDICATOR_COMMANDS:            # gösterge: sessiz; sorun olay listesine
            note = self.indicators.on_result(result.name, result.ok, result.reason)
            if note is not None:
                self.event_log.add(note)
            elif not result.ok and not result.timed_out and result.reason != REASON_UNKNOWN_COMMAND:
                self.event_log.add(result.message)
            return
        self.commands.show_result(result.message, result.ok)
        if not result.ok:
            self.event_log.add(result.message)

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
        """Durum çubuğunu, düğmeleri ve olay listesini günceller."""
        if state != self._status and state in STATUS_LOG:
            self.event_log.add(STATUS_LOG[state])
        newly_connected = state == CONNECTED and self._status != CONNECTED
        self._status = state
        if newly_connected:
            self.indicators.reset()                     # kart açılışta göstergeleri kapatır
            self.indicators.forget_unsupported()        # başka program yüklenmiş olabilir
            self.send_board_setup()                     # kart açılışta varsayılan kurala ve hıza döner
        text, color = STATUS_VIEW.get(state, (state, "gray"))
        self._status_color = color
        self._status_label.setText(text)
        self._status_label.setStyleSheet(STATUS_STYLE.format(color=COLOR_HEX[color]))
        if state in (CLOSED, LOST):
            self.state.mark_gap(time.perf_counter())   # kesinti grafikte çizgiyle birleşmesin
            self.tracker.clear()                        # onayı artık gelemez; kopma ayrıca sayılır
            self.clock.reset()                          # yeni bağlantıda kart yeniden başlamış olabilir
            self._age_pending.clear()
            self.indicators.reset()
            if self._ldr_active:
                self._ldr_send(self.led_ldr.cancel("Bağlantı kesildi: ölçüm yarıda kaldı"))
        if state == CLOSED:
            self.connection.set_connected(False)
            self._gap_logged = False                    # kapatınca "veri gelmiyor" sayılmaz

    @Slot(object)
    def on_hello(self, msg: HelloMsg) -> None:
        if self._from_current_worker():
            self.state.mark_gap(time.perf_counter())   # kart yeniden başladı
            self.clock.reset()                         # millis sıfırlandı: eski saat farkı geçersiz
            self._age_pending.clear()
            self.errors.set_failsafe(False)            # yeni açılan kart güvenli durumda değil
            self.indicators.reset()                    # açılışta RGB ve buzzer kapalı
            self._info_label.setText(f"Arduino yazılımı {msg.fw} · protokol {msg.proto}")
            if self._status == CONNECTED:              # bağlıyken yeniden başladı: kurallar sıfırlandı
                self.event_log.add(BOARD_RESTART_LOG)  # çoğu zaman besleme düşmesi (Faz 9 B8)
                self.send_board_setup()                # (bağlanırken gelen "hazırım"da CONNECTED'da gider)

    @Slot(object, float)
    def on_data(self, msg: DataMsg, t_arrival: float) -> None:
        """Yalnız veri deposuna yazar; ekran zamanlayıcıyla güncellenir."""
        if self._from_current_worker():
            self.state.on_data(msg, t_arrival)
            self.data_rate.add(t_arrival)                # ölçülen veri hızı (KMT-05, OLC-08)
            self._age_pending.append((msg.millis, t_arrival))   # yaşı ilk çizildiğinde ölçülür
            if self.recorder is not None:
                self.recorder.add(msg, t_arrival)        # yalnız belleğe; diske toplu yazılır
            if self._ldr_active:
                self._ldr_send(self.led_ldr.on_data(msg.light, t_arrival))

    @Slot(float, float, int)
    def on_clock_sample(self, t_send: float, t_recv: float, millis: int) -> None:
        """Ping cevabı: saat farkı tahminine örnek (OLC-05)."""
        if self._from_current_worker():
            self.clock.add(t_send, t_recv, millis)

    def _measure_data_age(self, now: float) -> None:
        """Son turdan beri gelen her mesajın yaşını ekranda ilk göründüğü an ölçer (OLC-05)."""
        estimate = self.clock.estimate(now)
        if estimate is None:
            self._age_pending.clear()                  # saat eşitlenmeden gelenler ölçülmez
            return
        offset, self._age_uncertainty_ms = estimate[0], estimate[1] * 1000.0
        while self._age_pending:
            millis, arrival = self._age_pending.popleft()
            self.data_age.add(now, data_age_ms(millis, arrival, now, offset))

    @Slot(object, float)
    def on_ack(self, msg: AckMsg, t_arrival: float | None = None) -> None:
        """t_arrival: onayın porttan okunduğu an (okuyucu iş parçacığında); komut gecikmesi
        bununla hesaplanır, ana döngünün meşguliyeti ölçüme girmez (OLC-02)."""
        if not self._from_current_worker():
            return
        t = time.perf_counter() if t_arrival is None else t_arrival
        result = self.tracker.on_ack(msg, t)
        if result is not None:
            if result.latency_s is not None and result.name not in INDICATOR_COMMANDS:   # OLC-02
                self.command_latency.add(t, result.latency_s * 1000.0)
            self._show_command_result(result)

    @Slot(object)
    def on_event(self, msg: EventMsg) -> None:
        if not self._from_current_worker():
            return
        self.event_log.add(f"Arduino: {EVENT_TEXTS.get(msg.code, msg.name)}")
        if msg.code == EVENT_FAILSAFE_ON:
            self.errors.set_failsafe(True)
            self.indicators.reset()                     # kart RGB ve buzzer'ı kapattı (protokol 5.1)
        elif msg.code == EVENT_FAILSAFE_OFF:
            self.errors.set_failsafe(False)

    @Slot(str)
    def on_error(self, text: str) -> None:
        if self._from_current_worker():
            self._error_label.setText(text)
            self.event_log.add(f"Bağlantı hatası: {text}")

    @Slot(dict)
    def on_counters(self, counters: dict) -> None:
        if self._from_current_worker():
            self.state.on_counters(counters)

    @Slot(dict)
    def _on_thresholds(self, values: dict[str, Threshold]) -> None:
        for name, threshold in values.items():
            self.plots.set_threshold(name, threshold.low, threshold.high)
        self._save_settings()

    # --- Ayar dosyası (ESK-07) ------------------------------------------------------------------
    def _load_settings(self) -> None:
        """Kayıtlı eşikleri ve kuralları kutulara yazıp panellerin Uygula'sından geçirir
        (geçersiz değer panelde reddedilir, hata görünür)."""
        if self.settings_path is not None:
            loaded, error = load_settings(self.settings_path)
            if error:
                self.event_log.add(error)
            elif loaded is not None:
                alarms, rules = loaded
                for name, threshold in alarms.items():
                    if name in SENSORS:
                        self.thresholds.set_texts(name, _box_text(threshold.low), _box_text(threshold.high))
                for kind, (on, off) in rules.items():
                    if kind in self.auto_rules.values():
                        self.auto_rules.set_texts(kind, _box_text(on), _box_text(off))
                self.thresholds.apply()
                self.auto_rules.apply()
                self.event_log.add(f"Ayarlar yüklendi: {self.settings_path.name}")
        self._settings_ready = True

    def _save_settings(self) -> None:
        if self.settings_path is None or not self._settings_ready:
            return
        try:
            save_settings(self.settings_path, self.thresholds.values(), self.auto_rules.values())
        except OSError as exc:
            self.event_log.add(f"Ayarlar kaydedilemedi: {exc}")

    # --- Veri kaydı (KAY-01) --------------------------------------------------------------------
    def start_recording(self, path: str | Path) -> bool:
        """Gelen veriyi CSV'ye kaydetmeye başlar (süren kayıt varsa önce biter)."""
        self.stop_recording()
        try:
            self.recorder = DataRecorder(path)
        except OSError as exc:
            self.event_log.add(f"Veri kaydı başlatılamadı: {exc}")
            return False
        self._recorder_flushed_at = float("-inf")
        self.record_button.setText("Kaydı durdur (0 satır)")
        self.event_log.add(f"Veri kaydı başladı: {path}")
        return True

    def stop_recording(self) -> None:
        recorder, self.recorder = self.recorder, None
        self.record_button.setText(RECORD_TEXT)
        if recorder is None:
            return
        try:
            recorder.close()
        except OSError as exc:
            self.event_log.add(f"Veri kaydı yazılamadı: {exc}")
            return
        self.event_log.add(f"Veri kaydı bitti: {recorder.count} satır ({recorder.path.name})")

    def _flush_recording(self, now: float) -> None:
        """Toplu yazım: en sık RECORD_FLUSH_S'de bir (mesaj başına disk işlemi yok)."""
        if self.recorder is None or now - self._recorder_flushed_at < RECORD_FLUSH_S:
            return
        self._recorder_flushed_at = now
        try:
            self.recorder.flush()
        except OSError as exc:
            self.event_log.add(f"Veri kaydı yazılamadı, kayıt durdu: {exc}")
            self.recorder.abort()                        # dosya açık kalmasın
            self.recorder = None
            self.record_button.setText(RECORD_TEXT)
            return
        self.record_button.setText(f"Kaydı durdur ({self.recorder.count} satır)")

    @Slot()
    def _toggle_recording(self) -> None:
        if self.recorder is not None:
            self.stop_recording()
            return
        name = f"veri-{datetime.now():%Y%m%d-%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Veriyi kaydet", name, "CSV (*.csv)")
        if path:
            self.start_recording(path)

    # --- Olay listesi (HAT-03) ------------------------------------------------------------------
    def _log_data_gap(self, stale: bool) -> None:
        """Bağlıyken veri kesilince ve yeniden gelince bir kez yazar."""
        if stale and not self._gap_logged and self._status == CONNECTED:
            self._gap_logged = True
            self.event_log.add(f"Veri gelmiyor ({STALE_S:g} sn'dir geçerli mesaj yok)")
        elif not stale and self._gap_logged:
            self._gap_logged = False
            self.event_log.add("Veri yeniden geliyor")

    def _log_counts(self, now: float) -> None:
        """Bozuk/kayıp mesaj artışlarını en sık COUNT_LOG_S'de bir, toplu satırla yazar."""
        if now - self._counts_logged_at < COUNT_LOG_S:
            return
        counters = self.state.counters
        logged = False
        for key, label in COUNT_LOG_TEXT.items():
            total = counters.get(key, 0)
            if total > self._logged_counts[key]:
                self.event_log.add(f"{label}: +{total - self._logged_counts[key]} (toplam {total})")
                logged = True
            self._logged_counts[key] = total
        if logged:
            self._counts_logged_at = now

    # --- Ekran yenileme (zamanlayıcı) -----------------------------------------------------------
    @Slot()
    def refresh(self, now: float | None = None) -> None:
        """Grafikleri, göstergeleri, alarmları, hataları ve onay zaman aşımlarını bir kerede günceller."""
        now = time.perf_counter() if now is None else now
        self.plots.update_from(self.state.window(WINDOW_S, now=now), now)
        self._measure_data_age(now)
        last = self.state.last
        if last is not None:
            stale = self.state.last_arrival is None or now - self.state.last_arrival > STALE_S
            self._log_data_gap(stale)
            self._refresh_sensors(last, stale, now)
            self.actuators.set_state(last.led, last.fan, last.mode)
            self.commands.set_mode(last.mode)
            busy = {p.name for p in self.tracker.pending()}
            self.commands.sync_actual(last.led, last.fan, busy, now)
            if self._status == CONNECTED and not stale:
                self._update_indicators(last.mode)
        for result in self.tracker.expire(now):
            self._show_command_result(result)
        if self._ldr_active:
            self._ldr_send(self.led_ldr.tick(now))
        self.errors.set_counters(self.state.counters, self.tracker.unacked)
        self._log_counts(now)
        self._flush_recording(now)
        self.frames.tick(now)
        if now - self._measure_text_at >= MEASURE_TEXT_S:
            self._measure_text_at = now
            self._refresh_measure_texts(now)
        self.redrawn.emit(now)

    # --- Ölçümler (OLC-01..04) ------------------------------------------------------------------
    @Slot()
    # --- LED → LDR fiziksel gecikme (Faz 9A M4; G63 / OLC-06) ---------------------------------
    def start_led_ldr_measurement(self, trials: int = LDR_TRIALS, now: float | None = None) -> None:
        """Veri hızı 100 Hz'e alınır, LED 20 kez yakılır; bitince seçili hıza dönülür."""
        if self._ldr_active:
            return
        if self._status != CONNECTED or self._worker is None:
            self.measure_panel.set_text("led_ldr", NOT_CONNECTED_MEASURE)
            return
        last = self.state.last
        if last is None or last.mode != MODE_MANUAL:
            self.measure_panel.set_text("led_ldr", LDR_NEEDS_MANUAL)
            return
        now = time.perf_counter() if now is None else now
        self.led_ldr = LedLdrMeter(trials=trials)
        self._ldr_active = True
        self.measure_panel.set_ldr_measuring(True)
        self.measure_panel.set_text("led_ldr", "ölçülüyor… (LDR LED'e bakıyor olmalı)")
        self.event_log.add("LED → LDR ölçümü başladı")
        self.send_command("RATE", LDR_RATE_HZ, quiet=True)
        self._ldr_send(self.led_ldr.start(now))

    def _ldr_send(self, commands: list[tuple]) -> None:
        for name, *values in commands:
            t_sent = self._ldr_clock()                      # yazmadan hemen önce (veri gelişiyle aynı saat)
            self.send_command(name, *values, quiet=True)
            if values == [255]:
                self.led_ldr.led_on_sent(t_sent)
        if self._ldr_active and self.led_ldr.done:
            self._finish_led_ldr()

    def _finish_led_ldr(self) -> None:
        self._ldr_active = False
        meter = self.led_ldr
        if self._status == CONNECTED:
            self.send_command("RATE", self.commands.selected_rate(), quiet=True)   # seçili hıza dön
        self.measure_panel.set_ldr_measuring(False)
        self.measure_panel.set_text("led_ldr", meter.result_text())
        self.event_log.add(f"LED → LDR ölçümü {'bitti' if meter.ok else 'durdu'}: {meter.result_text()}")

    def start_ping_measurement(self) -> None:
        """ping_count kadar ping gönderip gidiş-dönüş süresini ölçer; bitince panele yazar."""
        worker = self._worker
        if worker is None or self._status != CONNECTED:
            self.measure_panel.set_text("rtt", NOT_CONNECTED_MEASURE)
            return
        meter = PingMeter(worker.send_ping, count=self.ping_count)
        worker.ping_reply.connect(meter.on_reply)
        meter.finished.connect(self._on_ping_finished)
        self.ping_meter = meter
        self._ping_worker = worker
        self.measure_panel.set_measuring(True)
        self.measure_panel.set_text("rtt", "ölçülüyor…")
        meter.start()

    @Slot()
    def _on_ping_finished(self) -> None:
        self._end_ping_measurement(interrupted=False)

    def _end_ping_measurement(self, interrupted: bool) -> None:
        """Süren ölçümü bitirir: ölçeri durdurur, okuyucudan ayırır, sonucu panele yazar."""
        meter, worker = self.ping_meter, self._ping_worker
        if meter is None or worker is None:
            return                                       # süren ölçüm yok
        self._ping_worker = None
        meter.stop()
        worker.ping_reply.disconnect(meter.on_reply)
        self.measure_panel.set_measuring(False)
        text = _stats_text(meter.rtts_ms)
        if meter.lost:
            text += f" · kayıp {meter.lost}"
        if interrupted:
            text = f"ölçüm yarıda kesildi · {text}"
        self.measure_panel.set_text("rtt", text)

    def _refresh_measure_texts(self, now: float) -> None:
        intervals = summarize(self.frames.intervals.values())
        screen = f"{self.frames.fps(now):.0f} FPS"
        if intervals is not None:
            screen += f" · tur arası ortanca {intervals.median:.0f} ms, %95 {intervals.p95:.0f} ms"
        self.measure_panel.set_text("screen", screen)
        lag = summarize(self.loop_lag.log.values())
        if lag is not None:
            self.measure_panel.set_text(
                "loop", f"gecikme ortanca {lag.median:.1f} ms · en çok {lag.max:.1f} ms (son 60 sn)")
        self.measure_panel.set_text("command", _stats_text(self.command_latency.values()))
        ages = summarize(self.data_age.values())
        if ages is None:
            self.measure_panel.set_text("age", CLOCK_WAIT_TEXT if self._status == CONNECTED else "—")
        else:
            self.measure_panel.set_text(
                "age", f"ortanca {ages.median:.1f} ms · %95 {ages.p95:.1f} ms "
                       f"(± {self._age_uncertainty_ms:.1f} ms, saat farkı ping ile; son 60 sn)")
        rate = self.data_rate.rate(now)
        self.measure_panel.set_text(
            "rate", f"{rate:.1f} Hz (seçilen {self.commands.selected_rate()})".replace(".", ","))
        self.measure_panel.set_histogram(*histogram(self.frames.intervals.values(), bins=HIST_BINS))

    def save_measurements(self, path, extra: dict[str, str] | None = None,
                          extra_series: dict[str, list[tuple[float, float]]] | None = None) -> None:
        """Ölçüm dizilerini ve koşulları CSV'ye yazar (OLC-04)."""
        simulated = self._url.startswith(SIMULATED_PREFIXES)
        conditions = {
            "tarih": datetime.now().isoformat(timespec="seconds"),
            "port": self._url,
            "okuyucu": self.reader_mode,
            "slow_reader_ms": str(self.reader_options.get("slow_reader_ms", 0)),
            "not": NOTE_SIMULATED if simulated else NOTE_REAL,
            "ping_yontemi": PING_METHOD,
            **(extra or {}),
        }
        series = {
            "rtt_ms": self.ping_meter.samples if self.ping_meter is not None else [],
            "komut_ms": self.command_latency.items(),
            "cizim_arasi_ms": self.frames.intervals.items(),
            "olay_dongusu_ms": self.loop_lag.log.items(),
            "veri_yasi_ms": self.data_age.items(),
            "led_ldr_ms": self.led_ldr.items() if self.led_ldr is not None else [],
        }
        series.update(extra_series or {})
        write_csv(path, series, conditions)

    @Slot()
    def _ask_save_measurements(self) -> None:
        name = f"olcum-{datetime.now():%Y%m%d-%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Ölçümleri kaydet", name, "CSV (*.csv)")
        if path:
            self.save_measurements(path)
            self.event_log.add(f"Ölçümler kaydedildi: {path}")

    def _refresh_sensors(self, last: DataMsg, stale: bool, now: float) -> None:
        errors = {"temp": last.temp_error, "light": last.light_error, "dist": last.dist_error}
        thresholds = self.thresholds.values()
        blink_on = int(now / BLINK_S) % 2 == 0
        for name, gauge in self.gauges.items():
            value = getattr(last, name)
            error = errors[name] or stale
            gauge.set_value(value, error)
            if stale and self._status == CLOSED:      # elle kapatıldı: hata değil
                self.errors.set_sensor(name, NOT_CONNECTED_TEXT, False, neutral=True)
            elif stale:
                self.errors.set_sensor(name, "HATA: veri gelmiyor", True)
            else:
                self.errors.set_sensor(name, "HATA: ölçülemiyor" if errors[name] else "sağlam", errors[name])
            threshold = thresholds[name]
            alarm = self.alarm_tracker.update(name, None if stale else value, threshold, now)
            self._log_alarm_change(name, alarm, value, now)
            self._show_alarm(name, alarm, blink_on)

    def _show_alarm(self, name: str, alarm: AlarmState, blink_on: bool) -> None:
        gauge = self.gauges[name]
        if alarm.is_alarm:
            threshold = self.thresholds.values()[name]
            limit = threshold.high if alarm is AlarmState.HIGH else threshold.low
            # Eşik silinince alarm süre koşulu (0,5 sn) dolana kadar sürer; o arada sınır yazılmaz.
            text = ALARM_TEXT[alarm] if limit is None else \
                f"{ALARM_TEXT[alarm]} ({limit:g} {SENSORS[name].unit})"
            gauge.set_alarm(text, blink_on, self.alarm_tracker.acknowledged(name))
        else:
            gauge.set_alarm(None)

    def _update_indicators(self, mode: str) -> None:
        """Karttaki RGB rengi ve buzzer: yalnız değişince komut gider (Faz 9A M3)."""
        alarms = {n for n in self.gauges if self.alarm_tracker.state(n).is_alarm}
        acked = {n for n in alarms if self.alarm_tracker.acknowledged(n)}
        for name, *values in self.indicators.changes(alarms, acked, mode, self.commands.sound_enabled()):
            if self.send_command(name, *values, quiet=True) is None:
                self.indicators.on_result(name, False, None)    # gidemedi: sonraki turda yeniden

    def acknowledge_alarm(self, name: str) -> None:
        """"Alarmı onayla" (G60 / ESK-06): uyarı sessize alınır, işaret normale dönene kadar kalır."""
        if self.alarm_tracker.acknowledge(name):
            self.event_log.add(f"Alarm onaylandı: {SENSORS[name].label}")
            self._show_alarm(name, self._alarms[name], True)

    def alarm_acknowledged(self, name: str) -> bool:
        return self.alarm_tracker.acknowledged(name)

    def _log_alarm_change(self, name: str, alarm: AlarmState, value, now: float) -> None:
        """Alarm geçişlerini olay listesine yazar.

        "Veri yok" geçmişi değiştirmez: geçişler bilinen son değere (NORMAL/LOW/HIGH) göre
        izlenir. HIGH → veri yok → HIGH aynı alarmdır; HIGH → veri yok → NORMAL alarmı bitirir.
        """
        self._alarms[name] = alarm
        if alarm is AlarmState.NO_DATA:
            return
        previous = self._known[name]
        self._known[name] = alarm
        if alarm == previous:
            return
        info = SENSORS[name]
        if alarm.is_alarm:
            self._alarm_since[name] = now
            self.event_log.add(f"ALARM: {info.label} {ALARM_LOG[alarm]}: "
                               f"{value:.{GAUGE_DECIMALS[name]}f} {info.unit}")
        elif previous.is_alarm:
            self._alarm_since[name] = None
            self.event_log.add(f"{info.label} normale döndü")

    # --- Test ve ölçüm yardımcıları -------------------------------------------------------------
    def status_text(self) -> str:
        return self._status_label.text()

    def status_color(self) -> str:
        return self._status_color

    def error_text(self) -> str:
        return self._error_label.text()

    def alarm_state(self, name: str) -> AlarmState:
        return self._alarms[name]

    def alarm_started_at(self, name: str) -> float | None:
        """Süren alarmın ekranda ilk göründüğü an (perf_counter; ESK-03 ölçümü)."""
        return self._alarm_since[name]
