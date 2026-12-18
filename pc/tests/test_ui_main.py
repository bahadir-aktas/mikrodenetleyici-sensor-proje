"""Ana pencere testleri: bağlantı paneli, durum, göstergeler, eyleyiciler, zamanlayıcıyla çizim
(BAG-01/02 görünümü, GOS-01, GOS-02, GOS-04, MIM-02)."""
import time
from collections.abc import Iterator

import numpy as np
import pytest

from panel.protocol import DataMsg
from panel.ui.main_window import REDRAW_MS, MainWindow
from panel.ui.panels import FAKE_URL, VIRTUAL_URL

from .okuyucu_yardimci import FakeArduino


def _data(seq: int = 1, temp: float | None = 23.5, light: int | None = 61,
          dist: float | None = 87.4, led: int = 0, fan: int = 128, mode: str = "M",
          err: int = 0) -> DataMsg:
    return DataMsg(seq, seq * 50, temp, light, dist, led, fan, mode, err)


@pytest.fixture
def window(qtbot) -> Iterator[MainWindow]:
    win = MainWindow()
    qtbot.addWidget(win)
    yield win
    win.close()                      # işçi varsa durdurur
    assert win.worker_stopped()


@pytest.fixture
def fake() -> Iterator[FakeArduino]:
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    yield device
    device.stop()


# --- Bağlantı paneli ve durum -----------------------------------------------------------------
def test_initial_state(window: MainWindow) -> None:
    assert window.status_text() == "Kapalı"
    items = window.connection.port_items()
    assert FAKE_URL in items and VIRTUAL_URL in items
    assert FAKE_URL == "socket://127.0.0.1:7777"
    assert window.connection.connect_button.isEnabled()
    assert not window.connection.disconnect_button.isEnabled()
    assert window.gauges["temp"].value_text() == "—"


def test_default_port_prefers_arduino_like(qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    from panel.ui import panels
    monkeypatch.setattr(panels, "list_ports", lambda: [("COM1", "İletişim Bağlantı Noktası (COM1)"),
                                                       ("COM5", "USB-SERIAL CH340 (COM5)")])
    win = MainWindow()
    qtbot.addWidget(win)
    assert win.connection.port_box.currentText() == "COM5"
    monkeypatch.setattr(panels, "list_ports", lambda: [("COM1", "İletişim Bağlantı Noktası (COM1)")])
    win2 = MainWindow()
    qtbot.addWidget(win2)
    assert win2.connection.port_box.currentText() == FAKE_URL


def test_connect_to_shows_url_in_port_box(qtbot, window: MainWindow, fake: FakeArduino) -> None:
    window.connect_to(fake.url)
    assert window.connection.port_box.currentText() == fake.url
    qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)


def test_connect_disconnect_cycle(qtbot, window: MainWindow, fake: FakeArduino) -> None:
    window.connection.set_port(fake.url)
    window.connection.connect_button.click()
    qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)
    assert not window.connection.connect_button.isEnabled()
    assert window.connection.disconnect_button.isEnabled()
    qtbot.waitUntil(lambda: window.gauges["temp"].value_text() != "—", timeout=2000)
    window.connection.disconnect_button.click()
    qtbot.waitUntil(lambda: window.status_text() == "Kapalı", timeout=2000)
    qtbot.waitUntil(window.worker_stopped, timeout=2000)
    assert window.connection.connect_button.isEnabled()


def test_disconnect_does_not_block_while_reconnecting(qtbot, window: MainWindow) -> None:
    """Okuyucu yeniden bağlanmaya çalışırken (reddedilen adres ≈2 sn sürer) Kes donmaz."""
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    window.connect_to(device.url)
    qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)
    device.stop()
    qtbot.waitUntil(lambda: window.status_text() == "Bağlanıyor…", timeout=6000)  # yeniden deneme
    t0 = time.perf_counter()
    window.disconnect()
    assert time.perf_counter() - t0 < 0.2
    assert window.status_text() == "Kapalı"
    qtbot.waitUntil(window.worker_stopped, timeout=6000)


def test_reconnect_twice_ignores_old_worker(qtbot, window: MainWindow, fake: FakeArduino) -> None:
    """Kes + hemen Bağlan: eski işçinin geç gelen "Kapalı"sı yeni durumu bozmaz."""
    for _ in range(2):
        window.connect_to(fake.url)
        qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)
        window.disconnect()
    window.connect_to(fake.url)
    qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)
    qtbot.wait(300)                       # eski sinyaller teslim edilsin
    assert window.status_text() == "Bağlı"


def test_lost_shown_when_device_stops(qtbot, window: MainWindow) -> None:
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    window.connect_to(device.url)
    qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)
    device.stop()
    qtbot.waitUntil(lambda: window.status_text().startswith("Koptu"), timeout=3000)
    assert window.status_color() == "red"


def test_status_colors(window: MainWindow) -> None:
    for state, text, color in (("KAPALI", "Kapalı", "gray"), ("BAGLANIYOR", "Bağlanıyor…", "yellow"),
                               ("BAGLI", "Bağlı", "green"), ("KOPTU", "Koptu, yeniden deneniyor…", "red")):
        window.on_status(state)
        assert window.status_text() == text and window.status_color() == color


def test_open_error_is_shown(qtbot, window: MainWindow) -> None:
    window.connect_to("COM199")
    qtbot.waitUntil(lambda: "bulunamadı" in window.error_text(), timeout=3000)
    qtbot.waitUntil(lambda: window.status_text() == "Kapalı", timeout=2000)
    assert window.connection.connect_button.isEnabled()


