"""Faz 7 M4: güvenli durum, otomatik mod + THR, RATE (adım 7-6, 7-7, 7-8; ARD-06, ESK-05, KMT-04, KMT-05, ARD-03).

Davranış sahte Arduino v2 ile aynı (sahte_arduino.py `_Board.apply_rule`, `_tick`, `_apply_thr`):
- Güvenli durum: `$H`'den ya da son geçerli satırdan 3 sn sonra `$E,20`; manuelde LED/fan 0; geçerli bir
  satır gelince `$E,21`, LED/fan kapalı kalır. Bozuk satır "geçerli" sayılmaz. Otomatikte kural sürer.
- Kural: sıcaklık ≥ açma → fan 255, ≤ kapama → 0, arada korunur; ışık ≤ açma → LED 255, ≥ kapama → 0.
  Otomatiğe geçince hemen uygulanır; ölçülemeyen değerde o çıkış korunur.
Gerilimler: LM35 °C = V × 100 (0,35 V = 35 °C); ışık % = V / 5 × 100 (0,5 V = %10).
"""
from __future__ import annotations

import time

import pytest

from firmware_yardimci import (command, data_of, framed, open_port, read_messages, reset_sensors, send_raw,
                               timed_events)
from panel.protocol import AckMsg, DataMsg, build_ping
from sanal import VirtualArduino

WARMUP_S = 0.6
SETTLE_S = 0.4                 # filtre + kural + bir $D için yeterli
FAILSAFE_S = 3.0
FAILSAFE_EVENT, FAILSAFE_OFF_EVENT = 20, 21
RATE_WINDOW_S = 5.0
RATE_TOLERANCE = 0.05          # ARD-03: ±%5


@pytest.fixture
def arduino(firmware: VirtualArduino) -> VirtualArduino:
    """Modülün sanal kartı, sensör senaryosu varsayılanda."""
    reset_sensors(firmware)
    return firmware


class Session:
    """Tek bağlantıda komut numaralarını sayar ve canlı tutma ping'i gönderir."""

    def __init__(self, port) -> None:
        self.port = port
        self.cmd_id = 0
        self.ping_id = 0

    def cmd(self, body: str) -> AckMsg | None:
        """'LED,100' → $C,<sıradaki numara>,LED,100 gönderir, onayı döndürür."""
        self.cmd_id += 1
        ack, _ = command(self.port, framed(f"C,{self.cmd_id},{body}"))
        return ack

    def ok(self, body: str) -> None:
        """Komut başarılı olmalı."""
        ack = self.cmd(body)
        assert ack == AckMsg(self.cmd_id, True, None), (body, ack)

    def settle(self, seconds: float = SETTLE_S) -> DataMsg:
        """Ping gönderir (güvenli duruma düşmesin), bekler, son $D'yi döndürür."""
        self.ping_id += 1
        send_raw(self.port, build_ping(self.ping_id))
        return data_of(read_messages(self.port, seconds))[-1]


def start(arduino: VirtualArduino):
    """Bağlanır, açılışı bekler."""
    port = open_port(arduino)
    read_messages(port, WARMUP_S)
    return port, Session(port)


# --- 7-6 güvenli durum ------------------------------------------------------------------

def test_failsafe_manual_turns_outputs_off(arduino: VirtualArduino) -> None:
    """3 sn mesajsız → $E,20 ve manuelde LED/fan 0; mesaj gelince $E,21, kapalı kalır."""
    port, s = start(arduino)
    with port:
        s.ok("LED,100")
        s.ok("FAN,120")
        events = timed_events(port, FAILSAFE_S + 0.6, include_failsafe=True)
        off = data_of(read_messages(port, 0.2))[-1]
        pins = arduino.query_pins()
        send_raw(port, build_ping(1))
        after = timed_events(port, 0.3, include_failsafe=True)
        later = data_of(read_messages(port, 0.3))[-1]
    assert [code for _, code in events] == [FAILSAFE_EVENT]
    assert FAILSAFE_S - 0.2 <= events[0][0] <= FAILSAFE_S + 0.4, events
    assert (off.led, off.fan) == (0, 0)
    assert (pins["d6_pwm"], pins["d5_pwm"]) == (0, 0)
    assert [code for _, code in after] == [FAILSAFE_OFF_EVENT]
    assert (later.led, later.fan) == (0, 0)


