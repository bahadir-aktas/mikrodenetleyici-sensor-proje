"""Faz 7 M3: komut alma ve ret kodları, LED/fan, ping (adım 7-3, 7-4, 7-5; ARD-03, ARD-04, KMT-02, ILT-04).

Davranış sahte Arduino v2 ile aynı (sahte_arduino.py `_handle_line`, `_apply`): önce değer, sonra mod
denetlenir; bozuk ya da çok uzun komut satırında okunabilen komut numarasıyla (yoksa 0) ret verilir.
Otomatik kural, THR, RATE ve güvenli durum testleri: test_firmware_mod_hiz.py (M4).
"""
from __future__ import annotations

import time

import pytest

from firmware_yardimci import (command, data_of, framed, open_port, read_messages, reset_sensors, send_raw,
                               wait_ack)
from panel.protocol import AckMsg, PingReply, ProtocolError, build_ping, parse_line
from sanal import VirtualArduino

WARMUP_S = 0.6
ACK_LIMIT_MS = 50.0            # protokol 6: onay en geç 50 ms
PING_COUNT = 1000              # 7-5
# Toplama pencereleri: sanal kart gerçek zamanlıdır, makine yükündeyken benzetim birkaç yüz ms
# geri kalabilir (Faz 7 incelemesi: 462 ms görüldü). Pencereler bunu kaldıracak kadar uzun;
# süre sınırı ölçen testler (onay ≤ 50 ms) ayrı ve değişmedi.
COLLECT_S = 0.8
PING_REPLY_TIMEOUT_S = 2.0


@pytest.fixture
def arduino(firmware: VirtualArduino) -> VirtualArduino:
    """Modülün sanal kartı, sensör senaryosu varsayılanda."""
    reset_sensors(firmware)
    return firmware


def test_led_command_sets_pwm_and_data(arduino: VirtualArduino) -> None:
    """7-4: LED 128 → $A OK ≤ 50 ms, D6 PWM 128, $D'de LED 128."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        ack, elapsed_ms = command(port, framed("C,1,LED,128"))
        data = data_of(read_messages(port, COLLECT_S))
    assert ack == AckMsg(1, True, None)
    assert elapsed_ms <= ACK_LIMIT_MS, elapsed_ms
    assert arduino.query_pins()["d6_pwm"] == 128
    assert data[-1].led == 128


def test_fan_command_sets_pwm_and_direction_pin(arduino: VirtualArduino) -> None:
    """7-4: FAN 180 → D5 PWM 180, D4 LOW (L9110 INB), $D'de fan 180."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        ack, _ = command(port, framed("C,2,FAN,180"))
        data = data_of(read_messages(port, COLLECT_S))
        pins = arduino.query_pins()
    assert ack == AckMsg(2, True, None)
    assert pins["d5_pwm"] == 180 and pins["d4"] == 0
    assert data[-1].fan == 180


def test_extremes_zero_and_full(arduino: VirtualArduino) -> None:
    """0 ve 255 de geçerli (analogWrite bu değerlerde pini düz LOW/HIGH yapar)."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        assert command(port, framed("C,3,LED,255"))[0] == AckMsg(3, True, None)
        assert arduino.query_pins()["d6_pwm"] == 255
        assert command(port, framed("C,4,LED,0"))[0] == AckMsg(4, True, None)
        assert arduino.query_pins()["d6_pwm"] == 0


def too_long_command(cmd_id: int) -> str:
    """Doğrulama kodu doğru ama 48 karakteri aşan komut."""
    return framed(f"C,{cmd_id},FAN,1,{'X' * 50}")


@pytest.mark.parametrize("line, expected", [
    (framed("C,10,FANN,100"), AckMsg(10, False, 1)),             # bilinmeyen komut
    (framed("C,11,RGBX,255,0,0"), AckMsg(11, False, 1)),         # bilinmeyen komut (RGB artık var)
    (framed("C,12,FAN,"), AckMsg(12, False, 2)),                 # değer yok
    (framed("C,13,FAN,abc"), AckMsg(13, False, 2)),              # sayı değil
    (framed("C,14,FAN,1,2"), AckMsg(14, False, 2)),              # fazla değer
    (framed("C,15,fan,1"), AckMsg(15, False, 2)),                # komut adı biçimi hatalı
    (framed("C,16,MODE,X"), AckMsg(16, False, 2)),               # mod M ya da A olmalı
    ("$C,17,FAN,1*00", AckMsg(17, False, 3)),                    # doğrulama kodu tutmuyor
    ("$C,18,FAN,1", AckMsg(18, False, 3)),                       # '*' yok
    ("$C,x9,FAN,1*00", AckMsg(0, False, 3)),                     # numara okunamıyor → 0
    (too_long_command(19), AckMsg(19, False, 4)),                # 48 karakteri aşıyor
    (framed("C,20,FAN,300"), AckMsg(20, False, 5)),              # aralık dışı
    (framed("C,21,LED,256"), AckMsg(21, False, 5)),
])
def test_rejection_codes(arduino: VirtualArduino, line: str, expected: AckMsg) -> None:
    """7-3: ret kodları 1-5 (6 ayrı testte), okunabilen numarayla."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        ack, _ = command(port, line)
    assert ack == expected


