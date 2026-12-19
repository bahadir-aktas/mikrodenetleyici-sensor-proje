"""Faz 9A M3: RGB durum rengi ve alarm buzzer'ı (G64 / B6; protokol 5.2 RGB, BUZ).

Renk: alarm varsa kırmızı, yoksa otomatik modda mavi, manuelde yeşil.
Buzzer: ses açıksa ve onaylanmamış alarm varsa öter. Komut yalnız değişince gider; kart açılışta
ve güvenli durumda ikisini de kapattığı için sıfırlanınca "kapalı" bilinir.
"""
from panel.indicators import BLUE, GREEN, OFF, RED, Indicators


def _changes(ind: Indicators, alarms=(), acked=(), mode="M", sound=False) -> list[tuple]:
    return ind.changes(alarms=set(alarms), acked=set(acked), mode=mode, sound=sound)


def test_normal_manual_is_green_and_buzzer_stays_off() -> None:
    ind = Indicators()
    assert _changes(ind) == [("RGB", *GREEN)]           # buzzer zaten kapalı: komut yok


def test_no_command_when_nothing_changes() -> None:
    ind = Indicators()
    _changes(ind)
    assert _changes(ind) == []


def test_auto_mode_is_blue() -> None:
    ind = Indicators()
    assert _changes(ind, mode="A") == [("RGB", *BLUE)]


def test_alarm_is_red_even_in_auto_mode() -> None:
    ind = Indicators()
    assert _changes(ind, alarms={"temp"}, mode="A") == [("RGB", *RED)]


def test_buzzer_only_when_sound_on() -> None:
    ind = Indicators()
    assert _changes(ind, alarms={"temp"}) == [("RGB", *RED)]
    assert _changes(ind, alarms={"temp"}, sound=True) == [("BUZ", 1)]
    assert _changes(ind, alarms={"temp"}, sound=False) == [("BUZ", 0)]


def test_acknowledged_alarm_silences_buzzer_but_stays_red() -> None:
    ind = Indicators()
    _changes(ind, alarms={"temp"}, sound=True)
    assert _changes(ind, alarms={"temp"}, acked={"temp"}, sound=True) == [("BUZ", 0)]
    # ikinci, onaylanmamış alarm yeniden öttürür
    assert _changes(ind, alarms={"temp", "dist"}, acked={"temp"}, sound=True) == [("BUZ", 1)]


def test_alarm_end_turns_green_and_silent() -> None:
    ind = Indicators()
    _changes(ind, alarms={"light"}, sound=True)
    assert _changes(ind, sound=True) == [("RGB", *GREEN), ("BUZ", 0)]


def test_reset_assumes_board_outputs_off() -> None:
    """Kart yeniden başladı ya da güvenli duruma geçti: ikisi de kapalı, renk yeniden gider."""
    ind = Indicators()
    _changes(ind, alarms={"temp"}, sound=True)
    ind.reset()
    assert _changes(ind, alarms={"temp"}, sound=True) == [("RGB", *RED), ("BUZ", 1)]


def test_failed_command_is_retried() -> None:
    ind = Indicators()
    _changes(ind)
    assert ind.on_result("RGB", ok=False, reason=None) is None    # zaman aşımı: yeniden dene
    assert _changes(ind) == [("RGB", *GREEN)]


def test_unknown_command_disables_that_output() -> None:
    """Eski Arduino programı RGB'yi bilmez (ERR,1): bir kez bildirilir, bir daha gönderilmez."""
    ind = Indicators()
    _changes(ind)
    note = ind.on_result("RGB", ok=False, reason=1)
    assert note is not None and "RGB" in note
    assert _changes(ind, mode="A") == []
    assert ind.on_result("RGB", ok=False, reason=1) is None        # ikinci kez bildirilmez
    assert _changes(ind, alarms={"temp"}, sound=True) == [("BUZ", 1)]   # buzzer etkilenmez


def test_off_constant() -> None:
    assert OFF == (0, 0, 0)


def test_timeout_retried_only_once_until_next_change() -> None:
    """Onay gelmeyen kartta her turda yeniden göndermesin: bir kez dener, sonra değişikliği bekler."""
    ind = Indicators()
    assert _changes(ind) == [("RGB", *GREEN)]
    ind.on_result("RGB", ok=False, reason=None)
    assert _changes(ind) == [("RGB", *GREEN)]           # bir kez yeniden
    ind.on_result("RGB", ok=False, reason=None)
    assert _changes(ind) == []                           # vazgeçti
    assert _changes(ind, mode="A") == [("RGB", *BLUE)]   # yeni durum yine gider
    ind.on_result("RGB", ok=True, reason=None)
    ind.on_result("RGB", ok=False, reason=None)          # başarıdan sonra hak yenilenir
    assert _changes(ind, mode="A") == [("RGB", *BLUE)]
