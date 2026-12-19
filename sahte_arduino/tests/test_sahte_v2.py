"""Sahte Arduino v2: protokolün Arduino tarafı (G32 / TST-01, KMT-02; faz-4b bölüm 6).

İki bölüm:
- Davranış testleri yalnız `arduino` fikstürünün verdiği porta bağlanır ve iki kez koşar:
  sahte Arduino ve gerçek Arduino kodu (sanal Arduino, Faz 7). Sensör değerleri: sahtede
  sıcaklık ≈23–26 °C, ışık ≈55–65 %; sanalda 25 °C, %50 (testler ikisine de uyar).
- Senaryo testleri sahte Arduino'ya özeldir (--senaryo).
"""
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from istemci import Client
from panel.protocol import (
    AckMsg,
    DataMsg,
    EventMsg,
    HelloMsg,
    PingReply,
    ProtocolError,
    build_command,
    build_line,
    build_ping,
    checksum,
    parse_line,
)
from sahte_arduino import SCENARIOS, FakeArduino, build_arg_parser

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def sanal_board(tmp_path_factory: pytest.TempPathFactory):
    """Gerçek Arduino kodu (arduino/sensor_panel) sanal Uno'da; modül boyunca tek köprü.
    Her yeni bağlantıda kart baştan başlar (gerçek Uno gibi), sensörler köprünün varsayılanında
    (25 °C, %50 ışık, 100 cm)."""
    sys.path.insert(0, str(REPO / "sanal_arduino"))
    from sanal import VirtualArduino

    board = VirtualArduino(REPO / "arduino" / "sensor_panel",
                           build_dir=tmp_path_factory.mktemp("sensor_panel"))
    board.start()
    yield board
    board.close()


@pytest.fixture(params=["sahte", "sanal"])
def arduino(request: pytest.FixtureRequest) -> Iterator[int]:
    """Davranış testlerinin bağlandığı port: sahte Arduino ve (Faz 7) sanal Arduino'nun seri portu.
    Aynı testlerin ikisinde de geçmesi, sahte Arduino'nun gerçek kodla birebir davrandığını gösterir."""
    if request.param == "sanal":
        yield request.getfixturevalue("sanal_board").serial_port
        return
    device = FakeArduino(port=0, hello_delay_s=0.1, seed=1)
    device.start()
    yield device.port
    device.stop()


@pytest.fixture
def connect(arduino: int) -> Iterator[Callable[[], Client]]:
    """Bağlanır, "hazırım"ı bekler; test sonunda bağlantıları kapatır."""
    clients: list[Client] = []

    def _connect() -> Client:
        client = Client(arduino)
        client.wait_hello()
        clients.append(client)
        return client

    yield _connect
    for client in clients:
        client.close()


# ======================================================================================
# Davranış (Faz 7'de yeniden kullanılır)
# ======================================================================================
def test_startup_settings(connect) -> None:
    """Protokol bölüm 7: manuel, LED/fan 0, hata yok."""
    data = connect().next_data()
    assert (data.mode, data.led, data.fan, data.err_mask) == ("M", 0, 0, 0)


def test_example_conversation_exact(connect) -> None:
    """Protokol bölüm 8'deki konuşma: aynı satırlar gönderilince aynı onay satırları gelir."""
    client = connect()

    def raw_reply(line: str, prefix: str) -> str:
        client.send(line)
        for _ in range(200):
            got = client.read_line().rstrip("\n")
            if got.startswith(prefix):
                return got
        raise AssertionError(f"{prefix} gelmedi")

    assert raw_reply("$P,1*4D", "$P,").startswith("$P,1,")
    assert raw_reply("$C,1,FAN,180*2E", "$A,") == "$A,1,OK*74"
    assert client.next_data().fan == 180
    assert raw_reply("$C,2,MODE,A*1F", "$A,") == "$A,2,OK*77"
    assert raw_reply("$C,3,LED,128*2A", "$A,") == "$A,3,ERR,6*2D"


def test_led_and_fan_applied_in_manual(connect) -> None:
    client = connect()
    assert client.command("LED", 200) == AckMsg(1, True)
    assert client.command("FAN", 90) == AckMsg(2, True)
    data = client.next_data()
    assert (data.led, data.fan) == (200, 90)


def test_ack_within_50_ms(connect) -> None:
    client = connect()
    client.next_data()
    t0 = time.perf_counter()
    client.command("LED", 1)
    assert time.perf_counter() - t0 < 0.05


