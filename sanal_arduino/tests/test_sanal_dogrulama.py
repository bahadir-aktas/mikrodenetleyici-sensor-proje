"""Sanal Arduino (avr8js köprüsü) doğrulama testleri.

Her test, davranışı bilinen küçük bir Arduino programını gerçekten derler ve sanal Uno'da
çalıştırır. Bu testler geçmezse sanal Arduino'ya güvenilmez (faz-1-altyapi.md bölüm 8).
"""
import time

import pytest
import serial

from sanal import VirtualArduinoError

LINE_TIMEOUT_S = 3.0
SPEED_WINDOW_S = 10.0
SPEED_TOLERANCE = 0.05  # gerçek süreye göre ±%5
BOOT_DELAY_S = 0.3      # köprüdeki BOOT_DELAY_MS (önyükleyici beklemesi, kısaltılmış)


def open_serial(arduino) -> serial.SerialBase:
    """Sanal Arduino'nun seri portuna pySerial ile bağlanır (gerçek kartla aynı yol)."""
    return serial.serial_for_url(arduino.serial_url, baudrate=115200, timeout=LINE_TIMEOUT_S)


def test_1_blink_and_serial_lines(run_example) -> None:
    """D13 yanıp söner ve her saniye bir satır gelir."""
    arduino = run_example("blink_seri")
    with open_serial(arduino) as port:
        first = port.readline().decode("ascii").strip()
        second = port.readline().decode("ascii").strip()
    assert first == "TICK 0"
    assert second == "TICK 1"

    seen = set()
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and len(seen) < 2:
        seen.add(arduino.query_pins()["d13"])
        time.sleep(0.05)
    assert seen == {0, 1}


def test_2_echo_without_byte_loss(run_example) -> None:
    """Gönderilen satırlar (64 baytlıklar dahil) aynen geri gelir."""
    arduino = run_example("yankilayici")
    lines = [b"$PING*00\n", b"A" * 63 + b"\n", bytes(range(0x20, 0x5F)) + b"\n"] + [b"B" * 63 + b"\n"] * 5
    payload = b"".join(lines)
    with open_serial(arduino) as port:
        time.sleep(0.2)  # programın Serial.begin'e ulaşması için
        port.write(payload)
        received = port.read(len(payload))
    assert received == payload


def test_3_reconnect_restarts_cpu(run_example) -> None:
    """Seri porta yeniden bağlanınca işlemci baştan başlar (gerçek kartta port açılınca reset)."""
    arduino = run_example("blink_seri")
    with open_serial(arduino) as port:
        assert port.readline().decode("ascii").strip() == "TICK 0"
        assert port.readline().decode("ascii").strip() == "TICK 1"
    with open_serial(arduino) as port:
        assert port.readline().decode("ascii").strip() == "TICK 0"


def read_until(port, prefix: str, predicate, max_lines: int = 40) -> str:
    """Önekle başlayan ve koşulu sağlayan ilk satırı döndürür (yoksa son satırla hata)."""
    last = ""
    for _ in range(max_lines):
        last = port.readline().decode("ascii").strip()
        if last.startswith(prefix) and predicate(last):
            return last
    raise AssertionError(f"Beklenen satır gelmedi; son satır: {last!r}")


def parse_analog(line: str) -> tuple[int, int]:
    """'A0=51 A1=512' → (51, 512)."""
    a0_part, a1_part = line.split()
    return int(a0_part.split("=")[1]), int(a1_part.split("=")[1])


def test_3_analog_read(run_example) -> None:
    """Kontrol portundan verilen gerilimler analogRead'de doğru sayıya dönüşür (±1)."""
    arduino = run_example("analog_oku")
    cases = [(0.25, 2.5, 51, 512), (5.0, 0.0, 1023, 0)]
    with open_serial(arduino) as port:
        for a0_volt, a1_volt, a0_expected, a1_expected in cases:
            arduino.send_control({"a0_volt": a0_volt, "a1_volt": a1_volt})

            def matches(line: str, e0: int = a0_expected, e1: int = a1_expected) -> bool:
                a0, a1 = parse_analog(line)
                return abs(a0 - e0) <= 1 and abs(a1 - e1) <= 1

            read_until(port, "A0=", matches)


