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