@pytest.mark.parametrize(
    ("name", "values", "reason"),
    [
        ("FANN", (100,), 1),            # bilinmeyen komut
        ("RGB", (256, 0, 0), 5),        # Faz 9A M2: RGB her biri 0-255
        ("RGB", (1, 2), 2),             # üç değer olmalı
        ("RGB", (1, 2, 3, 4), 2),
        ("RGB", ("a", 0, 0), 2),
        ("BUZ", (2,), 5),               # buzzer 0 ya da 1
        ("BUZ", ("x",), 2),
        ("BUZ", (), 2),
        ("FAN", (None,), 2),            # değer boş: $C,n,FAN,
        ("FAN", (), 2),                 # değer yok
        ("FAN", ("abc",), 2),
        ("FAN", (1, 2), 2),             # fazla değer
        ("LED", ("-1",), 2),
        ("FAN", (300,), 5),
        ("LED", (256,), 5),
        ("MODE", ("X",), 2),
        ("THR", ("X", 1, 2), 2),
        ("THR", ("T", 30.0), 2),
        ("THR", ("T", "a", 28.0), 2),
        ("THR", ("T", 28.0, 30.0), 5),  # fan kuralında açma > kapama olmalı
        ("THR", ("T", 30.0, 30.0), 5),
        ("THR", ("T", 200.0, 28.0), 5),
        ("THR", ("L", 30, 20), 5),      # LED kuralında açma < kapama olmalı
        ("THR", ("L", 20, 101), 5),
        ("RATE", (0,), 5),
        ("RATE", (101,), 5),
        ("RATE", ("x",), 2),
    ],
)
def test_reject_codes(connect, name, values, reason) -> None:
    ack = connect().command(name, *values)
    assert ack == AckMsg(1, False, reason)


def test_rejected_command_changes_nothing(connect) -> None:
    client = connect()
    client.command("FAN", 300)
    client.command("THR", "T", 28.0, 30.0)
    client.command("MODE", "A")                 # kural varsayılanla (30/28) çalışmalı
    data = client.next_data()
    assert data.fan == 0                         # ≈24,5 °C ≤ 28: fan kapalı


def test_bad_checksum_reply_uses_readable_id(connect) -> None:
    ack = connect().raw_command_ack("$C,9,LED,1*00")
    assert ack == AckMsg(9, False, 3)


def test_bad_checksum_unreadable_id_replies_zero(connect) -> None:
    ack = connect().raw_command_ack("$C,,LED,1*00")
    assert ack == AckMsg(0, False, 3)


def test_too_long_command(connect) -> None:
    body = "C,12,LED," + "1" * 40
    line = f"${body}*{checksum(body)}"
    assert len(line) > 48
    ack = connect().raw_command_ack(line)
    assert ack == AckMsg(12, False, 4)


def test_manual_commands_refused_in_auto(connect) -> None:
    client = connect()
    assert client.command("MODE", "A").ok
    assert client.command("LED", 10) == AckMsg(2, False, 6)
    assert client.command("FAN", 10) == AckMsg(3, False, 6)
    assert client.command("MODE", "M").ok
    assert client.command("LED", 10).ok


def test_auto_rule_applies_immediately(connect) -> None:
    """Otomatiğe geçince kural hemen: ışık ≈60 ≤ 70 → LED 255; sıcaklık ≈24,5 ≥ 20 → fan 255."""
    client = connect()
    assert client.command("THR", "L", 70, 80).ok
    assert client.command("THR", "T", 20.0, 15.0).ok
    assert client.command("MODE", "A").ok
    data = client.next_data()
    assert (data.mode, data.led, data.fan) == ("A", 255, 255)


def test_auto_rule_turns_off_and_keeps_between(connect) -> None:
    client = connect()
    client.command("THR", "T", 20.0, 15.0)
    client.command("MODE", "A")
    assert client.next_data().fan == 255
    client.command("THR", "T", 26.0, 23.0)      # ≈24,5 arada: durum korunur
    assert client.next_data().fan == 255
    client.command("THR", "T", 40.0, 30.0)      # ≈24,5 ≤ 30: kapanır
    assert client.next_data().fan == 0
    client.command("THR", "L", 10, 20)          # ışık ≈60 ≥ 20: LED kapalı
    assert client.next_data().led == 0


