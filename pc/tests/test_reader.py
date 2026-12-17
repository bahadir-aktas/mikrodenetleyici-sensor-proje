"""reader.py testleri: bağlanma, veri akışı, kalp atışı, kopma ve yeniden bağlanma (G14, G27, BAG-02/03, ILT-05)."""
import time
from collections.abc import Callable, Iterator

import pytest

from panel.protocol import HelloMsg, PingReply, encode
from panel.reader import (
    CLOSED,
    CONNECTED,
    CONNECTING,
    LINK_LOST_S,
    LOST,
    NO_HELLO_MESSAGE,
    SerialWorker,
    start_worker,
    stop_worker,
)

from .okuyucu_yardimci import FakeArduino, Recorder, ScriptServer, data_line

HELLO = (encode(HelloMsg(1, "0.1.0")) + "\n").encode()


@pytest.fixture
def run_worker(qtbot) -> Iterator[Callable[..., tuple[SerialWorker, Recorder]]]:
    """İşçiyi kendi iş parçacığında başlatır; test sonunda durdurulduğunu doğrular."""
    started = []

    def _run(url: str, **kwargs) -> tuple[SerialWorker, Recorder]:
        worker = SerialWorker(url, **kwargs)
        rec = Recorder()
        rec.connect_to(worker)
        thread = start_worker(worker)
        started.append((worker, thread))
        return worker, rec

    yield _run
    for worker, thread in started:
        assert stop_worker(worker, thread), "okuyucu iş parçacığı durmadı"


@pytest.fixture
def fake() -> Iterator[FakeArduino]:
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    yield device
    device.stop()


def test_connects_and_data_flows(qtbot, run_worker, fake: FakeArduino) -> None:
    worker, rec = run_worker(fake.url)
    qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
    assert rec.statuses[:2] == [CONNECTING, CONNECTED]
    assert rec.hellos and rec.hellos[0].proto == 1
    qtbot.waitUntil(lambda: len(rec.data) >= 10, timeout=2000)
    seqs = [m.seq for m, _ in rec.data]
    times = [t for _, t in rec.data]
    assert seqs[:10] == list(range(10))
    assert times == sorted(times)
    assert worker.state == CONNECTED


def test_counters_signal_reports_no_loss(qtbot, run_worker, fake: FakeArduino) -> None:
    _, rec = run_worker(fake.url)
    qtbot.waitUntil(lambda: any(c["received"] >= 10 for c in rec.counters), timeout=4000)
    last = rec.counters[-1]
    assert last["lost"] == 0 and last["bad"] == 0 and last["disconnects"] == 0


def test_heartbeat_ping_every_second(qtbot, run_worker, fake: FakeArduino) -> None:
    """BAĞLI iken saniyede bir $P gider; cevapları ping_reply sinyaliyle gelir."""
    _, rec = run_worker(fake.url)
    qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
    qtbot.wait(2600)
    assert 2 <= fake.pings_received <= 4
    assert rec.ping_replies and isinstance(rec.ping_replies[0][0], PingReply)
    assert fake.bad_lines == 0


def test_no_command_before_hello_and_command_after(qtbot, run_worker) -> None:
    device = FakeArduino(port=0, hello_delay_s=0.8)
    device.start()
    try:
        worker, rec = run_worker(device.url)
        qtbot.waitUntil(lambda: CONNECTING in rec.statuses, timeout=1000)
        assert worker.send_command("LED", 1) is None          # $H gelmeden gönderilmez
        assert worker.send_ping() is None
        qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
        sent = worker.send_ping()
        assert sent is not None and sent[0] >= 1 and sent[1] > 0
        assert worker.send_command("LED", 1) == 1
        assert worker.send_command("FAN", 128) == 2
        qtbot.waitUntil(lambda: device.commands_received == 2, timeout=1000)
        assert device.bad_lines == 0
    finally:
        device.stop()


def test_lost_when_device_stops_then_reconnects(qtbot, run_worker) -> None:
    """Sahte durdurulunca ≤ 2 sn'de KOPTU; yeniden açılınca kendiliğinden BAĞLI (BAG-03)."""
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    port = device.port
    _, rec = run_worker(device.url)
    qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
    t0 = time.perf_counter()
    device.stop()
    qtbot.waitUntil(lambda: LOST in rec.statuses, timeout=int(LINK_LOST_S * 1000) + 500)
    assert time.perf_counter() - t0 <= LINK_LOST_S + 0.5
    device2 = FakeArduino(port=port, hello_delay_s=0.1)
    device2.start()
    try:
        qtbot.waitUntil(lambda: rec.statuses.count(CONNECTED) == 2, timeout=8000)
        assert len(rec.hellos) == 2
        n = len(rec.data)
        qtbot.waitUntil(lambda: len(rec.data) >= n + 5, timeout=2000)
        qtbot.waitUntil(lambda: rec.counters[-1]["disconnects"] == 1, timeout=1500)
        assert rec.counters[-1]["lost"] == 0      # yeniden başlayan sıra kayıp sayılmaz
    finally:
        device2.stop()


