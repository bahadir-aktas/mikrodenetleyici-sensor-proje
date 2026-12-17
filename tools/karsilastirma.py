"""Bloke eden / etmeyen okuma karşılaştırması (G35 / OLC-07).

Aynı kart (sahte ya da sanal Arduino), aynı veri hızı ve aynı süreyle programı iki kez çalıştırır:
  thread : okuma ayrı iş parçacığında (programın gerçek tasarımı, MIM-01)
  bloke  : okuma ana iş parçacığında, zamanlayıcıyla readline (bilerek yanlış)
Her çalıştırmada ekran hızı (FPS), olay döngüsü gecikmesi ve ping gidiş-dönüş süresi ölçülür.
Çıktılar (varsayılan olcumler/): karsilastirma-thread.csv, karsilastirma-bloke.csv,
karsilastirma-ozet.csv ve karsilastirma.png.

Kaynak: sahte Arduino (varsayılan) ya da `--kaynak sanal` (derlenmiş gerçek Arduino kodu sanal
Uno'da, Faz 7). Sayılar geçicidir (gerçek kart Faz 9); aradaki FARK tasarımdan gelir ve geçerlidir.
Kullanım (depo kökünde; ≈2 dakika, iki pencere sırayla açılır):
    .venv\\Scripts\\python tools\\karsilastirma.py [--sure 60] [--hiz 20] [--kaynak sanal] [--cikti olcumler]
"""
from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _sub in ("pc", "sahte_arduino", "sanal_arduino"):
    if str(ROOT / _sub) not in sys.path:
        sys.path.insert(0, str(ROOT / _sub))

import pyqtgraph as pg  # noqa: E402
import pyqtgraph.exporters  # noqa: E402,F401  (ImageExporter için açıkça yüklenmeli)
from PySide6.QtCore import QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from panel import csvio  # noqa: E402
from panel.measure import PingMeter, SeriesLog, summarize  # noqa: E402
from panel.ui.main_window import READER_BLOCKING, READER_THREAD, MainWindow  # noqa: E402
from panel.ui.panels import RATE_CHOICES  # noqa: E402
from sahte_arduino import FakeArduino  # noqa: E402

MODES = (READER_THREAD, READER_BLOCKING)
MODE_LABEL = {READER_THREAD: "QThread (önerilen)", READER_BLOCKING: "ana iş parçacığında (bloke eden)"}
MODE_COLOR = {READER_THREAD: (40, 167, 69), READER_BLOCKING: (217, 83, 79)}
DEFAULT_SECONDS = 60.0
MIN_SECONDS = 2.0              # daha kısada saniyelik FPS örneği çıkmaz, özet hesaplanamaz
DEFAULT_RATE_HZ = 20
PING_INTERVAL_MS = 50          # deney boyunca saniyede 20 ping
WARMUP_S = 0.5                 # bağlandıktan sonra ölçüme başlamadan önce
FPS_TARGET, LAG_TARGET_MS = 25, 50.0
OUT_DIR = ROOT / "olcumler"
SOURCES = ("sahte", "sanal")
SOURCE_LABEL = {"sahte": "sahte Arduino", "sanal": "sanal Arduino (derlenmiş Arduino kodu)"}
BOARD_DEFAULT_RATE_HZ = 20     # kart açılışta saniyede 20 mesaj gönderir (protokol bölüm 7)
SKETCH_DIR = ROOT / "arduino" / "sensor_panel"
PLOT_SIZE = (1200, 800)
SUMMARY_ROWS = ("fps_median", "fps_min", "frame_p95_ms", "lag_median_ms", "lag_p95_ms",
                "lag_max_ms", "rtt_median_ms", "rtt_p95_ms")


def _wait(seconds: float) -> None:
    """Olay döngüsünü çalıştırarak bekler (bloke eden modda okuma da bu sırada olur)."""
    loop = QEventLoop()
    QTimer.singleShot(int(seconds * 1000), loop.quit)
    loop.exec()


def _wait_until(condition: Callable[[], bool], timeout_s: float) -> None:
    deadline = time.perf_counter() + timeout_s
    while not condition():
        if time.perf_counter() > deadline:
            raise RuntimeError("Sahte Arduino'ya bağlanılamadı")
        _wait(0.02)


def check_source(source: str) -> None:
    if source not in SOURCES:
        raise ValueError(f"Bilinmeyen kaynak {source!r}; seçenekler: {', '.join(SOURCES)}")


