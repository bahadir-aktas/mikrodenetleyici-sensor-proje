"""Veri hızı seçimi ve ölçülen hız (G40 / KMT-05, OLC-08), ekranda dağılım (OLC-03; Faz 5
ertelenen iş 9), bloke okuyucuda yarım satır ve uzunluk sınırı (ertelenen iş 5)."""
import time

from panel.blocking_reader import BlockingWorker
from panel.connection import SafeWriter
from panel.measure import RateMeter
from panel.protocol import DataMsg, build_line
from panel.reader import CONNECTED, MAX_PENDING_BYTES
from panel.ui.main_window import MainWindow

from .test_ui_komut import SpyWorker

CONNECT_MS = 3000
RULES = [("THR", "T", 30.0, 28.0), ("THR", "L", 20, 30)]


# --- Ölçülen hız (Qt'siz) -----------------------------------------------------------------------
def test_rate_meter_counts_messages_in_window() -> None:
    meter = RateMeter()
    for i in range(100):                          # 2 sn boyunca 50 Hz
        meter.add(10.0 + i * 0.02)
    assert abs(meter.rate(now=12.0, window_s=1.0) - 50.0) < 1.5
    assert meter.count_between(10.0, 11.0) == 50
    assert meter.rate(now=20.0, window_s=1.0) == 0.0
    assert RateMeter().rate(now=1.0) == 0.0


def test_rate_meter_memory_is_bounded() -> None:
    meter = RateMeter(max_items=100)
    for i in range(1000):
        meter.add(i * 0.001)
    assert len(meter) == 100


# --- Hız seçimi (KMT-05) ------------------------------------------------------------------------
def _spy(win: MainWindow) -> SpyWorker:
    spy = SpyWorker()
    win._worker = spy
    return spy


def test_rate_choices_and_default(win: MainWindow) -> None:
    assert win.commands.rate_choices() == [10, 20, 50, 100]
    assert win.commands.selected_rate() == 20      # protokol: varsayılan saniyede 20


def test_choosing_rate_sends_rate_command_when_connected(win: MainWindow) -> None:
    spy = _spy(win)
    win.on_status(CONNECTED)
    spy.sent.clear()
    win.commands.choose_rate(50)
    assert spy.sent == [("RATE", 50)]
    win._worker = None


def test_rate_chosen_offline_is_sent_on_connect(win: MainWindow) -> None:
    """Bağlı değilken seçilen hız saklanır ("bağlı değil" uyarısı yok), bağlanınca gider."""
    spy = _spy(win)
    win.commands.choose_rate(100)
    assert spy.sent == [] and win.commands.result_text() == ""
    win.on_status(CONNECTED)
    assert spy.sent == RULES + [("RATE", 100)]
    win._worker = None


def test_default_rate_not_sent_on_connect(win: MainWindow) -> None:
    """Kart açılışta zaten 20 Hz: gereksiz komut gönderilmez."""
    spy = _spy(win)
    win.on_status(CONNECTED)
    assert spy.sent == RULES
    win._worker = None


def test_measured_rate_shown(win: MainWindow) -> None:
    for i in range(100):
        t = 10.0 + i * 0.02
        win.on_data(DataMsg(i, i * 20, 23.5, 61, 87.4, 0, 0, "M", 0), t)
    win.refresh(now=12.0)
    text = win.measure_panel.text("rate")              # ör. "49,5 Hz (seçilen 20)"
    number, rest = text.split(" Hz ")
    assert abs(float(number.replace(",", ".")) - 50) <= 1.0 and rest == "(seçilen 20)"


def test_end_to_end_rate_change_within_5_percent(qtbot, win: MainWindow, start_fake) -> None:
    """KMT-05 kabulü: seçilen hız ölçülen mesaj hızına ±%5 içinde yansır (sahte Arduino ile)."""
    win.connect_to(start_fake("normal").url)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: not win.tracker.pending(), timeout=CONNECT_MS)
    win.commands.choose_rate(50)
    qtbot.waitUntil(lambda: win.commands.result_text() == "RATE 50 uygulandı", timeout=1000)
    qtbot.wait(300)
    t0 = time.perf_counter()
    qtbot.wait(2000)
    t1 = time.perf_counter()
    measured = win.data_rate.count_between(t0, t1) / (t1 - t0)
    assert abs(measured - 50) <= 50 * 0.05


# --- Ekranda dağılım (OLC-03) -------------------------------------------------------------------
def test_frame_interval_histogram_on_screen(win: MainWindow) -> None:
    win.timer.stop()                               # yalnız elle verilen turlar sayılsın
    for i in range(31):
        win.refresh(now=100.0 + i * 0.033)
    win._measure_text_at = float("-inf")
    win.refresh(now=100.0 + 31 * 0.033)
    counts, edges = win.measure_panel.histogram()
    assert sum(counts) == len(win.frames.intervals.values()) == 31
    assert edges[0] <= 33.0 <= edges[-1]


# --- Bloke okuyucu: yarım satır ve uzunluk sınırı (ertelenen iş 5) -----------------------------
class ChunkPort:
    """Verilen parçaları sırayla döndüren sahte port (okuma zaman aşımı yerine boş döner)."""

    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = list(chunks)
        self.written = b""
        self.read_sizes: list[int] = []

    @property
    def in_waiting(self) -> int:
        return len(self.chunks[0]) if self.chunks else 0

    def read(self, size: int) -> bytes:
        raise AssertionError("bloke okuyucu satır sonuna kadar beklemeli: readline kullanmalı")

    def readline(self, size: int = -1) -> bytes:
        """Gerçek port gibi: satır sonu, size bayt ya da zaman aşımı (parça biter) ile döner."""
        if not self.chunks:
            return b""
        chunk = self.chunks.pop(0)
        if 0 <= size < len(chunk):
            self.chunks.insert(0, chunk[size:])
            chunk = chunk[:size]
        self.read_sizes.append(size)
        return chunk

    def write(self, data: bytes) -> int:
        self.written += data
        return len(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        pass


def _blocking_worker(port: ChunkPort) -> tuple[BlockingWorker, list]:
    worker = BlockingWorker("socket://127.0.0.1:1")
    worker._port = port
    worker._writer = SafeWriter(port)
    worker.state = CONNECTED
    worker._last_valid = time.perf_counter()
    received: list = []
    worker.data.connect(lambda msg, t: received.append(msg))
    return worker, received


def test_blocking_reader_joins_split_line(qtbot) -> None:
    line = (build_line("D", 7, 350, 23.5, 61, 87.4, 0, 0, "M", 0) + "\n").encode()
    worker, received = _blocking_worker(ChunkPort([line[:10], line[10:]]))
    worker._poll()
    assert received == []                          # yarım satır bekletilir, bozuk sayılmaz
    worker._poll()
    assert [m.seq for m in received] == [7]
    assert worker._counters.bad == 0


def test_blocking_reader_limits_line_length(qtbot) -> None:
    line = (build_line("D", 8, 400, 23.5, 61, 87.4, 0, 0, "M", 0) + "\n").encode()
    port = ChunkPort([b"X" * 500 + line])
    worker, received = _blocking_worker(port)
    for _ in range(4):
        worker._poll()
    assert all(0 < size <= MAX_PENDING_BYTES for size in port.read_sizes)   # sınırlı okuma
    assert worker._counters.bad == 1               # satır sonu gelmeyen çöp atılır, bir bozuk
    assert [m.seq for m in received] == [8]        # ardından gelen satır sağlam okunur
