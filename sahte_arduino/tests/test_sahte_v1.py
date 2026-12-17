"""Sahte Arduino v1 testleri (TST-01 temel; ILT-01..04 sahte tarafı)."""
import socket
import time

import pytest

from panel.protocol import DataMsg, HelloMsg, Message, PingReply, build_command, build_ping, parse_line
from sahte_arduino import FakeArduino, build_arg_parser

READ_TIMEOUT_S = 3.0


class Client:
    """Testler için basit TCP istemcisi: satır okur, satır yazar."""

    def __init__(self, port: int) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=READ_TIMEOUT_S)
        self.reader = self.sock.makefile("r", encoding="ascii", newline="\n")

    def read_line(self) -> str:
        """Bir satır okur; bağlantı kapandıysa test başarısız."""
        line = self.reader.readline()
        assert line, "bağlantı kapandı"
        return line

    def read_msg(self) -> Message:
        """Bir satır okuyup çözer."""
        return parse_line(self.read_line())

    def send(self, line: str) -> None:
        """Satırı satır sonuyla gönderir."""
        self.sock.sendall((line + "\n").encode("ascii"))

    def close(self) -> None:
        """Bağlantıyı kapatır."""
        self.reader.close()
        self.sock.close()


def wait_hello(client: Client) -> HelloMsg:
    """İlk mesaj "hazırım" olmalı."""
    msg = client.read_msg()
    assert isinstance(msg, HelloMsg)
    return msg


def test_hello_after_default_delay() -> None:
    """Bağlanınca 1,5 ± 0,3 sn sonra $H,1,0.1.0 gelir (kartın yeniden başlaması)."""
    device = FakeArduino(port=0)
    device.start()
    try:
        t0 = time.perf_counter()
        client = Client(device.port)
        hello = wait_hello(client)
        elapsed = time.perf_counter() - t0
        client.close()
    finally:
        device.stop()
    assert hello == HelloMsg(proto=1, fw="0.1.0")
    assert 1.2 <= elapsed <= 1.8


def test_hundred_data_messages_valid_and_consecutive(fake: FakeArduino) -> None:
    """100 $D hatasız çözülür, sıra no 0'dan ardışık, değerler beklenen bantta."""
    client = Client(fake.port)
    wait_hello(client)
    msgs = [client.read_msg() for _ in range(100)]
    client.close()
    assert all(isinstance(m, DataMsg) for m in msgs)
    assert [m.seq for m in msgs] == list(range(100))
    assert all(23.0 <= m.temp <= 26.0 for m in msgs)
    assert all(55 <= m.light <= 65 for m in msgs)
    assert all(80.0 <= m.dist <= 90.0 for m in msgs)
    assert all(m.mode == "M" and m.led == 0 and m.fan == 0 and m.err_mask == 0 for m in msgs)
    millis = [m.millis for m in msgs]
    assert millis == sorted(millis)


def test_rate_is_20_hz(fake: FakeArduino) -> None:
    """Gönderim hızı 20 ± 1 Hz (100 mesaj üzerinden)."""
    client = Client(fake.port)
    wait_hello(client)
    client.read_msg()
    t0 = time.perf_counter()
    for _ in range(100):
        client.read_msg()
    rate = 100 / (time.perf_counter() - t0)
    client.close()
    assert 19.0 <= rate <= 21.0


def test_ping_is_answered(fake: FakeArduino) -> None:
    """Ping'e aynı numarayla, millis ile hemen cevap verilir."""
    client = Client(fake.port)
    wait_hello(client)
    client.send(build_ping(42))
    for _ in range(10):
        msg = client.read_msg()
        if isinstance(msg, PingReply):
            break
    else:
        pytest.fail("ping cevabı gelmedi")
    client.close()
    assert msg.ping_id == 42 and msg.millis >= 0


def test_bad_lines_are_counted(fake: FakeArduino) -> None:
    """Bozuk gelen satırlar sayılır, sağlamlar sayılmaz."""
    client = Client(fake.port)
    wait_hello(client)
    client.send("$P,1*00")          # yanlış doğrulama kodu
    client.send("garbage")          # $ yok
    client.send(build_ping(7))      # sağlam
    for _ in range(20):
        if isinstance(client.read_msg(), PingReply):
            break
    client.close()
    assert fake.bad_lines == 2


