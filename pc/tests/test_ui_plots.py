"""plots.py testleri: üç akan grafik, son 60 sn, boş değerde boşluk (GOS-02, MIM-02)."""
import numpy as np

from panel.state import PanelState
from panel.protocol import DataMsg
from panel.ui.plots import PLOT_NAMES, WINDOW_S, SensorPlots


def _rows(n: int, t0: float, dt: float) -> np.ndarray:
    st = PanelState()
    for i in range(n):
        st.on_data(DataMsg(i, i * 50, 20.0 + i % 5, 50, None if i % 10 == 0 else 80.0,
                           0, 0, "M", 0), t0 + i * dt)
    return st.window(WINDOW_S)


def test_three_plots(qtbot) -> None:
    plots = SensorPlots()
    qtbot.addWidget(plots)
    assert PLOT_NAMES == ("temp", "light", "dist")
    x, y = plots.curve_data("temp")
    assert len(x) == 0 and len(y) == 0


def test_update_uses_time_relative_to_now(qtbot) -> None:
    plots = SensorPlots()
    qtbot.addWidget(plots)
    rows = _rows(20, t0=100.0, dt=0.05)          # 100.00 .. 100.95
    plots.update_from(rows, now=101.0)
    x, y = plots.curve_data("temp")
    assert len(x) == 20
    assert np.isclose(x[0], -1.0) and np.isclose(x[-1], -0.05)
    assert y[0] == 20.0


def test_only_last_60_seconds_shown(qtbot) -> None:
    """20 Hz'de 70 sn veri: grafikte yalnız son 60 sn."""
    plots = SensorPlots()
    qtbot.addWidget(plots)
    st = PanelState()
    for i in range(70 * 20):
        st.on_data(DataMsg(i % 65536, i * 50, 22.0, 50, 80.0, 0, 0, "M", 0), i * 0.05)
    now = 70 * 20 * 0.05
    plots.update_from(st.window(WINDOW_S, now=now), now=now)
    x, _ = plots.curve_data("light")
    assert x.min() >= -WINDOW_S and x.max() <= 0
    assert 1190 <= len(x) <= 1201
    assert plots.x_range() == (-WINDOW_S, 0.0)


def test_missing_values_stay_nan_for_gaps(qtbot) -> None:
    """Ölçülemeyen değer 0 çizilmez; NaN kalır, çizgi orada kesilir."""
    plots = SensorPlots()
    qtbot.addWidget(plots)
    rows = _rows(20, t0=0.0, dt=0.05)
    plots.update_from(rows, now=1.0)
    _, y = plots.curve_data("dist")
    assert np.isnan(y[0]) and np.isnan(y[10])
    assert not np.any(y[np.isfinite(y)] == 0)


def test_redraw_counter(qtbot) -> None:
    plots = SensorPlots()
    qtbot.addWidget(plots)
    rows = _rows(5, 0.0, 0.05)
    plots.update_from(rows, now=1.0)
    plots.update_from(rows, now=1.1)
    assert plots.redraw_count == 2
