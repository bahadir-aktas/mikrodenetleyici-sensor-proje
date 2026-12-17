"""alarms.py: eşik doğrulama (ESK-02) ve alarm değerlendirme (ESK-01, ESK-03 mantığı)."""
import math

import pytest

from panel.alarms import (
    SENSORS,
    AlarmState,
    Threshold,
    evaluate,
    parse_threshold,
)


# --- Doğrulama (ESK-02) -------------------------------------------------------------------
def test_valid_low_and_high() -> None:
    threshold, errors = parse_threshold("temp", "18", "30.5")
    assert errors == []
    assert threshold == Threshold(18.0, 30.5)


def test_decimal_comma_accepted() -> None:
    """Türkçe klavyede ondalık virgülle yazılır: 30,5 kabul edilir."""
    threshold, errors = parse_threshold("temp", "", "30,5")
    assert errors == []
    assert threshold == Threshold(None, 30.5)


def test_only_one_side_allowed() -> None:
    threshold, errors = parse_threshold("light", "20", "  ")
    assert errors == []
    assert threshold == Threshold(20.0, None)


def test_both_empty_means_no_threshold() -> None:
    threshold, errors = parse_threshold("dist", "", "")
    assert errors == []
    assert threshold == Threshold(None, None)


def test_not_a_number() -> None:
    threshold, errors = parse_threshold("temp", "abc", "30")
    assert threshold is None
    assert errors == ["Sıcaklık alt eşiği sayı olmalı: 'abc'"]


@pytest.mark.parametrize("text", ["nan", "inf", "-inf", "1e999"])
def test_non_finite_rejected(text: str) -> None:
    threshold, errors = parse_threshold("temp", text, "")
    assert threshold is None
    assert len(errors) == 1 and "sayı olmalı" in errors[0]


def test_out_of_range() -> None:
    threshold, errors = parse_threshold("light", "", "150")
    assert threshold is None
    assert errors == ["Işık üst eşiği 0–100 % aralığında olmalı: 150"]


def test_low_must_be_below_high() -> None:
    threshold, errors = parse_threshold("dist", "50", "50")
    assert threshold is None
    assert errors == ["Mesafe alt eşiği üst eşikten küçük olmalı (50 ≥ 50)"]


def test_all_errors_reported_together() -> None:
    threshold, errors = parse_threshold("temp", "x", "500")
    assert threshold is None
    assert len(errors) == 2


def test_unknown_sensor() -> None:
    with pytest.raises(KeyError):
        parse_threshold("nem", "1", "2")


def test_sensor_ranges_match_protocol() -> None:
    """Aralıklar protokol bölüm 5.1 $D tablosuyla aynı."""
    assert (SENSORS["temp"].low, SENSORS["temp"].high) == (2.0, 110.0)
    assert (SENSORS["light"].low, SENSORS["light"].high) == (0.0, 100.0)
    assert (SENSORS["dist"].low, SENSORS["dist"].high) == (2.0, 400.0)


# --- Değerlendirme ------------------------------------------------------------------------
def test_evaluate_normal_low_high() -> None:
    t = Threshold(18.0, 30.0)
    assert evaluate(25.0, t) is AlarmState.NORMAL
    assert evaluate(17.9, t) is AlarmState.LOW
    assert evaluate(30.1, t) is AlarmState.HIGH


def test_evaluate_boundary_is_not_alarm() -> None:
    """Eşik 'aşılınca' alarm: tam eşik değeri normal."""
    t = Threshold(18.0, 30.0)
    assert evaluate(18.0, t) is AlarmState.NORMAL
    assert evaluate(30.0, t) is AlarmState.NORMAL


def test_evaluate_missing_value_is_no_data() -> None:
    """Ölçülemeyen değer alarm değil 'veri yok' (hata göstergesi ayrı)."""
    t = Threshold(18.0, 30.0)
    assert evaluate(None, t) is AlarmState.NO_DATA
    assert evaluate(math.nan, t) is AlarmState.NO_DATA


def test_evaluate_without_threshold() -> None:
    assert evaluate(99.0, Threshold(None, None)) is AlarmState.NORMAL
    assert evaluate(99.0, Threshold(None, 50.0)) is AlarmState.HIGH
    assert evaluate(1.0, Threshold(5.0, None)) is AlarmState.LOW


def test_alarm_flag() -> None:
    assert AlarmState.HIGH.is_alarm and AlarmState.LOW.is_alarm
    assert not AlarmState.NORMAL.is_alarm and not AlarmState.NO_DATA.is_alarm


# --- Histerezis ve süre koşulu (ESK-04) ------------------------------------------------------
from panel.alarms import ALARM_HOLD_S, HYSTERESIS, AlarmTracker  # noqa: E402

HIGH30 = Threshold(None, 30.0)


def _feed(tracker: AlarmTracker, name: str, samples, threshold: Threshold) -> list[AlarmState]:
    """(an, değer) çiftlerini sırayla verir, her adımdaki durumu döndürür."""
    return [tracker.update(name, value, threshold, t) for t, value in samples]


