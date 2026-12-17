"""Dayanıklılık testi (G44 yarısı / GOS-05, TST-03): program uzun süre çalışınca yavaşlıyor mu,
bellek büyüyor mu, bağlantı kopuyor mu?

Program (QThread okuyucu) sahte Arduino'ya bağlanır, veri kaydı ("Veriyi kaydet") açık çalışır.
Her saniye ekran hızı (FPS), her sample_s saniyede bir satır: FPS (aralıktaki en düşük),
olay döngüsü %95, Python belleği (tracemalloc), işlem belleği, ölçülen veri hızı, kayıp/bozuk
mesaj, kayıt satırı. Bellek sabitliği, ısınmadan sonraki örneklere uydurulan doğrunun eğimiyle
(MB/dk) değerlendirilir. Sonuç olcumler/dayaniklilik.csv (Türkçe Excel biçimi).

Kullanım (depo kökünden):
    .venv\\Scripts\\python tools/dayaniklilik.py                 (30 dk, 20 Hz)
    .venv\\Scripts\\python tools/dayaniklilik.py --sure 300 --hiz 50

Sayılar sahte Arduino ile; gerçek kart ve fanla 30 dk Faz 9'da (TST-03 kabulü).
"""
from __future__ import annotations

import argparse
import ctypes
import math
import os
import sys
import tempfile
import time
import tracemalloc
from datetime import datetime
from pathlib import Path

from karsilastirma import FPS_TARGET, OUT_DIR, _wait, _wait_until
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from panel import csvio
from panel.measure import SeriesLog, summarize
from panel.reader import CONNECTED
from panel.ui.main_window import MainWindow
from panel.ui.panels import RATE_CHOICES
from sahte_arduino import FakeArduino

DEFAULT_SECONDS = 30 * 60.0
DEFAULT_RATE_HZ = 20
DEFAULT_SAMPLE_S = 10.0
WARMUP_FRACTION = 0.15            # eğim hesabında baştaki bu kısım atlanır (önbellekler dolarken)
PY_SLOPE_LIMIT = 0.05             # MB/dk: Python belleği (30 dk'da ≤ 1,5 MB)
PROC_SLOPE_LIMIT = 0.5            # MB/dk: işlem belleği (Qt/çizim önbellekleri dahil; 30 dk'da ≤ 15 MB)
COLUMNS = ("zaman_dk", "fps_en_az", "olay_dongusu_p95_ms", "python_bellek_mb", "islem_bellek_mb",
           "veri_hizi_hz", "kayip_mesaj", "bozuk_mesaj", "kayit_satiri")


# --- Bellek ---------------------------------------------------------------------------------------
class _MemoryCounters(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t)]