@contextmanager
def open_device(source: str, rate_hz: int) -> Iterator[str]:
    """Ölçülecek kartı başlatır, bağlantı adresini verir; çıkışta durdurur.

    sahte: veri hızı başlangıçta verilir. sanal: kart 20 Hz ile açılır; başka hız gerekiyorsa
    bağlandıktan sonra arayüzden RATE gönderilir (set_rate).
    """
    check_source(source)
    if source == "sahte":
        fake = FakeArduino(port=0, rate_hz=rate_hz, hello_delay_s=0.1, seed=1)
        fake.start()
        try:
            yield fake.url
        finally:
            fake.stop()
        return
    from sanal import VirtualArduino   # Node.js + arduino-cli gerekir; yalnız sanal kaynakta yüklenir
    board = VirtualArduino(SKETCH_DIR)
    board.start()
    try:
        yield board.serial_url
    finally:
        board.close()


def set_rate(win: MainWindow, rate_hz: int) -> None:
    """Arayüzden hız seçer ve onayını bekler (bağlanınca giden kuralların onayı da beklenir)."""
    _wait_until(lambda: not win.tracker.pending(), 5.0)
    win.commands.choose_rate(rate_hz)              # seçili hız zaten buysa komut gitmez
    _wait_until(lambda: not win.tracker.pending(), 5.0)
    if win.commands.result_ok() is False:
        raise RuntimeError(f"RATE {rate_hz} uygulanamadı: {win.commands.result_text()}")


def prepare_meters(win: MainWindow) -> None:
    """Ölçüm kayıtlarını boşaltır ve 60 sn sınırını kaldırır: özet, FPS dizisi gibi bütün
    deney süresinden hesaplansın (pencerede canlı gösterim için 60 sn yeterli)."""
    for log in (win.frames.intervals, win.loop_lag.log):
        log.clear()
        log.window_s = None


def run_mode(mode: str, seconds: float, rate_hz: int, out_dir: Path, source: str = "sahte") -> dict:
    """Bir modu çalıştırır; CSV'yi yazar, özet ve zaman dizilerini döndürür."""
    with open_device(source, rate_hz) as url:
        return _run_mode_on(url, mode, seconds, rate_hz, out_dir, source)


def _run_mode_on(url: str, mode: str, seconds: float, rate_hz: int, out_dir: Path, source: str) -> dict:
    win = MainWindow(reader_mode=mode)
    win.show()
    try:
        win.connect_to(url)
        _wait_until(lambda: win.state.last is not None, 5.0)
        if source == "sanal" and rate_hz != BOARD_DEFAULT_RATE_HZ:
            set_rate(win, rate_hz)
        _wait(WARMUP_S)
        prepare_meters(win)
        fps = SeriesLog(window_s=None)

        def sample_fps() -> None:
            now = time.perf_counter()
            fps.add(now, win.frames.fps(now))

        fps_timer = QTimer()
        fps_timer.setInterval(1000)
        fps_timer.timeout.connect(sample_fps)
        meter = PingMeter(win._worker.send_ping, count=int(seconds * 1000 / PING_INTERVAL_MS),
                          interval_ms=PING_INTERVAL_MS)
        win._worker.ping_reply.connect(meter.on_reply)
        win.ping_meter = meter
        t0 = time.perf_counter()
        fps_timer.start()
        meter.start()
        _wait(seconds)
        fps_timer.stop()
        meter.stop()
        extra = {"veri_hizi_hz": str(rate_hz), "sure_s": f"{seconds:g}", "okuma_modu": MODE_LABEL[mode],
                 "kaynak": source}
        win.save_measurements(out_dir / f"karsilastirma-{mode}.csv", extra, {"fps": fps.items()})
        return _summary(fps, win, meter, t0)
    finally:
        win.close()


def _summary(fps: SeriesLog, win: MainWindow, meter: PingMeter, t0: float) -> dict:
    fps_s = summarize(fps.values())
    frame = summarize(win.frames.intervals.values())
    lag = summarize(win.loop_lag.log.values())
    rtt = summarize(meter.rtts_ms)
    return {
        "fps_median": fps_s.median, "fps_min": fps_s.min, "frame_p95_ms": frame.p95,
        "lag_median_ms": lag.median, "lag_p95_ms": lag.p95, "lag_max_ms": lag.max,
        "rtt_median_ms": rtt.median if rtt else float("nan"),
        "rtt_p95_ms": rtt.p95 if rtt else float("nan"),
        "fps_series": [(t - t0, v) for t, v in fps.items()],
        "lag_series": _per_second_p95(win.loop_lag.log.items(), t0),
    }


def _per_second_p95(items: list[tuple[float, float]], t0: float) -> list[tuple[float, float]]:
    """Ham 10 ms'lik ölçümleri saniyelik %95 değerine indirir (grafik okunur olsun)."""
    buckets: dict[int, list[float]] = {}
    for t, value in items:
        buckets.setdefault(int(t - t0), []).append(value)
    return [(second + 1.0, summarize(values).p95) for second, values in sorted(buckets.items())]