def test_4_pwm_values_reported(run_example) -> None:
    """analogWrite ile D5/D6'ya yazılan değerler kontrol portunda aynen görünür."""
    arduino = run_example("pwm_yaz")
    with open_serial(arduino) as port:
        time.sleep(0.2)
        for value in (0, 128, 255):
            for pin in (5, 6):
                port.write(f"{pin} {value}\n".encode("ascii"))
                assert port.readline().decode("ascii").strip() == "OK"
            pins = arduino.query_pins()
            assert pins["d5_pwm"] == value
            assert pins["d6_pwm"] == value


def test_5_ultrasonic_echo(run_example) -> None:
    """50 cm'de yankı ≈2900 µs (±%2); yankı kapatılınca 0 (zaman aşımı)."""
    arduino = run_example("yanki_olc")
    expected_us = 50 * 58
    with open_serial(arduino) as port:
        arduino.send_control({"mesafe_cm": 50, "yanki": True})
        line = read_until(port, "ECHO=", lambda s: int(s.split("=")[1]) > 0)
        measured = int(line.split("=")[1])
        assert abs(measured - expected_us) <= expected_us * 0.02, measured
        print(f"50 cm yankı süresi: {measured} µs (beklenen {expected_us})")
        arduino.send_control({"yanki": False})
        read_until(port, "ECHO=", lambda s: int(s.split("=")[1]) == 0)


def test_8_one_shot_distance_spike(run_example) -> None:
    """mesafe_sicrama_cm yalnız bir sonraki ölçümü değiştirir (filtre testi için tek örnekli sıçrama)."""
    arduino = run_example("yanki_olc")
    base_us, spike_us = 100 * 58, 50 * 58
    arduino.send_control({"mesafe_cm": 100, "yanki": True})
    with open_serial(arduino) as port:
        read_until(port, "ECHO=", lambda s: abs(int(s.split("=")[1]) - base_us) <= base_us * 0.05)
        arduino.send_control({"mesafe_sicrama_cm": 50})
        values = [int(read_until(port, "ECHO=", lambda s: True).split("=")[1]) for _ in range(8)]
    spikes = [v for v in values if abs(v - spike_us) <= spike_us * 0.05]
    normal = [v for v in values if abs(v - base_us) <= base_us * 0.05]
    assert len(spikes) == 1, values
    assert len(normal) == len(values) - 1, values


def test_7_bootloader_delay_after_connect(run_example) -> None:
    """Bağlanınca kart hemen çalışmaz (gerçek Uno'da önyükleyici beklemesi): ilk baytlar, pySerial'ın
    açılışta giriş tamponunu boşaltmasından sonra gelir; yoksa açılış satırı ($H) kaybolabilir."""
    arduino = run_example("blink_seri")
    with open_serial(arduino):
        time.sleep(BOOT_DELAY_S / 2)
        assert arduino.query_pins()["millis_sim"] == 0
        time.sleep(BOOT_DELAY_S / 2 + 0.3)
        assert arduino.query_pins()["millis_sim"] > 0


def test_invalid_control_requests_rejected(run_example) -> None:
    """Geçersiz senaryo istekleri sessizce yutulmaz, hata olarak döner."""
    arduino = run_example("blink_seri")
    for bad in ({"a0_volt": 7}, {"mesafe_cm": -1}, {"yanki": "evet"}, {"bilinmeyen": 1}, {"mesafe_sicrama_cm": 0}):
        with pytest.raises(VirtualArduinoError):
            arduino.send_control(bad)


def test_6_simulation_speed_matches_real_time(run_example) -> None:
    """Sanal millis() gerçek süreyle ±%5 içinde ilerler."""
    arduino = run_example("blink_seri")
    with open_serial(arduino):
        time.sleep(0.5)
        start_sim = arduino.query_pins()["millis_sim"]
        start_real = time.monotonic()
        time.sleep(SPEED_WINDOW_S)
        end_sim = arduino.query_pins()["millis_sim"]
        end_real = time.monotonic()
    ratio = (end_sim - start_sim) / ((end_real - start_real) * 1000)
    print(f"benzetim/gerçek hız oranı: {ratio:.3f}")
    assert abs(ratio - 1) <= SPEED_TOLERANCE