def process_memory_mb() -> float:
    """İşlemin özel belleği (MB). Windows: GetProcessMemoryInfo; Linux: /proc; yoksa NaN."""
    if sys.platform == "win32":
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        ok = kernel32.K32GetProcessMemoryInfo(ctypes.c_void_p(kernel32.GetCurrentProcess()),
                                              ctypes.byref(counters), counters.cb)
        return counters.PrivateUsage / 2**20 if ok else math.nan
    statm = Path("/proc/self/statm")
    if statm.exists():
        return int(statm.read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    return math.nan


def memory_slope_mb_per_min(samples: list[tuple[float, float]]) -> float | None:
    """(saniye, MB) örneklerine en küçük kareler doğrusu; eğim MB/dk. 2'den az örnekte None."""
    points = [(t, v) for t, v in samples if not math.isnan(v)]
    if len(points) < 2:
        return None
    n = len(points)
    mean_t = sum(t for t, _ in points) / n
    mean_v = sum(v for _, v in points) / n
    var = sum((t - mean_t) ** 2 for t, _ in points)
    if var == 0:
        return None
    cov = sum((t - mean_t) * (v - mean_v) for t, v in points)
    return cov / var * 60.0


# --- Çalıştırma -----------------------------------------------------------------------------------
def run_endurance(seconds: float = DEFAULT_SECONDS, sample_s: float = DEFAULT_SAMPLE_S,
                  rate_hz: int = DEFAULT_RATE_HZ, out_dir: Path = OUT_DIR,
                  progress=None) -> dict:
    """Çalıştırır; {"rows": [...], "summary": {...}} döndürür, out_dir/dayaniklilik.csv yazar."""
    if rate_hz not in RATE_CHOICES:
        raise ValueError(f"Veri hızı {', '.join(map(str, RATE_CHOICES))} Hz'den biri olmalı: {rate_hz}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    device = FakeArduino(port=0, rate_hz=rate_hz, hello_delay_s=0.1, seed=1)
    device.start()
    win = MainWindow()
    win.show()
    rows: list[dict] = []
    fps_log = SeriesLog(window_s=None)
    tracemalloc.start()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            win.connect_to(device.url)
            _wait_until(lambda: win.state.last is not None, 5.0)
            _wait_until(lambda: not win.tracker.pending(), 5.0)
            if rate_hz != DEFAULT_RATE_HZ:
                win.commands.choose_rate(rate_hz)
                _wait_until(lambda: not win.tracker.pending(), 5.0)
            win.start_recording(Path(tmp) / "veri.csv")
            t0 = time.perf_counter()
            last_row_at = t0

            def sample_fps() -> None:
                now = time.perf_counter()
                fps_log.add(now, win.frames.fps(now))

            fps_timer = QTimer()
            fps_timer.setInterval(1000)
            fps_timer.timeout.connect(sample_fps)
            fps_timer.start()
            connected_throughout = True
            while True:
                _wait(sample_s)
                now = time.perf_counter()
                connected_throughout &= win._status == CONNECTED
                interval_fps = [v for t, v in fps_log.items() if last_row_at < t <= now]
                last_row_at = now
                lag = summarize(win.loop_lag.log.values())
                counters = win.state.counters or {}
                rows.append({
                    "zaman_dk": (now - t0) / 60.0,
                    "fps_en_az": min(interval_fps) if interval_fps else math.nan,
                    "olay_dongusu_p95_ms": lag.p95 if lag else math.nan,
                    "python_bellek_mb": tracemalloc.get_traced_memory()[0] / 2**20,
                    "islem_bellek_mb": process_memory_mb(),
                    "veri_hizi_hz": win.data_rate.rate(now),
                    "kayip_mesaj": counters.get("lost", 0),
                    "bozuk_mesaj": counters.get("bad", 0),
                    "kayit_satiri": win.recorder.count if win.recorder else 0,
                })
                if progress is not None:
                    progress(rows[-1])
                if now - t0 >= seconds - 1e-6:
                    break
            fps_timer.stop()
            disconnects = (win.state.counters or {}).get("disconnects", 0)
            recorded = win.recorder.count if win.recorder else 0
            win.stop_recording()
        finally:
            tracemalloc.stop()
            win.close()
            device.stop()
    summary = _summarize(rows, fps_log, disconnects, connected_throughout, recorded, seconds, rate_hz)
    _write_csv(out_dir / "dayaniklilik.csv", rows, summary)
    return {"rows": rows, "summary": summary}


def _summarize(rows, fps_log, disconnects, connected, recorded, seconds, rate_hz) -> dict:
    skip = WARMUP_FRACTION * rows[-1]["zaman_dk"] if rows else 0.0
    steady = [r for r in rows if r["zaman_dk"] >= skip] or rows
    py_slope = memory_slope_mb_per_min([(r["zaman_dk"] * 60, r["python_bellek_mb"]) for r in steady])
    proc_slope = memory_slope_mb_per_min([(r["zaman_dk"] * 60, r["islem_bellek_mb"]) for r in steady])
    fps = summarize(fps_log.values())
    summary = {
        "sure_dk": seconds / 60.0, "hiz_hz": rate_hz,
        "fps_ortanca": fps.median if fps else math.nan, "fps_min": fps.min if fps else math.nan,
        "python_egim_mb_dk": py_slope, "islem_egim_mb_dk": proc_slope,
        "python_bellek_ilk_son": (steady[0]["python_bellek_mb"], steady[-1]["python_bellek_mb"]),
        "islem_bellek_ilk_son": (steady[0]["islem_bellek_mb"], steady[-1]["islem_bellek_mb"]),
        "kopma": disconnects, "bagli_kaldi": connected,
        "kayip_mesaj": rows[-1]["kayip_mesaj"] if rows else 0,
        "bozuk_mesaj": rows[-1]["bozuk_mesaj"] if rows else 0,
        "kayit_satiri": recorded,
    }
    summary["fps_tamam"] = summary["fps_min"] >= FPS_TARGET
    summary["bellek_tamam"] = (py_slope is not None and py_slope <= PY_SLOPE_LIMIT
                               and (proc_slope is None or proc_slope <= PROC_SLOPE_LIMIT))
    summary["tamam"] = (summary["fps_tamam"] and summary["bellek_tamam"]
                        and disconnects == 0 and connected)
    return summary


def _fmt(value) -> str:
    if isinstance(value, float):
        return "" if math.isnan(value) else f"{value:.2f}".replace(".", ",")
    return str(value)


def _slope_text(value: float | None) -> str:
    return "—" if value is None else f"{value:+.3f}".replace(".", ",")


def summary_text(s: dict) -> str:
    return (f"{s['sure_dk']:.1f} dk, {s['hiz_hz']} Hz · FPS ortanca {s['fps_ortanca']:.0f}, en az "
            f"{s['fps_min']:.0f} · bellek eğimi Python {_slope_text(s['python_egim_mb_dk'])} MB/dk, "
            f"işlem {_slope_text(s['islem_egim_mb_dk'])} MB/dk · kopma {s['kopma']} · kayıp "
            f"{s['kayip_mesaj']} · bozuk {s['bozuk_mesaj']} · kayıt {s['kayit_satiri']} satır · "
            f"{'TAMAM' if s['tamam'] else 'HEDEF DIŞI'}")


def _write_csv(path: Path, rows: list[dict], summary: dict) -> None:
    with open(path, "w", newline="", encoding=csvio.ENCODING) as f:
        f.write(f"# tarih: {datetime.now().isoformat(timespec='seconds')}\n")
        f.write("# sahte Arduino, veri kaydı açık; sayılar geçici (gerçek kart + fan Faz 9)\n")
        f.write(f"# hedefler: FPS >= {FPS_TARGET}; bellek eğimi Python <= {PY_SLOPE_LIMIT:g}, işlem <= "
                f"{PROC_SLOPE_LIMIT:g} MB/dk (baştaki %{WARMUP_FRACTION * 100:g} ısınma atlanır); "
                f"kopma 0\n")
        f.write(f"# sonuç: {summary_text(summary)}\n")
        writer = csvio.writer(f)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow([_fmt(row[c]) for c in COLUMNS])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Uzun süreli çalışma testi (sahte Arduino)")
    parser.add_argument("--sure", type=float, default=DEFAULT_SECONDS, help="süre (sn), varsayılan 1800")
    parser.add_argument("--hiz", type=int, default=DEFAULT_RATE_HZ, choices=RATE_CHOICES, help="veri hızı (Hz)")
    parser.add_argument("--aralik", type=float, default=DEFAULT_SAMPLE_S, help="örnek aralığı (sn)")
    parser.add_argument("--cikti", type=Path, default=OUT_DIR, help="çıktı klasörü")
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841

    def progress(row: dict) -> None:
        print(f"{row['zaman_dk']:5.1f} dk · FPS en az {row['fps_en_az']:.0f} · Python "
              f"{row['python_bellek_mb']:.1f} MB · işlem {row['islem_bellek_mb']:.1f} MB · kayıt "
              f"{row['kayit_satiri']}", flush=True)

    result = run_endurance(args.sure, args.aralik, args.hiz, args.cikti, progress)
    print(summary_text(result["summary"]))
    print(f"CSV: {args.cikti / 'dayaniklilik.csv'}")
    return 0 if result["summary"]["tamam"] else 1


if __name__ == "__main__":
    sys.exit(main())