def run_comparison(seconds: float = DEFAULT_SECONDS, rate_hz: int = DEFAULT_RATE_HZ,
                   out_dir: Path = OUT_DIR, source: str = "sahte") -> dict[str, dict]:
    """İki modu sırayla çalıştırır; özet CSV'yi ve grafiği yazar."""
    if seconds < MIN_SECONDS:
        raise ValueError(f"Süre en az {MIN_SECONDS:g} sn olmalı (FPS saniyede bir örneklenir)")
    check_source(source)
    if source == "sanal" and rate_hz not in RATE_CHOICES:
        raise ValueError(f"Sanal kartta hız arayüzden seçilir; seçenekler: "
                         f"{', '.join(map(str, RATE_CHOICES))} (verilen {rate_hz})")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {mode: run_mode(mode, seconds, rate_hz, out_dir, source) for mode in MODES}
    _write_summary(out_dir / "karsilastirma-ozet.csv", results, seconds, rate_hz, source)
    _write_plot(out_dir / "karsilastirma.png", results, seconds, rate_hz, source)
    return results


def _write_summary(path: Path, results: dict[str, dict], seconds: float, rate_hz: int,
                   source: str = "sahte") -> None:
    """Türkçe Excel biçiminde (BOM, ';', ondalık virgül; panel.csvio)."""
    with open(path, "w", newline="", encoding=csvio.ENCODING) as f:
        f.write(f"# {SOURCE_LABEL[source]}, {rate_hz} Hz, her mod {seconds:g} sn; sayılar geçici\n")
        writer = csvio.writer(f)
        writer.writerow(["olcum", *MODES])
        for row in SUMMARY_ROWS:
            writer.writerow([row, *(f"{results[m][row]:.2f}".replace(".", ",") for m in MODES)])


def _write_plot(path: Path, results: dict[str, dict], seconds: float, rate_hz: int,
                source: str = "sahte") -> None:
    """İki grafik: zamana göre FPS ve olay döngüsü gecikmesi (saniyelik %95); hedef çizgileriyle."""
    pg.setConfigOptions(antialias=True, background="w", foreground="k")
    layout = pg.GraphicsLayoutWidget()
    title = f"Bloke eden / etmeyen okuma · {SOURCE_LABEL[source]} {rate_hz} Hz · her mod {seconds:g} sn"
    layout.addLabel(title, row=0, col=0)
    dash = pg.mkPen((90, 90, 90), width=1, style=Qt.PenStyle.DashLine)
    panels = (("fps_series", "Ekran hızı (FPS)", FPS_TARGET, "hedef ≥ 25", (0, 40)),
              ("lag_series", "Olay döngüsü gecikmesi, saniyelik %95 (ms)", LAG_TARGET_MS,
               "hedef ≤ 50 ms", None))
    for row, (key, label, target, target_text, y_range) in enumerate(panels, start=1):
        plot = layout.addPlot(row=row, col=0)
        plot.setLabel("left", label)
        plot.setLabel("bottom", "süre (sn)")
        plot.showGrid(x=True, y=True, alpha=0.3)
        if row == 1:
            plot.addLegend(offset=(-10, -10))          # sağ alt: FPS grafiğinde boş köşe
        for mode in MODES:
            xs, ys = zip(*results[mode][key]) if results[mode][key] else ((), ())
            plot.plot(list(xs), list(ys), pen=pg.mkPen(MODE_COLOR[mode], width=2), name=MODE_LABEL[mode])
        plot.addItem(pg.InfiniteLine(pos=target, angle=0, pen=dash, label=target_text,
                                     labelOpts={"position": 0.08, "color": (90, 90, 90)}))
        if y_range is not None:
            plot.setYRange(*y_range, padding=0)
    layout.resize(*PLOT_SIZE)
    layout.show()                                      # gösterilmeden boyut uygulanmıyor
    QApplication.processEvents()
    exporter = pg.exporters.ImageExporter(layout.scene())
    exporter.parameters()["width"] = PLOT_SIZE[0]
    exporter.export(str(path))
    layout.close()


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sure", type=float, default=DEFAULT_SECONDS, help="her mod için süre, sn")
    parser.add_argument("--hiz", type=int, default=DEFAULT_RATE_HZ, help="kartın veri hızı, Hz")
    parser.add_argument("--kaynak", choices=SOURCES, default="sahte",
                        help="sahte Arduino ya da sanal Arduino (derlenmiş Arduino kodu)")
    parser.add_argument("--cikti", type=Path, default=OUT_DIR, help="çıktı klasörü")
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    app = QApplication.instance() or QApplication(sys.argv)  # noqa: F841
    results = run_comparison(args.sure, args.hiz, args.cikti, args.kaynak)
    print(f"{'ölçüm':<16}" + "".join(f"{m:>12}" for m in MODES))
    for row in SUMMARY_ROWS:
        print(f"{row:<16}" + "".join(f"{results[m][row]:>12.1f}" for m in MODES))
    print(f"Çıktılar: {Path(args.cikti).resolve()}")


if __name__ == "__main__":
    main()
