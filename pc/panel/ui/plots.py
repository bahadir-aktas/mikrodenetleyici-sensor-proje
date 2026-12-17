"""Canlı grafikler: sıcaklık, ışık, mesafe; son 60 sn (G22, GOS-02, MIM-02).

Grafikler veri geldikçe değil, ana penceredeki zamanlayıcı update_from() çağırınca
toplu güncellenir. x ekseni "şimdiden kaç saniye önce" (−60 … 0).
"""
from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from panel.state import COLUMNS, WINDOW_S

PLOT_NAMES = ("temp", "light", "dist")
PLOT_TITLES = {"temp": "Sıcaklık (°C)", "light": "Işık (%)", "dist": "Mesafe (cm)"}
PLOT_COLORS = {"temp": "#d9534f", "light": "#f0ad4e", "dist": "#0275d8"}
LINE_WIDTH = 2
X_LABEL = "Saniye önce"
LEFT_AXIS_PX = 48            # sol eksen genişliği sabit: "25.5" ile "88" aynı yer kaplar
THRESHOLD_PEN = pg.mkPen("#b02a37", width=1, style=Qt.PenStyle.DashLine)


class SensorPlots(QWidget):
    """Alt alta üç grafik; x eksenleri birbirine bağlı."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.redraw_count = 0
        self._plots: dict[str, pg.PlotWidget] = {}
        self._curves: dict[str, pg.PlotDataItem] = {}
        self._thresholds: dict[str, tuple[pg.InfiniteLine, pg.InfiniteLine]] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        first: pg.PlotWidget | None = None
        for name in PLOT_NAMES:
            plot = pg.PlotWidget(title=PLOT_TITLES[name])
            plot.setBackground("w")
            plot.showGrid(x=True, y=True, alpha=0.3)
            plot.setXRange(-WINDOW_S, 0.0, padding=0)
            plot.setMouseEnabled(x=False, y=True)
            plot.setLabel("bottom", X_LABEL)
            plot.getAxis("left").setWidth(LEFT_AXIS_PX)   # üç grafiğin zaman ekseni hizalı
            if first is None:
                first = plot
            else:
                plot.setXLink(first)
            curve = plot.plot(pen=pg.mkPen(PLOT_COLORS[name], width=LINE_WIDTH))
            lines = []
            for _ in range(2):                  # alt ve üst alarm eşiği (ESK-01)
                line = pg.InfiniteLine(angle=0, movable=False, pen=THRESHOLD_PEN)
                line.setVisible(False)
                plot.addItem(line)
                lines.append(line)
            self._plots[name] = plot
            self._curves[name] = curve
            self._thresholds[name] = (lines[0], lines[1])
            layout.addWidget(plot)

    def set_threshold(self, name: str, low: float | None, high: float | None) -> None:
        """Alarm eşiklerini kesikli yatay çizgi olarak gösterir (None = çizgi yok)."""
        for line, level in zip(self._thresholds[name], (low, high)):
            line.setVisible(level is not None)
            if level is not None:
                line.setValue(level)

    def threshold_levels(self, name: str) -> tuple[float | None, float | None]:
        """Görünen eşik çizgilerinin değerleri (test için)."""
        low, high = (float(line.value()) if line.isVisible() else None for line in self._thresholds[name])
        return low, high

    def update_from(self, rows: np.ndarray, now: float) -> None:
        """Tampondan alınan satırlarla (t, temp, light, dist) üç çizgiyi bir kerede günceller."""
        x = rows[:, 0] - now
        for name in PLOT_NAMES:
            # NaN (ölçülemedi) çizgide boşluk olarak kalır (pyqtgraph connect='auto')
            self._curves[name].setData(x, rows[:, COLUMNS.index(name)])
        self.redraw_count += 1

    def curve_data(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        """Bir çizginin şu anki verisi (test ve ölçüm için)."""
        x, y = self._curves[name].getData()
        if x is None:
            return np.empty(0), np.empty(0)
        return x, y

    def left_axis_width(self, name: str) -> int:
        """Bir grafiğin sol eksen genişliği (piksel; hizalama testi için)."""
        return int(self._plots[name].getAxis("left").width())

    def x_range(self) -> tuple[float, float]:
        """Görünen x aralığı."""
        low, high = self._plots[PLOT_NAMES[0]].getViewBox().viewRange()[0]
        return float(low), float(high)
