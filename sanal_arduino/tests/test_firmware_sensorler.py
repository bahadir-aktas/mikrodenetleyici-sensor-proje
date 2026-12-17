"""Faz 7 M2: sensör hataları, $E olayları ve filtreler (adım 7-2, 7-9; ARD-01, ARD-07, ARD-08).

Senaryolar köprünün kontrol portundan verilir (a0_volt, a1_volt, yanki, mesafe_cm, mesafe_sicrama_cm).
Olay kodları: 10 TEMP_FAIL, 11 LIGHT_FAIL, 12 ECHO_TIMEOUT, 19 SENSOR_OK (protokol 5.1).
"""
from __future__ import annotations

import time

import pytest

from firmware_yardimci import data_of, events_of, open_port, read_messages, reset_sensors, timed_events
from sanal import VirtualArduino

TEMP_FAIL, LIGHT_FAIL, ECHO_TIMEOUT, SENSOR_OK = 10, 11, 12, 19
MASK_TEMP, MASK_LIGHT, MASK_DIST = 1, 2, 4
WARMUP_S = 0.8                 # açılış + filtrelerin dolması
LIGHT_FAIL_AFTER_S = 1.0       # protokol 10: 1 sn boyunca uç değer
ECHO_FAIL_WITHIN_S = 1.0       # ARD-07: 1 sn içinde


@pytest.fixture
def arduino(firmware: VirtualArduino) -> VirtualArduino:
    """Modülün sanal kartı, sensör senaryosu varsayılanda."""
    reset_sensors(firmware)
    return firmware


def test_temperature_disconnect_and_recover(arduino: VirtualArduino) -> None:
    """LM35 kopuk (A0 ≈ 0 V): sıcaklık boş + maske 1 + bir kez $E,10; düzelince $E,19 ve değer geri gelir."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a0_volt": 0.0})
        failed = read_messages(port, 1.0)
        arduino.send_control({"a0_volt": 0.25})
        recovered = read_messages(port, 1.0)
    assert events_of(failed) == [TEMP_FAIL]
    last = data_of(failed)[-1]
    assert last.temp is None and last.err_mask == MASK_TEMP
    assert events_of(recovered) == [SENSOR_OK]
    last = data_of(recovered)[-1]
    assert last.temp is not None and abs(last.temp - 25.0) <= 0.5 and last.err_mask == 0


def test_temperature_above_range_is_error(arduino: VirtualArduino) -> None:
    """110 °C üstü (1,2 V = 120 °C) anlamsız değer: boş + maske 1 + $E,10."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a0_volt": 1.2})
        failed = read_messages(port, 1.0)
    assert events_of(failed) == [TEMP_FAIL]
    assert data_of(failed)[-1].temp is None


def test_temperature_never_shows_intermediate_value_on_disconnect(arduino: VirtualArduino) -> None:
    """Kopma anında ortalama filtresi 25 ile 0 arasında sahte bir sıcaklık göstermez."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a0_volt": 0.0})
        failed = read_messages(port, 1.0)
    data = data_of(failed)
    temps = [m.temp for m in data if m.temp is not None]
    # temps boş olabilir (hata ≈30 ms'de ilan edilir); boş listede all() geçeceği için testin
    # bir şey gördüğü ayrıca denetlenir: veri aktı ve sıcaklık sonunda boş (hata) gösterildi.
    assert len(data) >= 10 and data[-1].temp is None, data[-3:]
    assert all(abs(t - 25.0) <= 0.5 for t in temps), temps


def test_light_disconnect_after_one_second(arduino: VirtualArduino) -> None:
    """LDR kablosu kopuk (A1 = 0): $E,11 ancak ≈1 sn sonra; ışık boş + maske 2; düzelince $E,19."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a1_volt": 0.0})
        events = timed_events(port, 1.6)
        last = data_of(read_messages(port, 0.3))[-1]
        arduino.send_control({"a1_volt": 2.5})
        recovered = read_messages(port, 0.6)
    assert [code for _, code in events] == [LIGHT_FAIL]
    elapsed = events[0][0]
    assert LIGHT_FAIL_AFTER_S - 0.1 <= elapsed <= LIGHT_FAIL_AFTER_S + 0.4, elapsed
    assert last.light is None and last.err_mask == MASK_LIGHT
    assert events_of(recovered) == [SENSOR_OK]
    assert data_of(recovered)[-1].light == 50