def test_switch_to_manual_keeps_outputs(connect) -> None:
    client = connect()
    client.command("THR", "L", 70, 80)
    client.command("MODE", "A")
    assert client.next_data().led == 255
    client.command("MODE", "M")
    data = client.next_data()
    assert (data.mode, data.led) == ("M", 255)


def test_rate_command(connect) -> None:
    client = connect()
    assert client.command("RATE", 50).ok
    client.next_data()
    t0 = time.perf_counter()
    for _ in range(100):
        client.next_data()
    rate = 100 / (time.perf_counter() - t0)
    assert 47.5 <= rate <= 52.5


def test_rgb_and_buzzer_accepted_in_both_modes(connect) -> None:
    """Faz 9A M2: RGB ve BUZ bilgisayarın göstergesi; otomatik modda da kabul edilir."""
    client = connect()
    assert client.command("RGB", 255, 0, 0) == AckMsg(1, True)
    assert client.command("BUZ", 1) == AckMsg(2, True)
    assert client.command("MODE", "A") == AckMsg(3, True)
    assert client.command("RGB", 0, 0, 255) == AckMsg(4, True)
    assert client.command("BUZ", 0) == AckMsg(5, True)


def test_failsafe_in_manual(connect) -> None:
    """3 sn mesaj yoksa $E,20; manuelde LED/fan 0. Mesaj gelince $E,21, kapalı kalır."""
    client = connect()
    client.command("FAN", 180)
    client.command("LED", 50)
    t_last = time.perf_counter()
    client.wait_event(20, max_lines=200)
    elapsed = time.perf_counter() - t_last
    assert 2.8 <= elapsed <= 3.5
    data = client.next_data()
    assert (data.led, data.fan) == (0, 0)
    client.send(build_ping(5))
    client.wait_event(21)
    data = client.next_data()
    assert (data.led, data.fan) == (0, 0)


def test_failsafe_in_auto_keeps_rule(connect) -> None:
    client = connect()
    client.command("THR", "L", 70, 80)
    client.command("MODE", "A")
    client.wait_event(20, max_lines=200)
    assert client.next_data().led == 255


def test_failsafe_event_sent_once(connect) -> None:
    client = connect()
    client.wait_event(20, max_lines=200)
    for _ in range(30):                          # ≈1,5 sn daha: tekrar gelmemeli
        msg = client.read_msg()
        assert not (isinstance(msg, EventMsg) and msg.code == 20)


def test_regular_pings_prevent_failsafe(connect) -> None:
    client = connect()
    for i in range(8):                           # 4 sn boyunca 0,5 sn'de bir ping
        client.send(build_ping(i))
        deadline = time.perf_counter() + 0.5
        while time.perf_counter() < deadline:
            msg = client.read_msg()
            assert not isinstance(msg, EventMsg), msg


@pytest.mark.parametrize("ping_id", [65535, 65536, 1_000_000, 4_294_967_295])
def test_ping_id_full_uint32_range(connect, ping_id) -> None:
    """Bulgu (Faz 7 incelemesi): bilgisayar ping numarasını 0..4294967295 kullanır ve yeniden
    bağlanınca sıfırlamaz; uzun ölçümde 65535'i aşar. Cevap aynı numarayla gelmeli."""
    client = connect()
    client.send(build_ping(ping_id))
    reply = client.wait_for(PingReply)
    assert reply.ping_id == ping_id


def test_ping_id_above_uint32_ignored(connect) -> None:
    """4294967296 aralık dışı: cevap yok (bozuk satır gibi); sonraki ping cevaplanır."""
    client = connect()
    client.send(f"$P,4294967296*{checksum('P,4294967296')}")
    client.send(build_ping(7))
    assert client.wait_for(PingReply).ping_id == 7
    assert not any(isinstance(m, PingReply) and m.ping_id != 7 for m in client.seen)


def test_large_ping_ids_prevent_failsafe(connect) -> None:
    """65535'ten büyük numaralı ping'ler de kalp atışı sayılır: güvenli duruma geçilmez."""
    client = connect()
    for i in range(8):                           # 4 sn boyunca 0,5 sn'de bir ping
        client.send(build_ping(70_000 + i))
        deadline = time.perf_counter() + 0.5
        while time.perf_counter() < deadline:
            msg = client.read_msg()
            assert not isinstance(msg, EventMsg), msg