def test_failsafe_counts_from_boot(arduino: VirtualArduino) -> None:
    """Hiç mesaj gönderilmezse $H'den ≈3 sn sonra $E,20."""
    with open_port(arduino) as port:
        events = timed_events(port, FAILSAFE_S + 1.0, include_failsafe=True)
    assert [code for _, code in events] == [FAILSAFE_EVENT]
    assert FAILSAFE_S <= events[0][0] <= FAILSAFE_S + 0.8, events     # açılış beklemesi dahil


def test_regular_pings_prevent_failsafe(arduino: VirtualArduino) -> None:
    """Saniyede bir ping (protokol 6) güvenli durumu önler."""
    with open_port(arduino) as port:
        events = []
        for ping_id in range(1, 6):
            send_raw(port, build_ping(ping_id))
            events += timed_events(port, 0.9, include_failsafe=True)
    assert events == []


def test_bad_lines_do_not_keep_alive(arduino: VirtualArduino) -> None:
    """Doğrulama kodu bozuk satırlar "mesaj geldi" sayılmaz: yine 3 sn'de güvenli duruma geçer."""
    port, s = start(arduino)
    with port:
        s.ok("LED,50")
        events = []
        for _ in range(4):
            send_raw(port, "$C,99,LED,1*00")
            events += timed_events(port, 0.9, include_failsafe=True)
    assert FAILSAFE_EVENT in [code for _, code in events]


def test_failsafe_in_auto_mode_keeps_rule_running(arduino: VirtualArduino) -> None:
    """Otomatikte güvenli durumda da kural sürer: fan açık kalır, sıcaklık düşünce kapanır."""
    arduino.send_control({"a0_volt": 0.35})
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        events = timed_events(port, FAILSAFE_S + 0.6, include_failsafe=True)
        during = data_of(read_messages(port, 0.2))[-1]
        arduino.send_control({"a0_volt": 0.27})
        cooled = data_of(read_messages(port, SETTLE_S))[-1]
    assert FAILSAFE_EVENT in [code for _, code in events]
    assert (during.mode, during.fan) == ("A", 255)
    assert cooled.fan == 0


# --- 7-7 otomatik mod ve THR ------------------------------------------------------------

def test_auto_fan_rule_with_hysteresis(arduino: VirtualArduino) -> None:
    """Fan kuralı (30,0 / 28,0): 35 → aç, 29 → açık kalır, 27 → kapat, 29 → kapalı kalır."""
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        assert s.settle().fan == 0                   # 25 °C: kapama sınırının altında
        fans = []
        for volt in (0.35, 0.29, 0.27, 0.29):
            arduino.send_control({"a0_volt": volt})
            fans.append(s.settle().fan)
    assert fans == [255, 255, 0, 0]


def test_auto_led_rule_with_hysteresis(arduino: VirtualArduino) -> None:
    """LED kuralı (%20 / %30): %10 → yak, %25 → yanık kalır, %35 → söndür, %25 → sönük kalır."""
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        assert s.settle().led == 0                   # %50: kapama sınırının üstünde
        leds = []
        for volt in (0.5, 1.25, 1.75, 1.25):
            arduino.send_control({"a1_volt": volt})
            leds.append(s.settle().led)
    assert leds == [255, 255, 0, 0]


def test_switch_to_auto_applies_rule_immediately(arduino: VirtualArduino) -> None:
    """Otomatiğe geçince kural hemen uygulanır; değer iki sınırın arasındaysa çıkış korunur."""
    arduino.send_control({"a0_volt": 0.29, "a1_volt": 1.25})     # 29 °C ve %25: ikisi de arada
    port, s = start(arduino)
    with port:
        s.ok("FAN,100")
        s.ok("LED,40")
        s.ok("MODE,A")
        between = s.settle()
        s.ok("MODE,M")
        arduino.send_control({"a0_volt": 0.35})
        manual = s.settle()
        s.ok("MODE,A")
        auto = data_of(read_messages(port, 0.15))[-1]
    assert (between.mode, between.fan, between.led) == ("A", 100, 40)
    assert (manual.mode, manual.fan) == ("M", 100)               # manuelde kural çalışmaz
    assert auto.fan == 255


def test_auto_to_manual_keeps_outputs(arduino: VirtualArduino) -> None:
    """Otomatikten manuele geçince LED/fan o anki durumunda kalır; sonra elle değişir."""
    arduino.send_control({"a0_volt": 0.35})
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        s.settle()
        s.ok("MODE,M")
        kept = s.settle()
        s.ok("FAN,50")
        changed = s.settle()
    assert (kept.mode, kept.fan) == ("M", 255)
    assert changed.fan == 50


