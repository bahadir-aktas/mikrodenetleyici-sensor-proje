"""Hata paneli ve olay listesi (HAT-01, HAT-02; güvenli durum olayları)."""
from panel.protocol import DataMsg, EventMsg
from panel.reader import LOST
from panel.ui.main_window import MainWindow
from panel.ui.panels import EVENT_LOG_MAX


def _data(seq: int = 1, temp: float | None = 23.5, light: int | None = 61,
          dist: float | None = 87.4, err: int = 0) -> DataMsg:
    return DataMsg(seq, seq * 50, temp, light, dist, 0, 0, "M", err)


def test_sensor_error_only_on_failed_sensor(win: MainWindow) -> None:
    """HAT-01: yalnız hatalı sensörün göstergesi ve satırı hata; diğerleri akar."""
    win.on_data(_data(1, dist=None, err=4), 5.0)
    win.refresh(now=5.0)
    assert win.gauges["dist"].has_error()
    assert not win.gauges["temp"].has_error() and not win.gauges["light"].has_error()
    assert win.errors.sensor_text("dist") == "HATA: ölçülemiyor"
    assert win.errors.sensor_text("temp") == "sağlam"


def test_no_update_for_2_s_marks_all_sensors(win: MainWindow) -> None:
    """HAT-01: bağlıyken 2 sn güncelleme yoksa sensörler hata ("veri gelmiyor")."""
    from panel.reader import CONNECTED
    win.on_status(CONNECTED)
    win.on_data(_data(1), 5.0)
    win.refresh(now=6.9)
    assert not win.gauges["temp"].has_error()
    win.refresh(now=7.1)
    assert all(g.has_error() for g in win.gauges.values())
    assert win.errors.sensor_text("light") == "HATA: veri gelmiyor"


def test_counters_shown(win: MainWindow) -> None:
    """HAT-02: bozuk, kayıp, kopma sayaçları okuyucudan; onaysız takipçiden."""
    win.on_counters({"received": 10, "bad": 3, "bad_by_kind": {"BAD_CHECKSUM": 3},
                     "lost": 2, "disconnects": 1})
    win.refresh(now=1.0)
    assert win.errors.counter_text("bad") == "3"
    assert win.errors.counter_text("lost") == "2"
    assert win.errors.counter_text("disconnects") == "1"
    assert win.errors.counter_text("unacked") == "0"


def test_arduino_events_logged_in_turkish(win: MainWindow) -> None:
    win.on_event(EventMsg(12, "ECHO_TIMEOUT"))
    win.on_event(EventMsg(19, "SENSOR_OK"))
    entries = win.event_log.entries()
    assert "Mesafe sensörü cevap vermiyor" in entries[-2]
    assert "Hatalı sensör düzeldi" in entries[-1]


def test_failsafe_events_visible(win: MainWindow) -> None:
    win.on_event(EventMsg(20, "FAILSAFE_ON"))
    assert win.errors.failsafe_text() == "AÇIK (bilgisayardan mesaj gelmiyordu)"
    assert "güvenli duruma geçti" in win.event_log.entries()[-1]
    win.on_event(EventMsg(21, "FAILSAFE_OFF"))
    assert win.errors.failsafe_text() == "kapalı"
    assert "güvenli durumdan çıktı" in win.event_log.entries()[-1]


def test_connection_changes_logged(win: MainWindow) -> None:
    win._show_status(LOST)
    assert "Bağlantı koptu" in win.event_log.entries()[-1]


def test_event_log_has_time_and_is_bounded(win: MainWindow) -> None:
    for i in range(EVENT_LOG_MAX + 5):
        win.event_log.add(f"olay {i}")
    entries = win.event_log.entries()
    assert len(entries) == EVENT_LOG_MAX
    assert entries[-1].endswith(f"olay {EVENT_LOG_MAX + 4}")
    assert entries[-1][2] == ":" and entries[-1][5] == ":"     # SS:DD:ss başta


# --- Faz 9A M1: bağlantı kapatılınca "Bağlı değil", kart yeniden başlayınca olay ---------------

def test_closed_shows_not_connected_instead_of_no_data(win: MainWindow) -> None:
    """Elle kapatınca sensör satırları "Bağlı değil" yazar (hata değil); kopunca yine hata."""
    from panel.reader import CLOSED, CONNECTED
    win.on_status(CONNECTED)
    win.on_data(_data(1), 5.0)
    win.on_status(CLOSED)
    win.refresh(now=10.0)
    assert win.errors.sensor_text("temp") == "Bağlı değil"
    assert not win.errors.sensor_is_error("temp")


def test_lost_still_shows_no_data_error(win: MainWindow) -> None:
    from panel.reader import CONNECTED
    win.on_status(CONNECTED)
    win.on_data(_data(1), 5.0)
    win.on_status(LOST)
    win.refresh(now=10.0)
    assert win.errors.sensor_text("temp") == "HATA: veri gelmiyor"
    assert win.errors.sensor_is_error("temp")


def test_board_restart_while_connected_is_logged(win: MainWindow) -> None:
    """Bağlıyken gelen ikinci "hazırım": kart yeniden başladı (ör. besleme düştü)."""
    from panel.protocol import HelloMsg
    from panel.reader import CONNECTED
    win.on_hello(HelloMsg(1, "0.1.0"))            # bağlanırken gelen ilk "hazırım": olay yok
    win.on_status(CONNECTED)
    before = len(win.event_log.entries())
    assert not any("yeniden başladı" in e for e in win.event_log.entries())
    win.on_hello(HelloMsg(1, "0.1.0"))
    new = win.event_log.entries()[before:]
    assert any("Arduino yeniden başladı" in e and "Manuel" in e for e in new)