def test_auto_mode_rejects_manual_commands(arduino: VirtualArduino) -> None:
    """Ret 6: otomatik modda elle LED/fan kabul edilmez; aralık dışı değerde önce 5 (değer önce denetlenir)."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        assert command(port, framed("C,30,MODE,A"))[0] == AckMsg(30, True, None)
        assert command(port, framed("C,31,LED,128"))[0] == AckMsg(31, False, 6)
        assert command(port, framed("C,32,FAN,300"))[0] == AckMsg(32, False, 5)
        mode = data_of(read_messages(port, 0.2))[-1].mode
        assert command(port, framed("C,33,MODE,M"))[0] == AckMsg(33, True, None)
        assert command(port, framed("C,34,LED,128"))[0] == AckMsg(34, True, None)
    assert mode == "A"


def test_command_sent_byte_by_byte(arduino: VirtualArduino) -> None:
    """7-3: parça parça gelen komut (her bayt ayrı, aralarda bekleme) doğru işlenir."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        for ch in framed("C,40,FAN,90") + "\n":
            port.write(ch.encode("ascii"))
            port.flush()
            time.sleep(0.003)
        ack, _ = wait_ack(port)
    assert ack == AckMsg(40, True, None)
    assert arduino.query_pins()["d5_pwm"] == 90


def test_two_commands_in_one_write_and_crlf(arduino: VirtualArduino) -> None:
    """Tek yazımda iki komut (biri \\r\\n ile) sırayla onaylanır."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        port.write((framed("C,41,LED,10") + "\r\n" + framed("C,42,LED,20") + "\n").encode("ascii"))
        first, _ = wait_ack(port)
        second, _ = wait_ack(port)
    assert (first, second) == (AckMsg(41, True, None), AckMsg(42, True, None))
    assert arduino.query_pins()["d6_pwm"] == 20


def test_garbage_before_dollar_is_dropped(arduino: VirtualArduino) -> None:
    """'$'dan önceki çöp atılır, komut yine işlenir (bilgisayar tarafıyla aynı kural)."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        ack, _ = command(port, "zz" + framed("C,43,LED,7"))
    assert ack == AckMsg(43, True, None)


def test_reader_recovers_after_too_long_line(arduino: VirtualArduino) -> None:
    """Çok uzun satırdan sonra okuyucu sıfırlanır: sıradaki komut normal işlenir."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        assert command(port, too_long_command(44))[0] == AckMsg(44, False, 4)
        assert command(port, framed("C,45,LED,9"))[0] == AckMsg(45, True, None)


def test_bad_ping_is_ignored(arduino: VirtualArduino) -> None:
    """Doğrulama kodu bozuk ping'e cevap yok (komut değil, ret kodu verilmez); sağlam ping cevaplanır."""
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        send_raw(port, "$P,7*00")
        send_raw(port, build_ping(8))
        messages = read_messages(port, COLLECT_S)
    replies = [m.ping_id for _, m in messages if isinstance(m, PingReply)]
    acks = [m for _, m in messages if isinstance(m, AckMsg)]
    assert replies == [8] and acks == []


def test_thousand_pings_all_answered(arduino: VirtualArduino) -> None:
    """7-5 (ILT-04): 1000 ping'in tamamı, aynı numarayla yanıtlanır (dur-bekle)."""
    answered = 0
    rtts = []
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        for ping_id in range(1, PING_COUNT + 1):
            sent = time.perf_counter()
            send_raw(port, build_ping(ping_id))
            deadline = sent + PING_REPLY_TIMEOUT_S
            while time.perf_counter() < deadline:
                raw = port.readline()
                try:
                    msg = parse_line(raw.decode("ascii", errors="replace"))
                except ProtocolError:
                    continue
                if isinstance(msg, PingReply) and msg.ping_id == ping_id:
                    answered += 1
                    rtts.append((time.perf_counter() - sent) * 1000)
                    break
    rtts.sort()
    print(f"ping: {answered}/{PING_COUNT}, ortanca {rtts[len(rtts) // 2]:.1f} ms, en uzun {rtts[-1]:.1f} ms")
    assert answered == PING_COUNT


def test_connect_burst_survives_echo_wait(arduino: VirtualArduino) -> None:
    """Faz 7 incelemesi bulgu 3: bağlanınca program iki THR + RATE gönderir, araya ping girer
    (5 haneli numarayla ≈84 bayt; Uno'nun alma tamponu 63 bayt). Yankı yokken kart 25 ms bekler;
    bu sırada gelen baytlar kaybolmamalı: her komut onaylanır, ping cevaplanır."""
    arduino.send_control({"yanki": False})
    lost = []
    with open_port(arduino) as port:
        read_messages(port, WARMUP_S)
        for trial in range(20):
            base = 10000 + trial * 3
            lines = [framed(f"C,{base},THR,T,30.0,28.0"), framed(f"C,{base + 1},THR,L,20,30"),
                     framed(f"C,{base + 2},RATE,20"), build_ping(70000 + trial)]
            port.write("".join(line + "\n" for line in lines).encode("ascii"))
            want = {base, base + 1, base + 2}
            got_ping = False
            deadline = time.perf_counter() + PING_REPLY_TIMEOUT_S
            while time.perf_counter() < deadline and (want or not got_ping):
                raw = port.readline()
                try:
                    msg = parse_line(raw.decode("ascii", errors="replace"))
                except ProtocolError:
                    continue
                if isinstance(msg, AckMsg) and msg.ok:
                    want.discard(msg.cmd_id)
                elif isinstance(msg, PingReply) and msg.ping_id == 70000 + trial:
                    got_ping = True
            if want or not got_ping:
                lost.append((trial, sorted(want), got_ping))
            time.sleep(0.037)                    # yazım anını yankı beklemesine göre kaydırır
    assert lost == [], lost
