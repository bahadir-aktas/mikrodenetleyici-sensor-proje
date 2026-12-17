"""Yazma güvenliği (MIM-04): iki iş parçacığından komut + okuyucunun ping'leri karışmaz."""
import threading

from panel.reader import CONNECTED, SerialWorker, start_worker, stop_worker

from .okuyucu_yardimci import FakeArduino, Recorder

N_PER_THREAD = 500


def test_concurrent_commands_and_pings_arrive_intact(qtbot) -> None:
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    # heartbeat_s çok küçük: okuyucu her turda ping yollar, komutlarla yarışır
    worker = SerialWorker(device.url, heartbeat_s=0.001)
    rec = Recorder()
    rec.connect_to(worker)
    thread = start_worker(worker)
    try:
        qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
        ids: list[int | None] = []
        ids_lock = threading.Lock()

        def sender(name: str) -> None:
            for i in range(N_PER_THREAD):
                cmd_id = worker.send_command(name, i % 256)
                with ids_lock:
                    ids.append(cmd_id)

        pings: list[tuple[int, float] | None] = []

        def pinger() -> None:
            for _ in range(N_PER_THREAD):
                pings.append(worker.send_ping())

        senders = [threading.Thread(target=sender, args=(n,)) for n in ("FAN", "LED")]
        senders.append(threading.Thread(target=pinger))
        for t in senders:
            t.start()
        for t in senders:
            t.join()
        assert None not in ids and None not in pings
        assert sorted(ids) == list(range(1, 2 * N_PER_THREAD + 1))   # numaralar tekil
        qtbot.waitUntil(lambda: device.commands_received == 2 * N_PER_THREAD, timeout=5000)
        qtbot.waitUntil(lambda: device.pings_received >= N_PER_THREAD, timeout=5000)
        assert device.bad_lines == 0
    finally:
        assert stop_worker(worker, thread)
        device.stop()


def test_last_write_is_taken_before_writing() -> None:
    """Gönderim anı yazmadan önce alınır: cevabın varış anı ondan önce düşemez (RTT eksi olmaz)."""
    import time

    from panel.connection import SafeWriter

    class Port:
        write_started = None

        def write(self, data):
            self.write_started = time.perf_counter()
            time.sleep(0.005)

    port = Port()
    writer = SafeWriter(port)
    writer.write_line("$P,1*4D")
    assert writer.last_write <= port.write_started