def test_thr_in_auto_applies_immediately(arduino: VirtualArduino) -> None:
    """Otomatikte yeni THR hemen uygulanır: 29 °C'de 28,5 / 25,0 kuralı fanı açar."""
    arduino.send_control({"a0_volt": 0.29})
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        before = s.settle().fan
        s.ok("THR,T,28.5,25.0")
        after = s.settle().fan
    assert (before, after) == (0, 255)


def test_thr_in_manual_is_stored_for_later(arduino: VirtualArduino) -> None:
    """Manuelde THR çıkışları değiştirmez; otomatiğe geçince yeni kural kullanılır."""
    arduino.send_control({"a1_volt": 1.75})                      # %35
    port, s = start(arduino)
    with port:
        s.ok("THR,L,40,60")
        manual = s.settle()
        s.ok("MODE,A")
        auto = s.settle()
    assert manual.led == 0
    assert auto.led == 255                                       # %35 ≤ 40 → yanar


def test_failed_sensor_keeps_rule_output(arduino: VirtualArduino) -> None:
    """Sıcaklık okunamazsa fan kuralı fanı değiştirmez (son durumda kalır)."""
    arduino.send_control({"a0_volt": 0.35})
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        s.settle()
        arduino.send_control({"a0_volt": 0.0})
        failed = s.settle()
    assert failed.temp is None and failed.fan == 255


@pytest.mark.parametrize("body, reason", [
    ("THR,T,30.0,28.0", None),
    ("THR,T,30,28", None),                   # tam sayı da ondalık sayı biçimine uyar
    ("THR,L,0,100", None),
    ("THR,T,28.0,30.0", 5),                  # açma > kapama olmalı
    ("THR,T,1.0,0.5", 5),                    # 2,0 altı
    ("THR,T,111.0,30.0", 5),                 # 110,0 üstü
    ("THR,L,30,20", 5),                      # ışıkta açma < kapama olmalı
    ("THR,L,20,101", 5),
    ("THR,X,1,2", 2),
    ("THR,T,abc,1.0", 2),
    ("THR,T,30.0", 2),
    ("THR,L,20.5,30", 2),                    # ışık tam sayı
    ("RATE,50", None),
    ("RATE,1", None),
    ("RATE,0", 5),
    ("RATE,101", 5),
    ("RATE,abc", 2),
    ("RATE,10,20", 2),
])
def test_thr_and_rate_validation(arduino: VirtualArduino, body: str, reason: int | None) -> None:
    """THR ve RATE değer denetimi (sahte Arduino `_apply_thr`, `_apply` ile aynı)."""
    port, s = start(arduino)
    with port:
        ack = s.cmd(body)
    assert ack == AckMsg(s.cmd_id, reason is None, reason)


# --- 7-8 RATE -----------------------------------------------------------------------------

def measured_rate(port, seconds: float) -> tuple[float, list[int]]:
    """Gelen $D'lerin hızı (bilgisayara varış zamanlarıyla) ve sıra numaraları."""
    arrivals, seqs = [], []
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        for _, msg in read_messages(port, 0.05):
            if isinstance(msg, DataMsg):
                arrivals.append(time.perf_counter())
                seqs.append(msg.seq)
    return (len(arrivals) - 1) / (arrivals[-1] - arrivals[0]), seqs


def check_rate(arduino: VirtualArduino, rate: int) -> float:
    """RATE komutu, ardından ölçülen hız ±%5 ve sıra numaraları kayıpsız."""
    port, s = start(arduino)
    with port:
        s.ok(f"RATE,{rate}")
        read_messages(port, 0.3)                                 # eski hızdan geçiş
        hz, seqs = measured_rate(port, RATE_WINDOW_S)
    print(f"RATE {rate}: ölçülen {hz:.2f} Hz")
    assert abs(hz - rate) <= rate * RATE_TOLERANCE, hz
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))
    return hz


@pytest.mark.parametrize("rate", [10, 20, 50, 100])
def test_rate_with_distance_measurement(arduino: VirtualArduino, rate: int) -> None:
    """7-8 (KMT-05, ARD-03): 10/20/50/100 Hz ±%5, mesafe ölçümü açıkken (100 cm)."""
    check_rate(arduino, rate)


@pytest.mark.parametrize("scenario", [{"yanki": False}, {"mesafe_cm": 390}])
def test_rate_100_worst_case_echo(arduino: VirtualArduino, scenario: dict) -> None:
    """En kötü yankı süresinde (yankı yok: 25 ms zaman aşımı; 390 cm: ≈22,6 ms) de 100 Hz ±%5."""
    arduino.send_control(scenario)
    check_rate(arduino, 100)
