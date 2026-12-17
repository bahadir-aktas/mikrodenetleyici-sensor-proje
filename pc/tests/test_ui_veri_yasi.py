"""Veri yaşı (G62 / OLC-05): sensör ölçümü → ekranda görünme. Saat farkı ping cevaplarındaki
millis ile tahmin edilir (kalp atışı ping'leri de örnek verir)."""
import pytest

from panel.measure import summarize
from panel.protocol import DataMsg, HelloMsg
from panel.reader import CLOSED, CONNECTED, SerialWorker, start_worker, stop_worker
from panel.ui.main_window import MainWindow

CONNECT_MS = 3000


def _data(seq: int, millis: int) -> DataMsg:
    return DataMsg(seq, millis, 23.5, 61, 87.4, 0, 0, "M", 0)


def test_age_waits_for_clock_sync(win: MainWindow) -> None:
    win.timer.stop()
    win.on_data(_data(1, 5000), 100.010)
    win._measure_text_at = float("-inf")
    win.refresh(now=100.020)
    assert win.data_age.values() == []                   # saat farkı bilinmeden yaş ölçülmez
    assert win.measure_panel.text("age") == "—"          # bağlı değil
    win._status = CONNECTED
    win._measure_text_at = float("-inf")
    win.refresh(now=100.030)
    assert "saat eşitleniyor" in win.measure_panel.text("age")
    win._status = CLOSED


def test_age_of_every_new_message_recorded_once(win: MainWindow) -> None:
    win.timer.stop()
    win.on_clock_sample(100.000, 100.010, 4995)          # ölçüm anı ↔ millis: 100,005 ↔ 4,995
    win.on_data(_data(1, 5000), 100.012)                 # ölçüm 100,010'da
    win.on_data(_data(2, 5005), 100.017)                 # ölçüm 100,015'te
    win.refresh(now=100.030)
    assert win.data_age.values() == pytest.approx([20.0, 15.0])
    win.refresh(now=100.060)                             # yeni mesaj yok: tekrar sayılmaz
    assert len(win.data_age.values()) == 2
    win._measure_text_at = float("-inf")
    win.refresh(now=100.070)
    text = win.measure_panel.text("age")
    assert "ortanca" in text and "±" in text


def test_hello_resets_clock_sync(win: MainWindow) -> None:
    win.timer.stop()
    win.on_clock_sample(100.000, 100.010, 4995)
    win.on_hello(HelloMsg(1, "1.0.0"))                   # kart yeniden başladı: millis sıfırlandı
    win.on_data(_data(1, 10), 100.5)
    win.refresh(now=100.6)
    assert win.data_age.values() == []


def test_age_in_measurement_csv(tmp_path, win: MainWindow) -> None:
    from panel.measure import read_csv

    win.timer.stop()
    win.on_clock_sample(100.000, 100.010, 4995)
    win.on_data(_data(1, 5000), 100.012)
    win.refresh(now=100.030)
    path = tmp_path / "olcum.csv"
    win.save_measurements(path)
    _, series = read_csv(path)
    assert [v for _, v in series["veri_yasi_ms"]] == pytest.approx([20.0])


def test_worker_emits_clock_sample_for_heartbeat_ping(qtbot, start_fake) -> None:
    """Kalp atışı ping'inin cevabı (gönderim anı, varış anı, millis) olarak yayınlanır."""
    device = start_fake("normal")
    worker = SerialWorker(device.url, heartbeat_s=0.1)
    samples = []
    worker.clock_sample.connect(lambda s, r, m: samples.append((s, r, m)))
    thread = start_worker(worker)
    try:
        qtbot.waitUntil(lambda: len(samples) >= 3, timeout=CONNECT_MS)
    finally:
        stop_worker(worker, thread)
    for t_send, t_recv, millis in samples:
        assert t_send <= t_recv and t_recv - t_send < 0.5 and millis > 0


def test_end_to_end_age_positive_and_consistent_with_rtt(qtbot, win: MainWindow, start_fake) -> None:
    """OLC-05 kabulü: veri yaşı pozitif, RTT ile tutarlı (sahte Arduino 20 ms gecikmeli)."""
    win.connect_to(start_fake("normal", latency_ms=20.0).url)
    qtbot.waitUntil(lambda: len(win.data_age.values()) >= 40, timeout=CONNECT_MS + 3000)
    ages = summarize(win.data_age.values())
    assert ages.min >= 0.0
    assert 5.0 <= ages.median <= 20.0 + 33.0 + 15.0      # gecikme + bir çizim aralığı + pay
