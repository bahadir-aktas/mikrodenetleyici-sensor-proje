"""Hız serisi (G40 / OLC-08, KMT-05; MIM-02 kabulü): 10 / 20 / 50 / 100 Hz'de ekran ve gecikmeler.

Program (QThread okuyucu) sahte ya da sanal Arduino'ya (`--kaynak sanal`: derlenmiş gerçek Arduino
kodu sanal Uno'da) bağlanır; her hız arayüzdeki seçimle (RATE komutu) ayarlanır, kısa ısınmadan
sonra aynı süre ölçülür: ölçülen veri hızı, ekran hızı (FPS), olay döngüsü gecikmesi, ping
gidiş-dönüş süresi. Sonuç tek CSV'de (Türkçe Excel biçimi).

Kullanım (depo kökünden):
    .venv\\Scripts\\python tools/hiz_serisi.py               (her hız 10 sn; olcumler/hiz-serisi.csv)
    .venv\\Scripts\\python tools/hiz_serisi.py --sure 30 --kaynak sanal --cikti olcumler

Sayılar geçicidir; gerçek kartla yeniden ölçülür (Faz 9).
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from karsilastirma import (
    BOARD_DEFAULT_RATE_HZ,
    FPS_TARGET,
    LAG_TARGET_MS,
    MIN_SECONDS,
    OUT_DIR,
    PING_INTERVAL_MS,
    SOURCE_LABEL,
    SOURCES,
    WARMUP_S,
    _wait,
    _wait_until,
    check_source,
    open_device,
    prepare_meters,
    set_rate,
)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from panel import csvio
from panel.measure import PingMeter, RateMeter, SeriesLog, summarize
from panel.ui.main_window import MainWindow

RATES = (10, 20, 50, 100)
DEFAULT_SECONDS = 10.0
RATE_TOLERANCE = 0.05            # KMT-05: seçilen hız ölçülene ±%5
COLUMNS = ("secilen_hz", "olculen_hz", "fps_median", "fps_min", "lag_p95_ms", "rtt_median_ms",
           "rtt_p95_ms")


def run_series(rates=RATES, seconds: float = DEFAULT_SECONDS, out_dir: Path = OUT_DIR,
               source: str = "sahte") -> list[dict]:
    """Her hızda bir ölçüm; satırları döndürür ve out_dir/hiz-serisi.csv'ye yazar."""
    if seconds < MIN_SECONDS:
        raise ValueError(f"Ölçüm süresi en az {MIN_SECONDS:g} sn olmalı (saniyelik FPS örneği için)")
    check_source(source)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open_device(source, BOARD_DEFAULT_RATE_HZ) as url:
        win = MainWindow()
        win.show()
        try:
            win.connect_to(url)
            _wait_until(lambda: win.state.last is not None, 5.0)
            _wait_until(lambda: not win.tracker.pending(), 5.0)      # bağlanınca giden kurallar
            rows = [_measure_rate(win, rate, seconds) for rate in rates]
        finally:
            win.close()
    _write_csv(out_dir / "hiz-serisi.csv", rows, seconds, source)
    return rows


def _measure_rate(win: MainWindow, rate: int, seconds: float) -> dict:
    set_rate(win, rate)
    _wait(WARMUP_S)
    prepare_meters(win)
    win.data_rate = RateMeter.for_duration(rate, seconds)   # varsayılan bellek 100 Hz'de ≈20 sn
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
    t0 = time.perf_counter()
    fps_timer.start()
    meter.start()
    _wait(seconds)
    t1 = time.perf_counter()
    fps_timer.stop()
    meter.stop()
    win._worker.ping_reply.disconnect(meter.on_reply)
    fps_s = summarize(fps.values())
    lag = summarize(win.loop_lag.log.values())
    rtt = summarize(meter.rtts_ms)
    return {
        "secilen_hz": rate,
        "olculen_hz": win.data_rate.count_between(t0, t1) / (t1 - t0),
        "fps_median": fps_s.median, "fps_min": fps_s.min,
        "lag_p95_ms": lag.p95,
        "rtt_median_ms": rtt.median if rtt else float("nan"),
        "rtt_p95_ms": rtt.p95 if rtt else float("nan"),
    }


def _write_csv(path: Path, rows: list[dict], seconds: float, source: str = "sahte") -> None:
    with open(path, "w", newline="", encoding=csvio.ENCODING) as f:
        f.write(f"# tarih: {datetime.now().isoformat(timespec='seconds')}\n")
        f.write(f"# {SOURCE_LABEL[source]}, her hız {seconds:g} sn; sayılar geçici (gerçek kart Faz 9)\n")
        f.write(f"# hedefler: ekran >= {FPS_TARGET} FPS, olay döngüsü %95 <= {LAG_TARGET_MS:g} ms, "
                f"ölçülen hız seçilene ±%{RATE_TOLERANCE * 100:g}\n")
        writer = csvio.writer(f)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow([str(row[c]) if c == "secilen_hz" else f"{row[c]:.2f}".replace(".", ",")
                             for c in COLUMNS])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="10/20/50/100 Hz hız serisi (sahte ya da sanal Arduino)")
    parser.add_argument("--sure", type=float, default=DEFAULT_SECONDS, help="her hızın süresi (sn)")
    parser.add_argument("--kaynak", choices=SOURCES, default="sahte",
                        help="sahte Arduino ya da sanal Arduino (derlenmiş Arduino kodu)")
    parser.add_argument("--cikti", type=Path, default=OUT_DIR, help="çıktı klasörü")
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841
    rows = run_series(seconds=args.sure, out_dir=args.cikti, source=args.kaynak)
    for row in rows:
        ok = row["fps_median"] >= FPS_TARGET and \
            abs(row["olculen_hz"] - row["secilen_hz"]) <= row["secilen_hz"] * RATE_TOLERANCE
        print(f"{row['secilen_hz']:>3} Hz: ölçülen {row['olculen_hz']:.1f} Hz · "
              f"FPS ortanca {row['fps_median']:.0f} (en az {row['fps_min']:.0f}) · "
              f"olay döngüsü %95 {row['lag_p95_ms']:.1f} ms · ping ortanca {row['rtt_median_ms']:.1f} ms"
              f" · {'TAMAM' if ok else 'HEDEF DIŞI'}")
    print(f"CSV: {args.cikti / 'hiz-serisi.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
