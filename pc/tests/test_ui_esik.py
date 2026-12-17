"""Eşik paneli ve alarm görünümü (ESK-01, ESK-02, ESK-03)."""
from panel.alarms import ALARM_HOLD_S, AlarmState, Threshold
from panel.protocol import DataMsg
from panel.ui.main_window import MainWindow


def _data(seq: int = 1, temp: float | None = 23.5, light: int | None = 61,
          dist: float | None = 87.4, err: int = 0) -> DataMsg:
    return DataMsg(seq, seq * 50, temp, light, dist, 0, 0, "M", err)


def _settle(win: MainWindow, t: float) -> None:
    """t anında ve süre koşulu (ESK-04) dolunca ekranı yeniler."""
    win.refresh(now=t)
    win.refresh(now=t + ALARM_HOLD_S)


def test_no_thresholds_at_start(win: MainWindow) -> None:
    assert win.thresholds.values() == {name: Threshold() for name in ("temp", "light", "dist")}


def test_valid_threshold_applied_and_drawn(win: MainWindow) -> None:
    """ESK-01: girilen eşik alarm mantığında ve grafikte kullanılır."""
    win.thresholds.set_texts("temp", "18", "30,5")
    win.thresholds.apply_button.click()
    assert win.thresholds.values()["temp"] == Threshold(18.0, 30.5)
    assert win.thresholds.error_text() == ""
    assert win.plots.threshold_levels("temp") == (18.0, 30.5)
    assert win.plots.threshold_levels("light") == (None, None)


def test_invalid_threshold_keeps_old_and_shows_error(win: MainWindow) -> None:
    """ESK-02: geçersiz girişte hata mesajı, eşik değişmez."""
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    win.thresholds.set_texts("temp", "40", "30")
    win.thresholds.apply_button.click()
    assert win.thresholds.values()["temp"] == Threshold(None, 30.0)
    assert "alt eşiği üst eşikten küçük olmalı" in win.thresholds.error_text()
    assert win.plots.threshold_levels("temp") == (None, 30.0)


def test_other_sensors_applied_when_one_invalid(win: MainWindow) -> None:
    win.thresholds.set_texts("temp", "abc", "")
    win.thresholds.set_texts("light", "10", "")
    win.thresholds.apply_button.click()
    assert win.thresholds.values()["light"] == Threshold(10.0, None)
    assert win.thresholds.values()["temp"] == Threshold()
    assert "sayı olmalı" in win.thresholds.error_text()


def test_alarm_shown_on_gauge_and_logged(win: MainWindow) -> None:
    """ESK-03: alarmda gösterge kırmızı + uyarı yazısı + olay listesine kayıt."""
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, temp=35.0), 10.0)
    win.refresh(now=10.0)
    assert win.alarm_state("temp") is AlarmState.NORMAL     # ESK-04: 0,5 sn sürmeden alarm yok
    assert not win.gauges["temp"].in_alarm()
    win.refresh(now=10.0 + ALARM_HOLD_S)
    assert win.alarm_state("temp") is AlarmState.HIGH
    gauge = win.gauges["temp"]
    assert gauge.in_alarm()
    assert gauge.alarm_text() == "ÜST EŞİK AŞILDI (30 °C)"
    assert any("Sıcaklık üst eşiği aştı: 35.0 °C" in e for e in win.event_log.entries())
    assert not win.gauges["light"].in_alarm()


def test_alarm_text_blinks(win: MainWindow) -> None:
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, temp=35.0), 10.0)
    seen = set()
    for i in range(10):
        win.refresh(now=10.0 + i * 0.25)
        seen.add(win.gauges["temp"].alarm_visible())
    assert seen == {True, False}


def test_alarm_cleared_and_logged_once(win: MainWindow) -> None:
    win.thresholds.set_texts("temp", "20", "30")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, temp=35.0), 10.0)
    _settle(win, 10.0)
    win.refresh(now=10.6)                         # aynı alarm ikinci kez yazılmaz
    win.on_data(_data(2, temp=25.0), 10.7)
    _settle(win, 10.7)
    assert win.alarm_state("temp") is AlarmState.NORMAL
    assert not win.gauges["temp"].in_alarm()
    entries = win.event_log.entries()
    assert sum("üst eşiği aştı" in e for e in entries) == 1
    assert sum("Sıcaklık normale döndü" in e for e in entries) == 1


def _alarm_window(win: MainWindow) -> None:
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, temp=35.0), 10.0)
    _settle(win, 10.0)


def test_alarm_ends_after_gap_when_value_returns_normal(win: MainWindow) -> None:
    """HIGH → veri yok (2 sn kesinti) → NORMAL: "normale döndü" yazılır, başlangıç anı silinir."""
    _alarm_window(win)
    win.refresh(now=12.5)                         # 2 sn'den uzun veri yok
    assert win.alarm_state("temp") is AlarmState.NO_DATA
    win.on_data(_data(2, temp=25.0), 13.0)
    _settle(win, 13.0)
    assert sum("Sıcaklık normale döndü" in e for e in win.event_log.entries()) == 1
    assert win.alarm_started_at("temp") is None


def test_alarm_continuing_after_gap_not_logged_again(win: MainWindow) -> None:
    """HIGH → veri yok → HIGH: aynı alarm; ikinci "ALARM" satırı yok, başlangıç anı korunur."""
    _alarm_window(win)
    started = win.alarm_started_at("temp")
    win.refresh(now=12.5)
    win.on_data(_data(2, temp=36.0), 13.0)
    win.refresh(now=13.0)
    assert sum("üst eşiği aştı" in e for e in win.event_log.entries()) == 1
    assert win.alarm_started_at("temp") == started


def test_low_alarm(win: MainWindow) -> None:
    win.thresholds.set_texts("light", "20", "")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, light=5), 1.0)
    _settle(win, 1.0)
    assert win.alarm_state("light") is AlarmState.LOW
    assert win.gauges["light"].alarm_text() == "ALT EŞİĞİN ALTINDA (20 %)"


def test_missing_value_is_not_alarm(win: MainWindow) -> None:
    win.thresholds.set_texts("dist", "50", "")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, dist=None, err=4), 1.0)
    win.refresh(now=1.0)
    assert win.alarm_state("dist") is AlarmState.NO_DATA
    assert not win.gauges["dist"].in_alarm()


def test_threshold_change_reevaluates(win: MainWindow) -> None:
    win.on_data(_data(1, temp=35.0), 1.0)
    win.refresh(now=1.0)
    assert win.alarm_state("temp") is AlarmState.NORMAL
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    _settle(win, 1.03)
    assert win.alarm_state("temp") is AlarmState.HIGH
