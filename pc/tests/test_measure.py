"""Ölçüm araçları (G28–G31; OLC-01, OLC-02, OLC-03, OLC-04)."""
from __future__ import annotations

import time

import pytest

from panel.measure import (
    FrameMeter,
    PingMeter,
    RateMeter,
    SeriesLog,
    histogram,
    read_csv,
    summarize,
    write_csv,
)
from panel.reader import SerialWorker, start_worker, stop_worker

from .okuyucu_yardimci import FakeArduino


# --- 5-1 İstatistik (saf) ---------------------------------------------------------------------
def test_summarize_known_values() -> None:
    s = summarize([5.0, 1.0, 3.0, 2.0, 4.0])
    assert (s.n, s.min, s.mean, s.median, s.max) == (5, 1.0, 3.0, 3.0, 5.0)
    assert s.p95 == pytest.approx(4.8)            # doğrusal ara değer: 1 + 0.95 * 4


def test_summarize_p95_of_hundred() -> None:
    s = summarize(list(range(1, 101)))
    assert s.p95 == pytest.approx(95.05)
    assert s.median == pytest.approx(50.5)


def test_summarize_empty_is_none() -> None:
    assert summarize([]) is None


def test_histogram_bins() -> None:
    counts, edges = histogram([0.0, 0.5, 1.0, 1.5, 2.0, 9.9], bins=5)
    assert len(counts) == 5 and len(edges) == 6
    assert sum(counts) == 6
    assert edges[0] == 0.0 and edges[-1] == pytest.approx(9.9)


def test_histogram_empty() -> None:
    counts, edges = histogram([], bins=5)
    assert list(counts) == [] and list(edges) == []


# --- Zaman pencereli kayıt ve FPS ----------------------------------------------------------------
def test_series_log_keeps_window() -> None:
    log = SeriesLog(window_s=60.0)
    for t in range(0, 100):
        log.add(float(t), float(t))
    assert log.values()[0] == 39.0                # 99 - 60 = 39'dan eskiler atıldı
    assert len(log.items()) == 61


def test_frame_meter_fps_and_intervals() -> None:
    meter = FrameMeter()
    t = 100.0
    for _ in range(31):                           # 30 aralık × 33,3 ms ≈ 1 sn
        meter.tick(t)
        t += 1 / 30
    assert meter.fps(t - 1 / 30) == pytest.approx(30, abs=1)
    s = summarize(meter.intervals.values())
    assert s.n == 30 and s.median == pytest.approx(33.33, abs=0.1)


def test_frame_meter_no_ticks() -> None:
    assert FrameMeter().fps(5.0) == 0.0


# --- CSV (OLC-04) --------------------------------------------------------------------------------
def test_csv_round_trip(tmp_path) -> None:
    path = tmp_path / "olcum.csv"
    series = {"rtt": [(0.0, 5.25), (0.1, 6.5)], "fps": [(1.0, 30.0)]}
    write_csv(path, series, {"kaynak": "sahte Arduino (geçici)", "veri_hizi_hz": "20"})
    conditions, back = read_csv(path)
    assert conditions == {"kaynak": "sahte Arduino (geçici)", "veri_hizi_hz": "20"}
    assert back == series


# --- 5-2 RTT ölçümü (OLC-01) -------------------------------------------------------------------
def _measure_rtt(qtbot, url: str, count: int) -> PingMeter:
    worker = SerialWorker(url)
    connected = []
    worker.status.connect(connected.append)
    thread = start_worker(worker)
    try:
        qtbot.waitUntil(lambda: "BAGLI" in connected, timeout=5000)
        meter = PingMeter(worker.send_ping, count=count, interval_ms=5)
        worker.ping_reply.connect(meter.on_reply)
        with qtbot.waitSignal(meter.finished, timeout=30000):
            meter.start()
        return meter
    finally:
        stop_worker(worker, thread)


