"""Alarm onayı ekranda (G60 / ESK-06): onaylanınca uyarı yanıp sönmez, işaret değer normale
dönene kadar kalır; olay listesine yazılır."""
from panel.alarms import ALARM_HOLD_S, AlarmState
from panel.protocol import DataMsg
from panel.ui.main_window import MainWindow


def _data(seq: int, temp: float) -> DataMsg:
    return DataMsg(seq, seq * 50, temp, 61, 87.4, 0, 0, "M", 0)


def _alarm_on_temp(win: MainWindow, t: float = 10.0) -> None:
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, 35.0), t)
    win.refresh(now=t)
    win.refresh(now=t + ALARM_HOLD_S)
    assert win.alarm_state("temp") is AlarmState.HIGH


def test_removing_threshold_during_alarm_does_not_break_refresh(win: MainWindow) -> None:
    """İnceleme bulgusu 1: alarm sürerken eşik silinince alarm 0,5 sn daha sürer (süre koşulu);
    bu sırada ekran yenilemesi hata vermemeli, öbür göstergeler güncellenmeli."""
    _alarm_on_temp(win)
    win.thresholds.set_texts("temp", "", "")
    win.thresholds.apply_button.click()
    win.on_data(DataMsg(2, 100, 35.0, 42, 50.0, 0, 0, "M", 0), 10.6)
    win.refresh(now=10.6)                                   # önce TypeError veriyordu
    assert win.gauges["light"].value_text() == "42 %"
    gauge = win.gauges["temp"]
    if gauge.in_alarm():
        assert "None" not in gauge.alarm_text()
    gauge.ack_button.click()                                # onay yolu da aynı metni kurar
    win.on_data(DataMsg(3, 150, 35.0, 42, 50.0, 0, 0, "M", 0), 11.2)
    win.refresh(now=11.2)
    assert not gauge.in_alarm()                             # eşik yok: süre dolunca normal


def test_ack_button_hidden_without_alarm(win: MainWindow) -> None:
    for gauge in win.gauges.values():
        assert not gauge.ack_button_visible()


def test_ack_button_shown_on_alarm(win: MainWindow) -> None:
    _alarm_on_temp(win)
    assert win.gauges["temp"].ack_button_visible()
    assert not win.gauges["light"].ack_button_visible()


def test_ack_stops_blinking_keeps_mark_and_logs(win: MainWindow) -> None:
    _alarm_on_temp(win)
    gauge = win.gauges["temp"]
    gauge.ack_button.click()
    assert win.alarm_acknowledged("temp")
    assert any("Alarm onaylandı: Sıcaklık" in e for e in win.event_log.entries())
    seen = set()
    for i in range(8):                                      # yanıp sönme durdu: yazı hep görünür
        win.on_data(_data(2 + i, 35.0), 11.0 + i * 0.25)
        win.refresh(now=11.0 + i * 0.25)
        seen.add(gauge.alarm_visible())
    assert seen == {True}
    assert gauge.in_alarm()                                 # kırmızı işaret kalır
    assert "onaylandı" in gauge.alarm_text()
    assert not gauge.ack_button_visible()


def test_mark_clears_only_when_value_returns_to_normal(win: MainWindow) -> None:
    _alarm_on_temp(win)
    win.gauges["temp"].ack_button.click()
    win.on_data(_data(2, 20.0), 11.0)
    win.refresh(now=11.0)
    assert win.gauges["temp"].in_alarm()                    # süre koşulu dolmadı
    win.on_data(_data(3, 20.0), 11.0 + ALARM_HOLD_S)
    win.refresh(now=11.0 + ALARM_HOLD_S)
    assert not win.gauges["temp"].in_alarm()
    assert not win.alarm_acknowledged("temp")


def test_new_alarm_blinks_again_after_ack(win: MainWindow) -> None:
    _alarm_on_temp(win)
    win.gauges["temp"].ack_button.click()
    win.on_data(_data(2, 20.0), 11.0)
    win.refresh(now=11.0)
    win.on_data(_data(3, 20.0), 11.6)
    win.refresh(now=11.6)
    win.on_data(_data(4, 35.0), 12.0)
    win.refresh(now=12.0)
    win.on_data(_data(5, 35.0), 12.6)
    win.refresh(now=12.6)
    gauge = win.gauges["temp"]
    assert gauge.in_alarm() and gauge.ack_button_visible()
    assert "onaylandı" not in gauge.alarm_text()