def test_lost_when_line_goes_silent(qtbot, run_worker) -> None:
    """Bağlantı açık ama 2 sn hiç geçerli mesaj yok -> KOPTU."""
    server = ScriptServer([(0.05, HELLO), (0.0, (data_line(0) + "\n").encode())]).start()
    try:
        _, rec = run_worker(server.url, retry_s=30.0)
        qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
        t0 = time.perf_counter()
        qtbot.waitUntil(lambda: LOST in rec.statuses, timeout=4000)
        elapsed = time.perf_counter() - t0
        assert LINK_LOST_S - 0.3 <= elapsed <= LINK_LOST_S + 0.5
    finally:
        server.stop()


def test_no_hello_gives_error_and_closes(qtbot, run_worker) -> None:
    device = FakeArduino(port=0, hello_delay_s=5.0)
    device.start()
    try:
        _, rec = run_worker(device.url)
        qtbot.waitUntil(lambda: CLOSED in rec.statuses, timeout=4500)
        assert rec.errors == [NO_HELLO_MESSAGE]
        assert CONNECTED not in rec.statuses
    finally:
        device.stop()


def test_open_error_gives_turkish_message_and_closes(qtbot, run_worker) -> None:
    _, rec = run_worker("COM199")
    qtbot.waitUntil(lambda: CLOSED in rec.statuses, timeout=3000)
    assert len(rec.errors) == 1 and "bulunamadı" in rec.errors[0]


def test_incompatible_protocol_warns_but_stays_connected(qtbot, run_worker) -> None:
    """ILT-05: $H sürümü 1 değilse uyarı verilir."""
    device = FakeArduino(port=0, hello_delay_s=0.1, hello_proto=2)
    device.start()
    try:
        _, rec = run_worker(device.url)
        qtbot.waitUntil(lambda: bool(rec.errors), timeout=3000)
        assert "Uyumsuz protokol" in rec.errors[0]
        qtbot.waitUntil(lambda: len(rec.data) >= 3, timeout=2000)
        assert rec.statuses[-1] == CONNECTED
    finally:
        device.stop()


def test_bad_lines_counted_and_split_lines_joined(qtbot, run_worker) -> None:
    """Bozuk satır sayılır; iki parçada gelen satır birleştirilir."""
    line1 = (data_line(1) + "\n").encode()
    script = [(0.05, HELLO),
              (0.0, (data_line(0) + "\n").encode()),
              (0.0, b"$D,bozuk*00\n"),
              (0.0, line1[:10]), (0.15, line1[10:]),     # okuma zaman aşımından uzun ara
              (0.0, (data_line(3) + "\n").encode())]     # 1 kayıp (2)
    server = ScriptServer(script).start()
    try:
        _, rec = run_worker(server.url, retry_s=30.0)
        qtbot.waitUntil(lambda: len(rec.data) == 3, timeout=3000)
        assert [m.seq for m, _ in rec.data] == [0, 1, 3]
        qtbot.waitUntil(lambda: rec.counters and rec.counters[-1]["received"] == 3, timeout=1500)
        last = rec.counters[-1]
        assert last["bad"] == 1 and last["bad_by_kind"] == {"BAD_CHECKSUM": 1}
        assert last["lost"] == 1
    finally:
        server.stop()


def test_garbage_before_hello_is_ignored(qtbot, run_worker) -> None:
    """Kart açılırken gelen çöp sayılmaz; $H beklenir."""
    server = ScriptServer([(0.05, b"\x00\xffbootloader\n"), (0.05, HELLO)]).start()
    try:
        _, rec = run_worker(server.url, retry_s=30.0)
        qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
        qtbot.waitUntil(lambda: bool(rec.counters), timeout=1500)
        assert rec.counters[-1]["bad"] == 0
    finally:
        server.stop()


def test_stop_is_quick_when_connected(qtbot, fake: FakeArduino) -> None:
    worker = SerialWorker(fake.url)
    rec = Recorder()
    rec.connect_to(worker)
    thread = start_worker(worker)
    qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
    t0 = time.perf_counter()
    assert stop_worker(worker, thread)
    assert time.perf_counter() - t0 < 0.5
    qtbot.waitUntil(lambda: rec.statuses[-1] == CLOSED, timeout=1000)
    assert worker.send_command("LED", 1) is None