def test_ping_meter_rtt_repeatable(qtbot) -> None:
    device = FakeArduino(port=0, hello_delay_s=0.1, seed=1, latency_ms=5.0)
    device.start()
    try:
        first = _measure_rtt(qtbot, device.url, 1000)
        second = _measure_rtt(qtbot, device.url, 1000)
    finally:
        device.stop()
    a, b = summarize(first.rtts_ms), summarize(second.rtts_ms)
    assert a.n == 1000 and b.n == 1000 and first.lost == 0
    assert 5.0 <= a.median <= 25.0                # 5 ms yapay gecikme + yol
    assert abs(a.median - b.median) <= 0.2 * a.median


def test_ping_meter_counts_lost() -> None:
    """Cevap gelmeyen ping zaman aşımında kayıp sayılır, ölçüm yine biter."""
    sent = []

    def sender():
        sent.append(len(sent) + 1)
        return sent[-1], time.perf_counter()

    meter = PingMeter(sender, count=3, interval_ms=1, timeout_s=0.0)
    meter._send_next()
    meter._send_next()
    meter._send_next()
    meter._expire(time.perf_counter() + 1.0)
    assert meter.lost == 3 and meter.done()


# --- İnceleme düzeltmeleri (2026-12-17 15:20) --------------------------------------------------
def test_ping_meter_stop_and_wait() -> None:
    """Bulgu 1: cevap gelmeden ya da süresi dolmadan sonraki ping gönderilmez (kuyruk ölçülmesin)."""
    sent = []

    def sender():
        sent.append(len(sent) + 1)
        return sent[-1], time.perf_counter()

    meter = PingMeter(sender, count=5, interval_ms=1, timeout_s=10.0)
    meter._on_timer()
    meter._on_timer()
    meter._on_timer()
    assert sent == [1]                                  # ilk ping cevapsız: bekleniyor

    class Reply:
        ping_id = 1
    meter.on_reply(Reply(), time.perf_counter())
    meter._on_timer()
    assert sent == [1, 2]


def test_ping_meter_lost_ping_frees_slot() -> None:
    sent = []

    def sender():
        sent.append(len(sent) + 1)
        return sent[-1], time.perf_counter() - 5.0        # çoktan süresi dolmuş

    meter = PingMeter(sender, count=2, interval_ms=1, timeout_s=1.0)
    meter._on_timer()                                    # 1 gönderildi
    meter._on_timer()                                    # 1 kayıp → 2 gönderildi
    assert sent == [1, 2] and meter.lost == 1


# --- Ek birim testleri (G45): istatistik ve sayaçların kenar durumları -----------------------
def test_summarize_single_value() -> None:
    s = summarize([7.5])
    assert (s.n, s.min, s.mean, s.median, s.p95, s.max) == (1, 7.5, 7.5, 7.5, 7.5, 7.5)


def test_summarize_order_does_not_matter() -> None:
    assert summarize([3.0, 1.0, 2.0, 10.0]) == summarize([10.0, 2.0, 1.0, 3.0])


def test_summarize_accepts_generator() -> None:
    assert summarize(x for x in [1.0, 2.0, 3.0]).median == 2.0


def test_histogram_counts_add_up() -> None:
    counts, edges = histogram([1.0, 1.0, 2.0, 30.0, 33.0], bins=4)
    assert int(sum(counts)) == 5
    assert len(edges) == 5 and edges[0] == 1.0 and edges[-1] == 33.0


def test_series_log_without_window_keeps_everything_and_clears() -> None:
    log = SeriesLog(window_s=None)
    for t in range(1000):
        log.add(float(t), 1.0)
    assert len(log.items()) == 1000
    log.clear()
    assert log.items() == [] and log.values() == []


def test_rate_meter_empty_and_window_edges() -> None:
    meter = RateMeter()
    assert meter.rate(now=5.0) == 0.0
    for t in (3.0, 3.5, 4.0, 5.0):
        meter.add(t)
    assert meter.rate(now=5.0, window_s=2.0) == pytest.approx(3 / 2.0)   # (3, 5]: 3.0 dışarıda
    assert meter.count_between(3.0, 4.0) == 2                            # [3, 4): 3.0 ve 3.5


