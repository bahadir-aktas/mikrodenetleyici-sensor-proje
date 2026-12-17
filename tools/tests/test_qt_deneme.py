"""Qt + pyqtgraph deneme penceresi testi (ekransız): pencere açılır, grafiğe veri verilir, kapanır."""
import numpy as np

from qt_deneme import DemoWindow


def test_window_opens_plots_and_closes(qtbot) -> None:
    """Pencere görünür olmalı; verilen noktalar eğriye aynen geçmeli."""
    window = DemoWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    xs = np.arange(100, dtype=float)
    ys = np.sin(xs / 10)
    window.set_data(xs, ys)

    curve_x, curve_y = window.curve.getData()
    np.testing.assert_allclose(curve_x, xs)
    np.testing.assert_allclose(curve_y, ys)

    window.close()
    assert not window.isVisible()


def test_timer_appends_points(qtbot) -> None:
    """Zamanlayıcı çalışınca grafiğe yeni noktalar eklenmeli (canlı grafik benzeri)."""
    window = DemoWindow(interval_ms=10)
    qtbot.addWidget(window)
    window.start()
    qtbot.waitUntil(lambda: window.point_count() >= 5, timeout=2000)
    window.stop()
