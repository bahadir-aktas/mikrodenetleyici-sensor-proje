"""Bağlantı paneli, sensör göstergeleri ve eyleyici durumu (G15, G25; BAG-01, GOS-01, GOS-04).

Eşik, komut, hata ve ölçüm panelleri Faz 4b ve 5'te bu dosyaya eklenir.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panel.connection import list_ports
from panel.protocol import MODE_AUTO, MODE_MANUAL, PWM_MAX

FAKE_URL = "socket://127.0.0.1:7777"       # sahte Arduino
VIRTUAL_URL = "socket://127.0.0.1:7778"    # sanal Arduino (avr8js)
NO_VALUE = "—"                              # ölçülemedi (0 değil)
MODE_TEXT = {MODE_MANUAL: "Manuel", MODE_AUTO: "Otomatik"}
ARDUINO_HINTS = ("CH340", "ARDUINO", "USB")   # port açıklamasında geçerse varsayılan seçilir

GAUGE_STYLE = ("QFrame#gauge {{ border: 2px solid {color}; border-radius: 8px; background: white; }}")
GAUGE_OK_COLOR = "#cccccc"
GAUGE_ERROR_COLOR = "#d9534f"
VALUE_FONT_PT = 26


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
    """Büyük sayısal gösterge: başlık, değer + birim; hata durumunda kırmızı çerçeve."""

    def __init__(self, title: str, unit: str, decimals: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gauge")
        self.unit = unit
        self.decimals = decimals
        self._error = False
        self._title = QLabel(title)
        self._value = QLabel(NO_VALUE)
        font = self._value.font()
        font.setPointSize(VALUE_FONT_PT)
        font.setBold(True)
        self._value.setFont(font)
        layout = QVBoxLayout(self)
        layout.addWidget(self._title)
        layout.addWidget(self._value)
        self._apply_style()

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
        color = GAUGE_ERROR_COLOR if self._error else GAUGE_OK_COLOR
        self.setStyleSheet(GAUGE_STYLE.format(color=color))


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

