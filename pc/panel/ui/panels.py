"""Ana pencerenin panelleri (G15, G23, G24, G25, G26, G31, G38).

Bağlantı (BAG-01), sensör göstergeleri ve alarm görünümü (GOS-01, ESK-03), eyleyici durumu
(GOS-04), alarm eşikleri (ESK-01, ESK-02), otomatik kural (ESK-05), komutlar (KMT-01,
KMT-03, KMT-04), hatalar ve olay listesi (HAT-01, HAT-02), ölçümler (OLC-04).
"""
from __future__ import annotations

import time

import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from panel.alarms import SENSORS, Threshold, parse_threshold
from panel.commands import RULE_DEFAULTS, parse_rule
from panel.connection import list_ports
from panel.protocol import MODE_AUTO, MODE_MANUAL, PWM_MAX

FAKE_URL = "socket://127.0.0.1:7777"       # sahte Arduino
VIRTUAL_URL = "socket://127.0.0.1:7778"    # sanal Arduino (avr8js)
NO_VALUE = "—"                              # ölçülemedi (0 değil)
MODE_TEXT = {MODE_MANUAL: "Manuel", MODE_AUTO: "Otomatik"}
ARDUINO_HINTS = ("CH340", "ARDUINO", "USB")   # port açıklamasında geçerse varsayılan seçilir
RATE_CHOICES = [10, 20, 50, 100]              # KMT-05 / OLC-08 ölçüm serisi
DEFAULT_RATE_HZ = 20                         # Arduino açılışta (protokol bölüm 6)
SLIDER_HOLD_S = 0.5                         # gönderimden sonra kaydırıcı bu kadar gerçek duruma eşitlenmez
DRAG_INTERVAL_S = 0.1                       # sürüklerken en çok 10 komut/sn (Faz 9A M5)

GAUGE_STYLE = ("QFrame#gauge {{ border: 2px solid {color}; border-radius: 8px; background: {bg}; }}")
GAUGE_OK_COLOR = "#cccccc"
GAUGE_ERROR_COLOR = "#d9534f"
GAUGE_BG = "white"
GAUGE_ALARM_BG = "#f8d7da"
ALARM_LABEL_STYLE = "QLabel { color: #b02a37; font-weight: bold; }"
VALUE_FONT_PT = 26

OK_COLOR = "#28a745"
ERROR_COLOR = "#d9534f"
NEUTRAL_COLOR = "#555555"
EVENT_LOG_MAX = 200                         # olay listesinde tutulan en çok satır

# Arduino olay kodlarının ekrandaki karşılığı (protokol 5.1 $E)
EVENT_TEXTS = {
    10: "Sıcaklık sensörü okunamıyor",
    11: "Işık sensörü kopuk görünüyor",
    12: "Mesafe sensörü cevap vermiyor",
    19: "Hatalı sensör düzeldi",
    20: "Arduino güvenli duruma geçti: bilgisayardan 3 sn mesaj gelmedi",
    21: "Arduino güvenli durumdan çıktı (LED ve fan kapalı kalır)",
}