def test_rate_meter_refuses_window_older_than_its_memory() -> None:
    """İnceleme bulgusu 2: bellekten düşmüş varışları sayamaz; yanlış (düşük) sayı yerine hata."""
    meter = RateMeter(max_items=100)
    for i in range(300):
        meter.add(i * 0.01)                                  # 100 Hz, 3 sn
    assert meter.count_between(2.5, 3.0) == 50               # bellekte: doğru
    with pytest.raises(ValueError):
        meter.count_between(0.0, 3.0)                        # 0–2 sn düşmüş


def test_rate_meter_capacity_for() -> None:
    meter = RateMeter.for_duration(rate_hz=100, seconds=30)
    for i in range(3000):
        meter.add(i * 0.01)
    assert meter.count_between(0.0, 30.0) == 3000


# --- Veri yaşı (G62 / OLC-05): saat farkı tahmini ---------------------------------------------
from panel.measure import CLOCK_DRIFT, CLOCK_WINDOW_S, ClockSync, data_age_ms  # noqa: E402


def test_clock_sync_empty_has_no_estimate() -> None:
    assert ClockSync().estimate(now=1.0) is None


def test_clock_sync_single_sample_uses_midpoint() -> None:
    """Arduino millis'i ping'in gidiş-dönüşünün ortasında okudu varsayılır; belirsizlik RTT/2."""
    sync = ClockSync()
    sync.add(t_send=100.000, t_recv=100.010, millis=5000)
    offset, uncertainty = sync.estimate(now=100.010)
    assert offset == pytest.approx(100.005 - 5.000)
    assert uncertainty == pytest.approx(0.005)


def test_clock_sync_prefers_shortest_round_trip() -> None:
    sync = ClockSync()
    sync.add(100.000, 100.040, 5000)        # yavaş (kuyrukta beklemiş)
    sync.add(100.500, 100.502, 5501)        # hızlı
    sync.add(101.000, 101.030, 6000)
    offset, uncertainty = sync.estimate(now=101.030)
    assert offset == pytest.approx(100.501 - 5.501)
    assert uncertainty == pytest.approx(0.001 + CLOCK_DRIFT * (101.030 - 100.502))


def test_clock_sync_old_sample_loses_to_drift() -> None:
    """Saat kayması (seramik rezonatör ±%0,5) eski örneğin belirsizliğini büyütür."""
    sync = ClockSync()
    sync.add(100.000, 100.002, 5000)        # çok iyi ama 8 sn önce
    sync.add(107.990, 108.000, 12990)       # biraz daha yavaş ama taze
    offset, _ = sync.estimate(now=108.0)
    assert offset == pytest.approx(107.995 - 12.990)


def test_clock_sync_window_and_reset() -> None:
    sync = ClockSync()
    sync.add(100.0, 100.01, 5000)
    assert sync.estimate(now=100.01 + CLOCK_WINDOW_S + 0.1) is None     # çok eski örnek
    sync.add(200.0, 200.01, 1000)
    sync.reset()                                                        # kart yeniden başladı
    assert sync.estimate(now=200.01) is None


def test_data_age_from_millis_and_offset() -> None:
    """Ölçüm anı = millis + saat farkı; yaş = ekranda görünme anı − ölçüm anı."""
    offset = 95.0                                       # Arduino millis 0 ↔ bilgisayar 95,0 sn
    assert data_age_ms(millis=5000, arrival=100.010, shown=100.020, offset=offset) == pytest.approx(20.0)


def test_data_age_never_below_time_since_arrival() -> None:
    """Ölçüm varıştan önce yapılmıştır: tahmin daha küçük çıkarsa (saat farkı hatası) yaş en az
    varıştan ekrana kadar geçen süredir; negatif çıkmaz."""
    offset = 95.050                                     # hatalı: ölçümü varıştan sonraya koyar
    age = data_age_ms(millis=5000, arrival=100.010, shown=100.020, offset=offset)
    assert age == pytest.approx(10.0)