def test_hold_time_is_half_second_and_hysteresis_defined() -> None:
    assert ALARM_HOLD_S == 0.5
    assert HYSTERESIS["temp"] == 0.5             # isterdeki örnek: 30 °C'de alarm, 29,5'te normal
    assert set(HYSTERESIS) == set(SENSORS)
    assert all(h > 0 for h in HYSTERESIS.values())


def test_alarm_needs_half_second_over_threshold() -> None:
    tracker = AlarmTracker()
    states = _feed(tracker, "temp", [(0.0, 31.0), (0.49, 31.0), (0.5, 31.0)], HIGH30)
    assert states == [AlarmState.NORMAL, AlarmState.NORMAL, AlarmState.HIGH]


def test_short_spike_does_not_raise_alarm() -> None:
    """Tek bir sıçrama (0,3 sn) alarm değil; süre sayacı her geri dönüşte baştan başlar."""
    tracker = AlarmTracker()
    states = _feed(tracker, "temp", [(0.0, 31.0), (0.3, 29.0), (0.6, 31.0), (1.0, 31.0), (1.1, 31.0)],
                   HIGH30)
    assert states == [AlarmState.NORMAL] * 4 + [AlarmState.HIGH]


def test_oscillating_value_does_not_flicker() -> None:
    """ESK-04 kabulü: değer eşiğin çevresinde salınırken alarm titremez (ne açılır ne kapanır)."""
    samples = [(i * 0.1, 30.4 if i % 2 else 29.6) for i in range(100)]
    quiet = AlarmTracker()
    assert set(_feed(quiet, "temp", samples, HIGH30)) == {AlarmState.NORMAL}
    raised = AlarmTracker()
    _feed(raised, "temp", [(-1.0, 35.0), (-0.4, 35.0)], HIGH30)
    assert set(_feed(raised, "temp", samples, HIGH30)) == {AlarmState.HIGH}


def test_high_alarm_ends_only_below_hysteresis_band() -> None:
    tracker = AlarmTracker()
    _feed(tracker, "temp", [(0.0, 35.0), (0.5, 35.0)], HIGH30)
    assert _feed(tracker, "temp", [(1.0, 29.6), (2.0, 29.6)], HIGH30)[-1] is AlarmState.HIGH
    states = _feed(tracker, "temp", [(3.0, 29.5), (3.49, 29.5), (3.5, 29.5)], HIGH30)
    assert states == [AlarmState.HIGH, AlarmState.HIGH, AlarmState.NORMAL]


def test_low_alarm_hysteresis() -> None:
    low20 = Threshold(20.0, None)
    tracker = AlarmTracker()
    _feed(tracker, "light", [(0.0, 10), (0.5, 10)], low20)
    band = 20.0 + HYSTERESIS["light"]
    assert _feed(tracker, "light", [(1.0, band - 0.5), (2.0, band - 0.5)], low20)[-1] is AlarmState.LOW
    assert _feed(tracker, "light", [(3.0, band), (3.5, band)], low20)[-1] is AlarmState.NORMAL


def test_missing_value_keeps_alarm_and_restarts_timer() -> None:
    """Veri yoksa NO_DATA döner; bilinen alarm korunur, süren sayaç sıfırlanır."""
    tracker = AlarmTracker()
    _feed(tracker, "temp", [(0.0, 35.0), (0.5, 35.0)], HIGH30)
    assert tracker.update("temp", None, HIGH30, 1.0) is AlarmState.NO_DATA
    assert tracker.update("temp", 35.0, HIGH30, 1.1) is AlarmState.HIGH
    fresh = AlarmTracker()
    states = _feed(fresh, "temp", [(0.0, 31.0), (0.3, None), (0.6, 31.0), (1.0, 31.0), (1.1, 31.0)],
                   HIGH30)
    assert states == [AlarmState.NORMAL, AlarmState.NO_DATA, AlarmState.NORMAL, AlarmState.NORMAL,
                      AlarmState.HIGH]
    assert tracker.update("temp", math.nan, HIGH30, 2.0) is AlarmState.NO_DATA


def test_hysteresis_does_not_hide_other_side() -> None:
    """Eşikler birbirine yakınsa: üst alarmdan doğrudan alt eşiğin altına inen değer LOW olur."""
    close = Threshold(20.0, 20.3)
    tracker = AlarmTracker()
    _feed(tracker, "temp", [(0.0, 25.0), (0.5, 25.0)], close)
    assert _feed(tracker, "temp", [(1.0, 19.9), (1.5, 19.9)], close)[-1] is AlarmState.LOW


def test_removed_threshold_ends_alarm() -> None:
    tracker = AlarmTracker()
    _feed(tracker, "temp", [(0.0, 35.0), (0.5, 35.0)], HIGH30)
    states = _feed(tracker, "temp", [(1.0, 35.0), (1.5, 35.0)], Threshold())
    assert states[-1] is AlarmState.NORMAL