class ConnectionPanel(QWidget):
    """Port seçimi (düzenlenebilir: COM3, socket://…), Yenile, Bağlan, Kes."""

    connect_requested = Signal(str)
    disconnect_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.port_box = QComboBox()
        self.port_box.setEditable(True)
        self.port_box.setMinimumWidth(260)
        self.refresh_button = QPushButton("Yenile")
        self.connect_button = QPushButton("Bağlan")
        self.disconnect_button = QPushButton("Kes")
        self.disconnect_button.setEnabled(False)
        layout = QHBoxLayout(self)
        layout.addWidget(QLabel("Port:"))
        layout.addWidget(self.port_box, 1)
        for button in (self.refresh_button, self.connect_button, self.disconnect_button):
            layout.addWidget(button)
        self.refresh_button.clicked.connect(self.refresh_ports)
        self.connect_button.clicked.connect(
            lambda: self.connect_requested.emit(self.port_box.currentText().strip()))
        self.disconnect_button.clicked.connect(self.disconnect_requested.emit)
        self.refresh_ports()

    def refresh_ports(self) -> None:
        """Bilgisayardaki seri portlar + sahte ve sanal Arduino adresleri."""
        current = self.port_box.currentText()
        self.port_box.clear()
        for device, description in list_ports():
            self.port_box.addItem(device)
            self.port_box.setItemData(self.port_box.count() - 1, description,
                                      Qt.ItemDataRole.ToolTipRole)
        self.port_box.addItem(FAKE_URL)
        self.port_box.addItem(VIRTUAL_URL)
        self.set_port(current or self._default_port())

    def _default_port(self) -> str:
        """Arduino'ya benzeyen ilk port (CH340 / Arduino / USB); yoksa sahte Arduino."""
        for i in range(self.port_box.count()):
            tip = str(self.port_box.itemData(i, Qt.ItemDataRole.ToolTipRole) or "")
            if any(word in tip.upper() for word in ARDUINO_HINTS):
                return self.port_box.itemText(i)
        return FAKE_URL

    def port_items(self) -> list[str]:
        return [self.port_box.itemText(i) for i in range(self.port_box.count())]

    def set_port(self, url: str) -> None:
        self.port_box.setCurrentText(url)

    def set_connected(self, active: bool) -> None:
        """Bir bağlantı (ya da deneme) sürüyorsa Bağlan kapalı, Kes açık."""
        self.connect_button.setEnabled(not active)
        self.port_box.setEnabled(not active)
        self.refresh_button.setEnabled(not active)
        self.disconnect_button.setEnabled(active)


class SensorGauge(QFrame):
    """Büyük sayısal gösterge: başlık, değer + birim; hatada kırmızı çerçeve, alarmda
    kırmızımsı zemin, yanıp sönen uyarı yazısı ve "Alarmı onayla" düğmesi (G60 / ESK-06)."""

    ack_requested = Signal()

    def __init__(self, title: str, unit: str, decimals: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gauge")
        self.unit = unit
        self.decimals = decimals
        self._error = False
        self._alarm = False
        self._title = QLabel(title)
        self._value = QLabel(NO_VALUE)
        font = self._value.font()
        font.setPointSize(VALUE_FONT_PT)
        font.setBold(True)
        self._value.setFont(font)
        self._alarm_label = QLabel("")
        self._alarm_label.setStyleSheet(ALARM_LABEL_STYLE)
        self._alarm_text = ""
        self.ack_button = QPushButton("Alarmı onayla")
        self.ack_button.setToolTip("Uyarıyı sessize alır; değer normale dönene kadar işaret kalır")
        self.ack_button.setVisible(False)
        self.ack_button.clicked.connect(self.ack_requested)
        layout = QVBoxLayout(self)
        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._alarm_label)
        layout.addWidget(self.ack_button)
        self._apply_style()

    def set_alarm(self, text: str | None, visible: bool = True, acknowledged: bool = False) -> None:
        """Alarm yazısı (None = alarm yok); visible yanıp sönme evresi. Onaylanmış alarmın
        yazısı yanıp sönmez, sonuna "onaylandı" eklenir; onay düğmesi gizlenir."""
        alarm = text is not None
        if alarm and acknowledged:
            text, visible = f"{text} · onaylandı", True
        self._alarm_text = text or ""
        self._alarm_label.setText(self._alarm_text if alarm and visible else "")
        show_ack = alarm and not acknowledged
        if show_ack != self.ack_button.isVisibleTo(self):
            self.ack_button.setVisible(show_ack)
        if alarm != self._alarm:
            self._alarm = alarm
            self._apply_style()

    def ack_button_visible(self) -> bool:
        return self.ack_button.isVisibleTo(self)

    def in_alarm(self) -> bool:
        return self._alarm

    def alarm_text(self) -> str:
        return self._alarm_text

    def alarm_visible(self) -> bool:
        return self._alarm_label.text() != ""

    def set_value(self, value: float | int | None, error: bool) -> None:
        """Değeri yazar; None ise "—" (0 değil)."""
        if value is None:
            self._value.setText(NO_VALUE)
        else:
            self._value.setText(f"{value:.{self.decimals}f} {self.unit}")
        if error != self._error:
            self._error = error
            self._apply_style()

    def value_text(self) -> str:
        return self._value.text()

    def has_error(self) -> bool:
        return self._error

    def _apply_style(self) -> None:
        color = GAUGE_ERROR_COLOR if self._error or self._alarm else GAUGE_OK_COLOR
        bg = GAUGE_ALARM_BG if self._alarm else GAUGE_BG
        self.setStyleSheet(GAUGE_STYLE.format(color=color, bg=bg))