# --- Göstergeler ve eyleyiciler (GOS-01, GOS-04) ------------------------------------------------
def test_gauges_show_value_and_unit(window: MainWindow) -> None:
    window.on_data(_data(temp=23.5, light=61, dist=87.4), time.perf_counter())
    window.refresh()
    assert window.gauges["temp"].value_text() == "23.5 °C"
    assert window.gauges["light"].value_text() == "61 %"
    assert window.gauges["dist"].value_text() == "87.4 cm"
    assert not window.gauges["temp"].has_error()


def test_missing_value_shows_dash_not_zero(window: MainWindow) -> None:
    window.on_data(_data(temp=None, dist=None, err=5), time.perf_counter())
    window.refresh()
    assert window.gauges["temp"].value_text() == "—"
    assert window.gauges["dist"].value_text() == "—"
    assert window.gauges["light"].value_text() == "61 %"
    assert window.gauges["temp"].has_error() and window.gauges["dist"].has_error()
    assert not window.gauges["light"].has_error()


def test_actuators_from_data_message(window: MainWindow) -> None:
    """LED, fan ve mod yalnız $D'den okunur (GOS-04)."""
    window.on_data(_data(led=200, fan=128, mode="A"), time.perf_counter())
    window.refresh()
    assert window.actuators.led_text() == "200 / 255"
    assert window.actuators.fan_text() == "128 / 255"
    assert window.actuators.mode_text() == "Otomatik"
    window.on_data(_data(seq=2, led=0, fan=0, mode="M"), time.perf_counter())
    window.refresh()
    assert window.actuators.led_text() == "0 / 255"
    assert window.actuators.mode_text() == "Manuel"


# --- Zamanlayıcıyla toplu çizim (MIM-02) --------------------------------------------------------
def test_data_signal_does_not_redraw(window: MainWindow) -> None:
    """Veri geldikçe çizilmez; yalnız tampona yazılır."""
    before = window.plots.redraw_count
    for i in range(50):
        window.on_data(_data(seq=i), time.perf_counter())
    assert window.plots.redraw_count == before
    assert len(window.state.samples()) == 50


def test_timer_redraws_about_30_per_second(qtbot, window: MainWindow, fake: FakeArduino) -> None:
    assert REDRAW_MS == 33
    window.connect_to(fake.url)
    qtbot.waitUntil(lambda: window.status_text() == "Bağlı", timeout=3000)
    draws0, data0 = window.plots.redraw_count, len(window.state.samples())
    qtbot.wait(1000)
    draws = window.plots.redraw_count - draws0
    msgs = len(window.state.samples()) - data0
    assert 20 <= draws <= 35, draws           # ≈30 çizim/sn
    assert 15 <= msgs <= 25, msgs             # ≈20 mesaj/sn
    x, _ = window.plots.curve_data("temp")
    assert len(x) > 0 and x.max() <= 0


def test_disconnect_gap_breaks_plot_line(window: MainWindow) -> None:
    """Kopma / Kes / yeniden bağlanma arası grafikte düz çizgiyle birleştirilmez."""
    from panel.protocol import HelloMsg
    t0 = time.perf_counter()
    window.on_data(_data(seq=1), t0 - 2.0)
    window.on_status("KOPTU")                 # kesinti işareti: şimdiki an
    window.on_hello(HelloMsg(1, "0.1.0"))     # ikinci işaret eklenmez
    window.on_data(_data(seq=0), t0 + 1.0)
    window.refresh(now=t0 + 2.0)
    _, y = window.plots.curve_data("temp")
    assert len(y) == 3 and np.isnan(y[1])


def test_plots_left_axes_aligned(window: MainWindow) -> None:
    """Üç grafiğin sol eksen genişliği sabit ve aynı: zaman eksenleri alt alta hizalı.

    Ekransız testte yazı tipi olmadığından otomatik genişlikler de eşit çıkar; bu yüzden
    sabit değere bakılır. Gerçek pencerede sabitsiz 35/17/17 px görüldü (2026-12-17).
    """
    from panel.ui.plots import LEFT_AXIS_PX
    widths = {window.plots.left_axis_width(name) for name in ("temp", "light", "dist")}
    assert widths == {LEFT_AXIS_PX}


def test_main_port_option() -> None:
    import main
    assert main.build_arg_parser().parse_args(["--port", "COM3"]).port == "COM3"
    assert main.build_arg_parser().parse_args([]).port is None


def test_close_stops_worker(qtbot, fake: FakeArduino) -> None:
    win = MainWindow()
    qtbot.addWidget(win)
    win.connect_to(fake.url)
    qtbot.waitUntil(lambda: win.status_text() == "Bağlı", timeout=3000)
    win.close()
    assert win.worker_stopped()


# --- Pencere boyu (küçük ekranda sığmalı) -----------------------------------------------------
SMALL_SCREEN_HEIGHT = 700   # 1366×768 dizüstü: görev çubuğu + başlık çubuğu düşülünce ≈700


def test_window_fits_small_screen(window: MainWindow) -> None:
    """Yan sütunlar kaydırılabilir olmalı: pencere ekrandan uzun kalıp alt kısmı kesilmesin."""
    assert window.minimumSizeHint().height() <= SMALL_SCREEN_HEIGHT