def test_garbage_before_dollar_not_counted_in_length(connect) -> None:
    """Uzunluk sınırı (48) son '$'dan itibaren: önündeki çöp komutu "çok uzun" yapmaz."""
    client = connect()
    body = "C,9,LED,10"
    line = "x" * 40 + f"${body}*{checksum(body)}"
    assert len(line) > 48
    assert client.raw_command_ack(line) == AckMsg(9, True)


def test_thr_temperature_uses_three_decimals(connect) -> None:
    """Faz 7 incelemesi farkı (a): sıcaklık kuralı binde bir hassasiyetle okunur, sonrası atılır;
    "30.0001" ile "30.0" eşit sayılır → açma > kapama değil → ret 5 (iki kaynakta aynı)."""
    client = connect()
    assert client.command("THR", "T", "30.0001", "30.0") == AckMsg(1, False, 5)
    assert client.command("THR", "T", "30.001", "30.0").ok


def test_only_commands_and_pings_keep_board_alive(connect) -> None:
    """Faz 7 incelemesi farkı (b): güvenli durum süresini yalnız komut ve ping yeniler. Bilgisayardan
    gelen biçimce geçerli `$H`, `$D` ve iki değerli `$P` (cevap biçimi) yenilemez."""
    client = connect()
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 2.0:          # 2 sn sessiz bekle
        client.read_msg()
    client.send(build_line("H", 1, "0.1.0"))
    client.send(build_line("D", 1, 50, 24.0, 60, 85.0, 0, 0, "M", 0))
    client.send(build_line("P", 5, 1000))
    client.wait_event(20, max_lines=200)
    assert time.perf_counter() - t0 < 3.6         # 3 sn bağlanıştan sayıldı (sayılsaydı ≈5 sn)


def test_failsafe_events_queued_under_board_lock(monkeypatch) -> None:
    """$E,20 / $E,21 durum değişimiyle aynı kilit içinde kuyruğa girer: iki iş parçacığı
    (veri turu ve gelen satır) yarışsa da olaylar bilgisayara durum sırasıyla ulaşır."""
    device = FakeArduino(port=0, hello_delay_s=0.1, seed=1)
    locked_when_sent: list[bool] = []
    real_send = device._send

    def spy(line: str) -> None:
        if line.startswith(("$E,20", "$E,21")):
            locked_when_sent.append(device._board_lock.locked())
        real_send(line)

    monkeypatch.setattr(device, "_send", spy)
    device.start()
    try:
        client = Client(device.port)
        client.wait_hello()
        client.wait_event(20, max_lines=200)
        client.send(build_ping(1))
        client.wait_event(21)
        client.close()
    finally:
        device.stop()
    assert locked_when_sent == [True, True]


def test_new_connection_resets_state(arduino: int) -> None:
    """Bağlantı yenilenince kart yeniden başlar: ayarlar başlangıç değerine döner."""
    first = Client(arduino)
    first.wait_hello()
    first.command("FAN", 100)
    first.command("RATE", 50)
    first.close()
    time.sleep(0.2)
    second = Client(arduino)
    second.wait_hello()
    data = second.next_data()
    second.close()
    assert (data.seq, data.fan) == (0, 0)


# ======================================================================================
# Senaryolar (yalnız sahte Arduino)
# ======================================================================================
@pytest.fixture
def scenario() -> Iterator[Callable[..., Client]]:
    """Verilen senaryoyla sahte Arduino başlatıp bağlanır."""
    devices: list[FakeArduino] = []
    clients: list[Client] = []

    def _start(name: str, **kwargs) -> Client:
        device = FakeArduino(port=0, hello_delay_s=0.1, seed=1, scenario=name, **kwargs)
        device.start()
        devices.append(device)
        client = Client(device.port)
        client.wait_hello()
        clients.append(client)
        return client

    yield _start
    for client in clients:
        client.close()
    for device in devices:
        device.stop()


def test_scenario_names() -> None:
    assert SCENARIOS == ("normal", "esik", "sensor_hatasi", "bozuk", "onaysiz", "kopma")
    with pytest.raises(ValueError):
        FakeArduino(port=0, scenario="yok")