class ActuatorPanel(QFrame):
    """LED, fan ve mod: yalnız Arduino'nun $D ile bildirdiği gerçek durum (GOS-04)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._led = QLabel(NO_VALUE)
        self._fan = QLabel(NO_VALUE)
        self._mode = QLabel(NO_VALUE)
        layout = QGridLayout(self)
        layout.addWidget(QLabel("<b>Eyleyiciler (Arduino'dan)</b>"), 0, 0, 1, 2)
        for row, (name, label) in enumerate((("LED", self._led), ("Fan", self._fan),
                                             ("Mod", self._mode)), start=1):
            layout.addWidget(QLabel(name), row, 0)
            layout.addWidget(label, row, 1)

    def set_state(self, led: int, fan: int, mode: str) -> None:
        self._led.setText(f"{led} / {PWM_MAX}")
        self._fan.setText(f"{fan} / {PWM_MAX}")
        self._mode.setText(MODE_TEXT.get(mode, mode))

    def led_text(self) -> str:
        return self._led.text()

    def fan_text(self) -> str:
        return self._fan.text()

    def mode_text(self) -> str:
        return self._mode.text()


def _title(text: str) -> QLabel:
    return QLabel(f"<b>{text}</b>")


class ThresholdPanel(QFrame):
    """Ekran alarm eşikleri: her sensör için alt/üst kutu + Uygula (ESK-01, ESK-02).

    Bu eşikler yalnız bilgisayarda kullanılır; Arduino'nun otomatik kuralı (THR) ayrıdır.
    Geçersiz girilen sensörün eşiği değişmez, diğerleri uygulanır.
    """

    changed = Signal(dict)       # {sensör: Threshold}

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._values: dict[str, Threshold] = {name: Threshold() for name in SENSORS}
        self._inputs: dict[str, tuple[QLineEdit, QLineEdit]] = {}
        layout = QGridLayout(self)
        layout.addWidget(_title("Alarm eşikleri (yalnız ekran)"), 0, 0, 1, 4)
        layout.addWidget(QLabel("Alt"), 1, 1)
        layout.addWidget(QLabel("Üst"), 1, 2)
        for row, (name, info) in enumerate(SENSORS.items(), start=2):
            low, high = QLineEdit(), QLineEdit()
            for box in (low, high):
                box.setPlaceholderText("yok")
                box.setMaximumWidth(70)
                box.returnPressed.connect(self.apply)
            self._inputs[name] = (low, high)
            layout.addWidget(QLabel(info.label), row, 0)
            layout.addWidget(low, row, 1)
            layout.addWidget(high, row, 2)
            layout.addWidget(QLabel(info.unit), row, 3)
        self.apply_button = QPushButton("Uygula")
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button, len(SENSORS) + 2, 0, 1, 4)
        self._error = QLabel("")
        self._error.setWordWrap(True)
        self._error.setStyleSheet(f"QLabel {{ color: {ERROR_COLOR}; }}")
        layout.addWidget(self._error, len(SENSORS) + 3, 0, 1, 4)

    def set_texts(self, sensor: str, low: str, high: str) -> None:
        low_box, high_box = self._inputs[sensor]
        low_box.setText(low)
        high_box.setText(high)

    def apply(self) -> None:
        """Kutuları doğrular; geçerli olanları uygular, hataları gösterir."""
        errors: list[str] = []
        for name, (low_box, high_box) in self._inputs.items():
            threshold, problems = parse_threshold(name, low_box.text(), high_box.text())
            if threshold is None:
                errors.extend(problems)
            else:
                self._values[name] = threshold
        self._error.setText("\n".join(errors))
        self.changed.emit(self.values())

    def values(self) -> dict[str, Threshold]:
        return dict(self._values)

    def error_text(self) -> str:
        return self._error.text()


RULE_ROWS = (("T", "Fan (sıcaklık)", "°C"), ("L", "LED (ışık)", "%"))


def _rule_text(value: float | int) -> str:
    return f"{value:.1f}" if isinstance(value, float) else str(value)


class AutoRulePanel(QFrame):
    """Arduino'nun otomatik kuralı (THR): açma/kapama değerleri + Uygula (KMT-04, ESK-05).

    Ekran alarm eşiklerinden ayrıdır; bu değerler Arduino'ya gider (bağlanınca ve Uygula'da).
    Geçersiz girilen kuralın değeri değişmez, diğeri uygulanır.
    """

    # Yalnız geçerli uygulanan kurallar: {"T": (açma, kapama), ...}. Tür object: Signal(dict)
    # Qt sözlüğüne çevirip anahtarları sıralar (gönderim sırası T, L kalsın).
    changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._values: dict[str, tuple] = dict(RULE_DEFAULTS)
        self._inputs: dict[str, tuple[QLineEdit, QLineEdit]] = {}
        layout = QGridLayout(self)
        layout.addWidget(_title("Otomatik kural (Arduino uygular)"), 0, 0, 1, 4)
        layout.addWidget(QLabel("Açma"), 1, 1)
        layout.addWidget(QLabel("Kapama"), 1, 2)
        for row, (kind, label, unit) in enumerate(RULE_ROWS, start=2):
            on, off = QLineEdit(), QLineEdit()
            for box, value in zip((on, off), self._values[kind]):
                box.setText(_rule_text(value))
                box.setMaximumWidth(70)
                box.returnPressed.connect(self.apply)
            self._inputs[kind] = (on, off)
            layout.addWidget(QLabel(label), row, 0)
            layout.addWidget(on, row, 1)
            layout.addWidget(off, row, 2)
            layout.addWidget(QLabel(unit), row, 3)
        self.apply_button = QPushButton("Uygula")
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button, len(RULE_ROWS) + 2, 0, 1, 4)
        self._error = QLabel("")
        self._error.setWordWrap(True)
        self._error.setStyleSheet(f"QLabel {{ color: {ERROR_COLOR}; }}")
        layout.addWidget(self._error, len(RULE_ROWS) + 3, 0, 1, 4)

    def set_texts(self, kind: str, on: str, off: str) -> None:
        on_box, off_box = self._inputs[kind]
        on_box.setText(on)
        off_box.setText(off)

    def apply(self) -> None:
        """Kutuları doğrular; geçerli olanları uygular (ve yayar), hataları gösterir."""
        errors: list[str] = []
        applied: dict[str, tuple] = {}
        for kind, (on_box, off_box) in self._inputs.items():
            values, problems = parse_rule(kind, on_box.text(), off_box.text())
            if values is None:
                errors.extend(problems)
            else:
                self._values[kind] = applied[kind] = values
        self._error.setText("\n".join(errors))
        if applied:
            self.changed.emit(applied)

    def values(self) -> dict[str, tuple]:
        return dict(self._values)

    def error_text(self) -> str:
        return self._error.text()


class CommandPanel(QFrame):
    """LED ve fan: Kapat / Aç düğmesi + kaydırıcı; mod: Manuel / Otomatik (KMT-01, KMT-04).

    Kaydırıcı sürüklenirken canlı komut gider, en çok DRAG_INTERVAL_S'de bir (ilk değer hemen,
    araya düşen son değer süre dolunca); bırakınca son değer kesin gider. Klavyeyle değişince bir kez.
    Kullanıcı dokunmuyorken kaydırıcı Arduino'nun bildirdiği gerçek değeri gösterir (sync_actual).
    Son komutun sonucu (uygulandı / uygulanmadı / onay yok) altta görünür (KMT-03).
    """

    command_requested = Signal(str, tuple)      # komut adı, değerler

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QGridLayout(self)
        self._hold_until = {"LED": 0.0, "FAN": 0.0}   # bu ana kadar gerçek duruma eşitleme yok
        self._actual = {"LED": 0, "FAN": 0}            # Arduino'nun bildirdiği son değer
        self._clock = time.perf_counter                # testler sahte saat koyar
        self._drag_sent_at = {"LED": float("-inf"), "FAN": float("-inf")}
        self._drag_pending: dict[str, int | None] = {"LED": None, "FAN": None}
        self._drag_timers: dict[str, QTimer] = {}
        layout.addWidget(_title("Komutlar"), 0, 0, 1, 4)
        self.led_off_button, self.led_on_button, self.led_slider, self._led_value = \
            self._actuator_row(layout, 1, "LED", "LED")
        self.fan_off_button, self.fan_on_button, self.fan_slider, self._fan_value = \
            self._actuator_row(layout, 2, "Fan", "FAN")
        self.manual_button = QPushButton("Manuel")
        self.auto_button = QPushButton("Otomatik")
        self.manual_button.clicked.connect(lambda: self._emit("MODE", MODE_MANUAL))
        self.auto_button.clicked.connect(lambda: self._emit("MODE", MODE_AUTO))
        for button in (self.manual_button, self.auto_button):
            button.setCheckable(True)          # basılı görünen: Arduino'nun bildirdiği mod
        self._manual_widgets = (self.led_off_button, self.led_on_button, self.led_slider,
                                self.fan_off_button, self.fan_on_button, self.fan_slider)
        self.set_mode(MODE_MANUAL)             # Arduino manuel modda açılır (protokol bölüm 7)
        layout.addWidget(QLabel("Mod"), 3, 0)
        layout.addWidget(self.manual_button, 3, 1)
        layout.addWidget(self.auto_button, 3, 2, 1, 2)
        # Veri hızı (KMT-05): seçim RATE komutu olur; pencere bağlı değilse saklar, bağlanınca yollar
        self.rate_combo = QComboBox()
        for rate in RATE_CHOICES:
            self.rate_combo.addItem(f"{rate} Hz", rate)
        self.rate_combo.setCurrentIndex(RATE_CHOICES.index(DEFAULT_RATE_HZ))
        self.rate_combo.currentIndexChanged.connect(lambda _i: self._emit("RATE", self.selected_rate()))
        layout.addWidget(QLabel("Veri hızı"), 4, 0)
        layout.addWidget(self.rate_combo, 4, 1, 1, 3)
        # Faz 9A M3: alarmda karttaki buzzer öter; açılışta kapalı (demoda sürpriz ötme olmasın)
        self.sound_checkbox = QCheckBox("Alarmda buzzer öttür")
        self.sound_checkbox.setChecked(False)
        layout.addWidget(QLabel("Ses"), 5, 0)
        layout.addWidget(self.sound_checkbox, 5, 1, 1, 3)
        self._result = QLabel("")
        self._result.setWordWrap(True)
        self._result_ok: bool | None = None
        layout.addWidget(self._result, 6, 0, 1, 4)

    def sound_enabled(self) -> bool:
        return self.sound_checkbox.isChecked()

    def rate_choices(self) -> list[int]:
        return [self.rate_combo.itemData(i) for i in range(self.rate_combo.count())]

    def selected_rate(self) -> int:
        return self.rate_combo.currentData()

    def choose_rate(self, rate: int) -> None:
        """Listeden seçer (kullanıcının seçmesiyle aynı: RATE isteği doğar)."""
        self.rate_combo.setCurrentIndex(RATE_CHOICES.index(rate))

    def _actuator_row(self, layout: QGridLayout, row: int, label: str, command: str):
        off_button, on_button = QPushButton("Kapat"), QPushButton("Aç")
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, PWM_MAX)
        value = QLabel("0")
        value.setMinimumWidth(28)
        off_button.clicked.connect(lambda: self._set_level(command, slider, 0))
        on_button.clicked.connect(lambda: self._set_level(command, slider, PWM_MAX))
        slider.valueChanged.connect(lambda v: value.setText(str(v)))
        slider.valueChanged.connect(lambda v: self._on_slider_value(command, slider, v))
        slider.sliderReleased.connect(lambda: self._on_slider_released(command, slider))
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._flush_drag(command, slider))
        self._drag_timers[command] = timer
        layout.addWidget(QLabel(label), row, 0)
        buttons = QHBoxLayout()
        buttons.addWidget(off_button)
        buttons.addWidget(on_button)
        layout.addLayout(buttons, row, 1)
        layout.addWidget(slider, row, 2)
        layout.addWidget(value, row, 3)
        return off_button, on_button, slider, value

    def _on_slider_value(self, command: str, slider: QSlider, value: int) -> None:
        if not slider.isSliderDown():
            self._emit(command, value)          # klavye / tıklama: bir kez
            return
        wait = self._drag_sent_at[command] + DRAG_INTERVAL_S - self._clock()
        if wait <= 0:
            self._send_drag(command, value)
            return
        self._drag_pending[command] = value     # süre dolunca en son değer gider
        timer = self._drag_timers[command]
        if not timer.isActive():
            timer.start(max(1, round(wait * 1000)))

    def _flush_drag(self, command: str, slider: QSlider) -> None:
        value = self._drag_pending[command]
        if value is not None and slider.isSliderDown():
            self._send_drag(command, value)

    def _send_drag(self, command: str, value: int) -> None:
        self._drag_pending[command] = None
        self._drag_sent_at[command] = self._clock()
        self._emit(command, value)

    def _on_slider_released(self, command: str, slider: QSlider) -> None:
        self._drag_timers[command].stop()
        self._drag_pending[command] = None
        self._drag_sent_at[command] = float("-inf")
        self._emit(command, slider.value())     # son değer kesin gider

    def _set_level(self, command: str, slider: QSlider, level: int) -> None:
        """Aç/Kapat: kaydırıcıyı sessizce taşır, komutu bir kez gönderir."""
        slider.blockSignals(True)
        slider.setValue(level)
        slider.blockSignals(False)
        (self._led_value if command == "LED" else self._fan_value).setText(str(level))
        self._emit(command, level)

    def _emit(self, name: str, *values) -> None:
        if name in self._hold_until:
            self._hold_until[name] = time.perf_counter() + SLIDER_HOLD_S
        self.command_requested.emit(name, tuple(values))

    def sync_actual(self, led: int, fan: int, busy: set[str], now: float) -> None:
        """Kaydırıcıları Arduino'nun bildirdiği gerçek duruma eşitler (komut göndermeden).

        Atlanır: kaydırıcı sürükleniyorsa, o eyleyicinin onayı beklenen komutu varsa (busy)
        ya da son gönderimden beri SLIDER_HOLD_S geçmediyse (onaydan sonra gelen veri henüz
        eski değeri taşıyabilir; kaydırıcı geri zıplamasın).
        """
        for name, level in (("LED", led), ("FAN", fan)):
            self._actual[name] = level
            slider = self.led_slider if name == "LED" else self.fan_slider
            if slider.isSliderDown() or name in busy or now < self._hold_until[name]:
                continue
            self._show_level(name, level)

    def revert(self, name: str) -> None:
        """Gönderilemeyen komuttan sonra kaydırıcıyı hemen son bilinen gerçek değere döndürür
        (bağlantı yokken 0,5 sn sonra bayat değere zıplamasın)."""
        if name not in self._hold_until:
            return
        self._hold_until[name] = 0.0
        if (self.led_slider if name == "LED" else self.fan_slider).isSliderDown():
            return                              # elin altından kaçmasın; bırakınca yine döner
        self._show_level(name, self._actual[name])

    def _show_level(self, name: str, level: int) -> None:
        slider, label = ((self.led_slider, self._led_value) if name == "LED"
                         else (self.fan_slider, self._fan_value))
        if slider.value() != level:
            slider.blockSignals(True)
            slider.setValue(level)
            slider.blockSignals(False)
        label.setText(str(level))

    def set_mode(self, mode: str) -> None:
        """Arduino'nun bildirdiği modu gösterir; otomatikte elle LED/fan denetimi kapanır (KMT-04)."""
        auto = mode == MODE_AUTO
        self.manual_button.setChecked(not auto)
        self.auto_button.setChecked(auto)
        for widget in self._manual_widgets:
            widget.setEnabled(not auto)

    def show_result(self, text: str, ok: bool | None) -> None:
        """ok: True uygulandı (yeşil), False uygulanmadı (kırmızı), None bekleniyor (gri)."""
        self._result_ok = ok
        color = NEUTRAL_COLOR if ok is None else (OK_COLOR if ok else ERROR_COLOR)
        self._result.setStyleSheet(f"QLabel {{ color: {color}; }}")
        self._result.setText(text)

    def result_text(self) -> str:
        return self._result.text()

    def result_ok(self) -> bool | None:
        return self._result_ok