def test_light_resistor_disconnect_full_scale(arduino: VirtualArduino) -> None:
    """Bölücü direnci kopuk (A1 = 5 V, ham 1023) da 1 sn sonra $E,11."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a1_volt": 5.0})
        failed = read_messages(port, 1.6)
    assert events_of(failed) == [LIGHT_FAIL]


def test_dark_room_is_not_an_error(arduino: VirtualArduino) -> None:
    """Karanlık ama bağlı LDR (≈0,1 V, ham ≈20) hata değildir: ışık %2, olay yok."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a1_volt": 0.1})
        messages = read_messages(port, 1.6)
    assert events_of(messages) == []
    last = data_of(messages)[-1]
    assert last.light == 2 and last.err_mask == 0


def test_echo_timeout_within_one_second(arduino: VirtualArduino) -> None:
    """Yankı yok: 1 sn içinde $E,12; mesafe boş + maske 4; yankı dönünce $E,19 ve mesafe geri gelir."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"yanki": False})
        events = timed_events(port, 1.2)
        last = data_of(read_messages(port, 0.3))[-1]
        arduino.send_control({"yanki": True})
        recovered = read_messages(port, 1.0)
    assert [code for _, code in events] == [ECHO_TIMEOUT]
    assert events[0][0] <= ECHO_FAIL_WITHIN_S
    assert last.dist is None and last.err_mask == MASK_DIST
    assert events_of(recovered) == [SENSOR_OK]
    last = data_of(recovered)[-1]
    assert last.dist is not None and abs(last.dist - 100.0) <= 1.0 and last.err_mask == 0


def test_two_failures_combine_mask(arduino: VirtualArduino) -> None:
    """Sıcaklık ve mesafe birlikte bozuk: maske 5; biri düzelince yalnız diğeri kalır."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a0_volt": 0.0, "yanki": False})
        both = read_messages(port, 1.2)
        arduino.send_control({"a0_volt": 0.25})
        one = read_messages(port, 1.0)
    assert sorted(events_of(both)) == [TEMP_FAIL, ECHO_TIMEOUT]
    assert data_of(both)[-1].err_mask == MASK_TEMP | MASK_DIST
    assert events_of(one) == [SENSOR_OK]
    assert data_of(one)[-1].err_mask == MASK_DIST


def test_single_distance_spike_filtered(arduino: VirtualArduino) -> None:
    """ARD-08: sabit nesnede (100 cm) tek ölçümlük sıçrama (300 cm) $D'ye geçmez."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        messages = []
        for _ in range(5):
            arduino.send_control({"mesafe_sicrama_cm": 300})
            messages += read_messages(port, 0.4)
    dists = [m.dist for m in data_of(messages)]
    assert len(dists) >= 10, dists                                 # boş listede all() geçerdi
    assert all(d is not None and abs(d - 100.0) <= 1.0 for d in dists), dists


def test_distance_follows_real_change(arduino: VirtualArduino) -> None:
    """Filtre gerçek değişimi kısa sürede izler: 100 → 50 cm, 0,5 sn içinde 50 ±1."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"mesafe_cm": 50})
        start = time.perf_counter()
        reached = None
        while time.perf_counter() - start < 1.0 and reached is None:
            for msg in data_of(read_messages(port, 0.05)):
                if msg.dist is not None and abs(msg.dist - 50.0) <= 1.0:
                    reached = time.perf_counter() - start
    assert reached is not None and reached <= 0.5, reached


def test_temperature_follows_real_change(arduino: VirtualArduino) -> None:
    """Sıcaklık ortalaması değişimi izler: 25 → 30 °C, 0,5 sn içinde 30 ±0,5; arada aralık dışına çıkmaz."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        arduino.send_control({"a0_volt": 0.30})
        messages = read_messages(port, 0.5)
    temps = [m.temp for m in data_of(messages)]
    assert all(t is not None and 24.4 <= t <= 30.5 for t in temps), temps
    assert abs(temps[-1] - 30.0) <= 0.5, temps