def test_sensors_tracked_separately() -> None:
    tracker = AlarmTracker()
    tracker.update("temp", 35.0, HIGH30, 0.0)
    tracker.update("light", 50, Threshold(), 0.3)
    assert tracker.update("temp", 35.0, HIGH30, 0.5) is AlarmState.HIGH
    assert tracker.state("temp") is AlarmState.HIGH
    assert tracker.state("light") is AlarmState.NORMAL


# --- Ek birim testleri (G45): eşik mantığının kenar durumları --------------------------------
def test_direct_jump_from_high_to_low_switches_after_hold() -> None:
    """Üst alarmdan doğrudan alt eşiğin altına inen değer 0,5 sn sonra alt alarma geçer."""
    tracker = AlarmTracker()
    band = Threshold(low=10.0, high=30.0)
    tracker.update("temp", 40.0, band, 0.0)
    assert tracker.update("temp", 40.0, band, 0.6) is AlarmState.HIGH
    assert tracker.update("temp", 5.0, band, 0.7) is AlarmState.HIGH
    assert tracker.update("temp", 5.0, band, 1.3) is AlarmState.LOW


def test_candidate_restarts_when_value_returns_before_hold() -> None:
    """Eşik aşılıp 0,5 sn dolmadan geri dönerse sayaç sıfırlanır; yeni aşım baştan sayılır."""
    tracker = AlarmTracker()
    tracker.update("temp", 31.0, HIGH30, 0.0)
    tracker.update("temp", 29.0, HIGH30, 0.4)            # geri döndü
    tracker.update("temp", 31.0, HIGH30, 0.45)           # yeniden aştı
    assert tracker.update("temp", 31.0, HIGH30, 0.9) is AlarmState.NORMAL    # 0,45 sn sürdü
    assert tracker.update("temp", 31.0, HIGH30, 1.0) is AlarmState.HIGH


def _raise_high(tracker: AlarmTracker) -> None:
    _feed(tracker, "temp", [(0.0, 35.0), (0.5, 35.0)], HIGH30)
    assert tracker.state("temp") is AlarmState.HIGH


# --- Alarm onayı (G60 / ESK-06) --------------------------------------------------------------
def test_acknowledge_only_active_alarm() -> None:
    tracker = AlarmTracker()
    assert tracker.acknowledge("temp") is False             # alarm yokken onaylanamaz
    assert tracker.acknowledged("temp") is False
    _raise_high(tracker)
    assert tracker.acknowledge("temp") is True
    assert tracker.acknowledged("temp") is True
    assert tracker.acknowledge("temp") is False             # ikinci kez: değişiklik yok


def test_acknowledged_alarm_stays_until_value_returns_to_normal() -> None:
    """Onay alarmı bitirmez; durum sürerse işaret kalır (ESK-06 kabulü)."""
    tracker = AlarmTracker()
    _raise_high(tracker)
    tracker.acknowledge("temp")
    assert _feed(tracker, "temp", [(1.0, 36.0), (2.0, 36.0)], HIGH30)[-1] is AlarmState.HIGH
    assert tracker.acknowledged("temp") is True
    tracker.update("temp", None, HIGH30, 2.5)                # veri kesintisi onayı silmez
    assert tracker.acknowledged("temp") is True


def test_new_alarm_after_normal_needs_new_acknowledge() -> None:
    tracker = AlarmTracker()
    _raise_high(tracker)
    tracker.acknowledge("temp")
    _feed(tracker, "temp", [(1.0, 20.0), (1.5, 20.0)], HIGH30)
    assert tracker.state("temp") is AlarmState.NORMAL and tracker.acknowledged("temp") is False
    _feed(tracker, "temp", [(2.0, 35.0), (2.5, 35.0)], HIGH30)
    assert tracker.state("temp") is AlarmState.HIGH and tracker.acknowledged("temp") is False


def test_switch_to_other_side_needs_new_acknowledge() -> None:
    tracker = AlarmTracker()
    band = Threshold(low=10.0, high=30.0)
    _feed(tracker, "temp", [(0.0, 35.0), (0.5, 35.0)], band)
    tracker.acknowledge("temp")
    _feed(tracker, "temp", [(1.0, 5.0), (1.5, 5.0)], band)
    assert tracker.state("temp") is AlarmState.LOW and tracker.acknowledged("temp") is False


def test_value_exactly_on_hysteresis_edge_ends_alarm() -> None:
    """30'da alarm: bant 0,5 °C. 29,6 alarmda kalır; tam 29,5 normale döner."""
    tracker = AlarmTracker()
    _feed(tracker, "temp", [(0.0, 31.0), (0.5, 31.0)], HIGH30)
    assert _feed(tracker, "temp", [(1.0, 29.6), (2.0, 29.6)], HIGH30)[-1] is AlarmState.HIGH
    assert _feed(tracker, "temp", [(3.0, 29.5), (4.0, 29.5)], HIGH30)[-1] is AlarmState.NORMAL