COUNTER_LABELS = {
    "bad": "Bozuk mesaj",
    "lost": "Kayıp mesaj",
    "unacked": "Onaysız komut",
    "disconnects": "Kopma",
}


class ErrorPanel(QFrame):
    """Sensör bazında durum, iletişim sayaçları ve Arduino'nun güvenli durumu (HAT-01, HAT-02)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QGridLayout(self)
        layout.addWidget(_title("Hatalar"), 0, 0, 1, 2)
        self._sensors: dict[str, QLabel] = {}
        self._sensor_errors: dict[str, bool] = {}
        row = 1
        for name, info in SENSORS.items():
            label = QLabel(NO_VALUE)
            self._sensors[name] = label
            layout.addWidget(QLabel(info.label), row, 0)
            layout.addWidget(label, row, 1)
            row += 1
        self._counters: dict[str, QLabel] = {}
        for key, text in COUNTER_LABELS.items():
            label = QLabel("0")
            self._counters[key] = label
            layout.addWidget(QLabel(text), row, 0)
            layout.addWidget(label, row, 1)
            row += 1
        self._failsafe = QLabel("kapalı")
        layout.addWidget(QLabel("Arduino güvenli durum"), row, 0)
        layout.addWidget(self._failsafe, row, 1)

    def set_sensor(self, name: str, text: str, error: bool, neutral: bool = False) -> None:
        """neutral: hata da sağlam da değil (bağlı değilken gri)."""
        label = self._sensors[name]
        label.setText(text)
        self._sensor_errors[name] = error
        color = NEUTRAL_COLOR if neutral else (ERROR_COLOR if error else OK_COLOR)
        label.setStyleSheet(f"QLabel {{ color: {color}; }}")

    def set_counters(self, counters: dict, unacked: int) -> None:
        for key, label in self._counters.items():
            value = unacked if key == "unacked" else counters.get(key, 0)
            label.setText(str(value))

    def set_failsafe(self, active: bool) -> None:
        self._failsafe.setText("AÇIK (bilgisayardan mesaj gelmiyordu)" if active else "kapalı")
        self._failsafe.setStyleSheet(f"QLabel {{ color: {ERROR_COLOR if active else NEUTRAL_COLOR}; }}")

    def sensor_text(self, name: str) -> str:
        return self._sensors[name].text()

    def sensor_is_error(self, name: str) -> bool:
        return self._sensor_errors.get(name, False)

    def counter_text(self, key: str) -> str:
        return self._counters[key].text()

    def failsafe_text(self) -> str:
        return self._failsafe.text()


MEASURE_ROWS = {
    "rtt": "Gidiş-dönüş (ping)",
    "command": "Komut onayı",
    "screen": "Ekran",
    "loop": "Olay döngüsü",
    "rate": "Veri hızı (ölçülen)",
    "age": "Veri yaşı (ölçüm → ekran)",
    "led_ldr": "LED → LDR (fiziksel tur)",
}
HIST_BAR_COLOR = (70, 130, 180)
LDR_BUTTON_TEXT = "LED → LDR ölç"


class MeasurePanel(QFrame):
    """Canlı ölçümler ve "Ölç" / "CSV'ye kaydet" düğmeleri (OLC-01..04)."""

    measure_requested = Signal()
    save_requested = Signal()
    ldr_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QGridLayout(self)           # başlık yok: sekme adı "Ölçümler"
        self._values: dict[str, QLabel] = {}
        for row, (key, label) in enumerate(MEASURE_ROWS.items()):
            value = QLabel("—")
            value.setWordWrap(True)
            layout.addWidget(QLabel(label), row, 0)
            layout.addWidget(value, row, 1)
            self._values[key] = value
        self.measure_button = QPushButton("Ölç")
        self.measure_button.setToolTip("1000 ping gönderip gidiş-dönüş süresini ölçer (≈5 sn)")
        self.save_button = QPushButton("CSV'ye kaydet")
        self.measure_button.clicked.connect(self.measure_requested)
        self.ldr_button = QPushButton(LDR_BUTTON_TEXT)
        self.ldr_button.setToolTip("LDR LED'e bakacak şekilde yerleştirilir; LED 20 kez yakılıp "
                                   "ışığın ekrana gelme süresi ölçülür (≈15 sn, veri hızı 100 Hz)")
        self.ldr_button.clicked.connect(self.ldr_requested)
        self.save_button.clicked.connect(self.save_requested)
        buttons = QHBoxLayout()
        buttons.addWidget(self.measure_button)
        buttons.addWidget(self.ldr_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons, len(MEASURE_ROWS), 0, 1, 2)
        # Çizimler arası süre dağılımı (OLC-03), son 60 sn
        self._hist_plot = pg.PlotWidget()
        self._hist_plot.setBackground("w")
        self._hist_plot.setMenuEnabled(False)
        self._hist_plot.setMouseEnabled(x=False, y=False)
        self._hist_plot.setTitle("Çizimler arası süre dağılımı (son 60 sn)", size="8pt")
        self._hist_plot.setLabel("bottom", "ms")
        self._hist_plot.setMinimumHeight(110)
        self._hist_bars = pg.BarGraphItem(x0=[], x1=[], height=[], brush=HIST_BAR_COLOR)
        self._hist_plot.addItem(self._hist_bars)
        self._hist: tuple[list[int], list[float]] = ([], [])
        layout.addWidget(self._hist_plot, len(MEASURE_ROWS) + 1, 0, 1, 2)
        layout.setColumnStretch(1, 1)
        layout.setRowStretch(len(MEASURE_ROWS) + 1, 1)    # grafik kalan yüksekliği alır

    def set_histogram(self, counts, edges) -> None:
        """Kutu sayıları ve sınırları (measure.histogram); boşsa grafik boş."""
        self._hist = ([int(c) for c in counts], [float(e) for e in edges])
        counts, edges = self._hist
        self._hist_bars.setOpts(x0=edges[:-1], x1=edges[1:], height=counts)

    def histogram(self) -> tuple[list[int], list[float]]:
        return self._hist

    def set_text(self, key: str, text: str) -> None:
        self._values[key].setText(text)

    def text(self, key: str) -> str:
        return self._values[key].text()

    def set_ldr_measuring(self, measuring: bool) -> None:
        self.ldr_button.setEnabled(not measuring)
        self.ldr_button.setText("Ölçülüyor…" if measuring else LDR_BUTTON_TEXT)

    def set_measuring(self, measuring: bool) -> None:
        self.measure_button.setEnabled(not measuring)
        self.measure_button.setText("Ölçülüyor…" if measuring else "Ölç")


class EventLog(QFrame):
    """Zaman damgalı olay listesi: alarmlar, hatalar, bağlantı olayları (en yenisi altta)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._list = QListWidget()
        self._list.setWordWrap(True)                 # uzun satır kesilmez, alta kayar
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)            # başlık yok: sekme adı "Olaylar"
        layout.addWidget(self._list)

    def add(self, text: str) -> None:
        self._list.addItem(f"{time.strftime('%H:%M:%S')}  {text}")
        while self._list.count() > EVENT_LOG_MAX:
            self._list.takeItem(0)
        self._list.scrollToBottom()

    def entries(self) -> list[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]