def test_sensor_fault_scenario(scenario) -> None:
    """Mesafe yankısı kesilir: $E,12 bir kez, mesafe boş, maske 4, diğerleri akar; sonra $E,19."""
    client = scenario("sensor_hatasi", fault_after_s=0.3, fault_len_s=0.5)
    client.wait_event(12)
    data = client.next_data()
    assert data.dist is None and data.err_mask == 4
    assert data.temp is not None and data.light is not None
    client.wait_event(19)
    assert client.seen.count(EventMsg(12, "ECHO_TIMEOUT")) == 1
    data = client.next_data()
    assert data.dist is not None and data.err_mask == 0


def test_threshold_scenario_rises_to_35(scenario) -> None:
    client = scenario("esik", ramp_s=1.0)
    temps = [client.next_data().temp for _ in range(40)]   # ≈2 sn
    assert temps[0] < 27.0
    assert 34.5 <= temps[-1] <= 35.5
    assert max(temps) <= 35.5


def test_corrupt_scenario_every_20th_line(scenario) -> None:
    client = scenario("bozuk", corrupt_every=20)
    bad = good = 0
    while bad + good < 100:                      # yalnız veri satırları (3 sn'de $E,20 da gelir)
        line = client.read_line()
        try:
            msg = parse_line(line)
        except ProtocolError:
            bad += 1
            continue
        good += isinstance(msg, DataMsg)
    assert bad == 5 and good == 95


def test_no_ack_scenario(scenario) -> None:
    """Komutlara cevap yok (uygulanmaz da); ping cevaplanır."""
    client = scenario("onaysiz")
    client.send(build_command(1, "FAN", 200))
    deadline = time.perf_counter() + 0.6
    while time.perf_counter() < deadline:
        msg = client.read_msg()
        assert not isinstance(msg, AckMsg)
        if isinstance(msg, DataMsg):
            assert msg.fan == 0
    client.send(build_ping(3))
    assert client.wait_for(PingReply).ping_id == 3


def test_disconnect_scenario(scenario) -> None:
    client = scenario("kopma", cut_after_s=0.5)
    t0 = time.perf_counter()
    with pytest.raises(AssertionError, match="bağlantı kapandı"):
        for _ in range(100):
            client.read_line()
    assert time.perf_counter() - t0 < 1.0


def test_disconnect_scenario_accepts_reconnect() -> None:
    device = FakeArduino(port=0, hello_delay_s=0.1, scenario="kopma", cut_after_s=0.3)
    device.start()
    try:
        first = Client(device.port)
        first.wait_hello()
        while first.reader.readline():
            pass
        first.close()
        second = Client(device.port)
        assert isinstance(second.read_msg(), HelloMsg)
        second.close()
    finally:
        device.stop()


def test_scenario_command_line_option() -> None:
    assert build_arg_parser().parse_args([]).senaryo == "normal"
    assert build_arg_parser().parse_args(["--senaryo", "bozuk"]).senaryo == "bozuk"
    with pytest.raises(SystemExit):
        build_arg_parser().parse_args(["--senaryo", "yok"])


def test_set_temp_override_for_measurements() -> None:
    """Ölçüm (Faz 5, 5-3b): set_temp değeri sonraki veriden itibaren sabitler, anı döndürür."""
    device = FakeArduino(port=0, hello_delay_s=0.1, seed=1)
    device.start()
    try:
        client = Client(device.port)
        client.wait_hello()
        t0 = time.perf_counter()
        t_set = device.set_temp(77.5)
        assert t0 <= t_set <= time.perf_counter()
        temps = [client.next_data().temp for _ in range(4)]
        assert temps[-2:] == [77.5, 77.5]
        client.close()
    finally:
        device.stop()


# --- Faz 9A M2: sahte Arduino'nun RGB / buzzer durumu (veri mesajında yok; sanal kartta pinlerden) ---
def test_fake_outputs_follow_commands_and_failsafe() -> None:
    device = FakeArduino(port=0, hello_delay_s=0.1, seed=1)
    device.start()
    try:
        client = Client(device.port)
        client.wait_hello()
        assert device.outputs() == {"rgb": (0, 0, 0), "buzzer": 0}
        client.command("MODE", "A")
        client.command("RGB", 1, 2, 3)
        client.command("BUZ", 1)
        assert device.outputs() == {"rgb": (1, 2, 3), "buzzer": 1}
        client.wait_event(20, max_lines=200)             # güvenli durum: her modda kapanır
        assert device.outputs() == {"rgb": (0, 0, 0), "buzzer": 0}
        client.close()
    finally:
        device.stop()