def test_reconnect_restarts(fake: FakeArduino) -> None:
    """Bağlantı kopup yeniden gelince kart yeniden başlamış gibi: yeni $H, sıra no 0."""
    first = Client(fake.port)
    wait_hello(first)
    for _ in range(5):
        first.read_msg()
    first.close()
    time.sleep(0.2)
    second = Client(fake.port)
    wait_hello(second)
    msg = second.read_msg()
    second.close()
    assert isinstance(msg, DataMsg) and msg.seq == 0


def test_latency_option_delays_ping_reply() -> None:
    """Gecikme seçeneği cevabı geciktirir (ölçüm testleri için)."""
    device = FakeArduino(port=0, hello_delay_s=0.1, latency_ms=100)
    device.start()
    try:
        client = Client(device.port)
        wait_hello(client)
        t0 = time.perf_counter()
        client.send(build_ping(3))
        while not isinstance(client.read_msg(), PingReply):
            pass
        elapsed = time.perf_counter() - t0
        client.close()
    finally:
        device.stop()
    assert elapsed >= 0.1


def test_latency_does_not_lower_rate() -> None:
    """Gecikme yalnız teslimi geciktirir; hız 20 ± 1 Hz kalır, sıra bozulmaz."""
    device = FakeArduino(port=0, hello_delay_s=0.1, latency_ms=100, jitter_ms=30, seed=2)
    device.start()
    try:
        client = Client(device.port)
        wait_hello(client)
        client.read_msg()
        t0 = time.perf_counter()
        msgs = [client.read_msg() for _ in range(60)]
        rate = 60 / (time.perf_counter() - t0)
        client.close()
    finally:
        device.stop()
    assert 19.0 <= rate <= 21.0
    seqs = [m.seq for m in msgs]
    assert seqs == list(range(seqs[0], seqs[0] + 60))


def test_endless_line_is_dropped_and_counted(fake: FakeArduino) -> None:
    """Satır sonu gelmeyen uzun girdi birikmez: atılır, bir bozuk satır sayılır."""
    client = Client(fake.port)
    wait_hello(client)
    client.sock.sendall(b"X" * 5000)
    client.send("")                 # uzun girdinin sonu
    client.send(build_ping(9))
    for _ in range(20):
        msg = client.read_msg()
        if isinstance(msg, PingReply):
            break
    else:
        pytest.fail("ping cevabı gelmedi")
    client.close()
    assert msg.ping_id == 9
    assert fake.bad_lines == 1


def test_command_line_options() -> None:
    """Komut satırı: --port, --gecikme, --titreme, --hiz."""
    args = build_arg_parser().parse_args(["--port", "7790", "--gecikme", "5", "--titreme", "2", "--hiz", "50"])
    assert (args.port, args.gecikme, args.titreme, args.hiz) == (7790, 5.0, 2.0, 50.0)
    defaults = build_arg_parser().parse_args([])
    assert defaults.port == 7777 and defaults.hiz == 20.0


def test_good_lines_pings_and_commands_are_counted(fake: FakeArduino) -> None:
    """Sağlam satırlar, ping ve komutlar ayrı sayılır (bilgisayar tarafı testleri için)."""
    client = Client(fake.port)
    wait_hello(client)
    client.send(build_command(1, "LED", 1))
    client.send(build_ping(5))
    client.send("garbage")
    for _ in range(20):
        if isinstance(client.read_msg(), PingReply):
            break
    client.close()
    assert fake.good_lines == 2
    assert fake.pings_received == 1
    assert fake.commands_received == 1
    assert fake.bad_lines == 1


def test_hello_protocol_version_option() -> None:
    """Uyumsuz sürüm denemesi için "hazırım"daki protokol sürümü değiştirilebilir."""
    device = FakeArduino(port=0, hello_delay_s=0.05, hello_proto=2)
    device.start()
    try:
        client = Client(device.port)
        assert wait_hello(client).proto == 2
        client.close()
    finally:
        device.stop()
