"""Qt + pyqtgraph deneme penceresi (Faz 1): kurulumun ekranda çalıştığını gösterir.

Asıl arayüz değildir (o Faz 4a'da pc/panel/ui altında). Elle görmek için (depo kökünde):
    .venv\\Scripts\\python tools\\qt_deneme.py
"""
from __future__ import annotations

import sys

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

DEFAULT_INTERVAL_MS = 33  # ≈30 Hz, baglam-paketi'ndeki çizim hızı
MAX_POINTS = 600  # pencerede tutulan en fazla nokta


class DemoWindow(QMainWindow):
    """Tek grafikli deneme penceresi; zamanlayıcıyla sinüs dalgası ekler."""

    def __init__(self, interval_ms: int = DEFAULT_INTERVAL_MS) -> None:
        super().__init__()
        self.setWindowTitle("Faz 1 deneme: Qt + pyqtgraph")
        self.resize(640, 400)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(QLabel("Kurulum denemesi: aşağıdaki çizgi kayarak ilerlemeli."))
        self.plot = pg.PlotWidget()
        self.plot.setLabel("bottom", "Örnek")
        self.plot.setLabel("left", "Değer")
        self.curve = self.plot.plot(pen=pg.mkPen(width=2))
        layout.addWidget(self.plot)
        self.setCentralWidget(central)

        self._xs: list[float] = []
        self._ys: list[float] = []
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._append_point)

    def set_data(self, xs: np.ndarray, ys: np.ndarray) -> None:
        """Grafiği verilen noktalarla değiştirir."""
        self._xs, self._ys = list(xs), list(ys)
        self.curve.setData(xs, ys)

    def point_count(self) -> int:
        """Grafikteki nokta sayısı."""
        return len(self._xs)

    def start(self) -> None:
        """Canlı nokta eklemeyi başlatır."""
        self._timer.start()

    def stop(self) -> None:
        """Canlı nokta eklemeyi durdurur."""
        self._timer.stop()

    def _append_point(self) -> None:
        x = float(len(self._xs) and self._xs[-1] + 1)
        self._xs.append(x)
        self._ys.append(float(np.sin(x / 10)))
        self._xs, self._ys = self._xs[-MAX_POINTS:], self._ys[-MAX_POINTS:]
        self.curve.setData(self._xs, self._ys)


def main() -> int:
    """Pencereyi ekranda açar."""
    app = QApplication(sys.argv)
    window = DemoWindow()
    window.show()
    window.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
