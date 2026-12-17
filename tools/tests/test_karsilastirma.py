"""Bloke eden / etmeyen okuma karşılaştırması (G35 / OLC-07)."""
from karsilastirma import MODES, run_comparison

from panel.measure import read_csv


def test_comparison_shows_blocking_is_worse(qtbot, tmp_path) -> None:
    results = run_comparison(seconds=3.0, rate_hz=20, out_dir=tmp_path)
    thread, blocking = results["thread"], results["bloke"]
    # Önerilen tasarım hedeflerde; bloke eden açıkça kötü (aynı veri hızı, aynı süre)
    assert thread["fps_median"] >= 25
    assert thread["lag_p95_ms"] <= 50
    assert blocking["fps_median"] < thread["fps_median"] * 0.8
    assert blocking["lag_p95_ms"] > max(50.0, 3 * thread["lag_p95_ms"])
    for mode in MODES:
        conditions, series = read_csv(tmp_path / f"karsilastirma-{mode}.csv")
        assert conditions["okuyucu"] == mode and conditions["veri_hizi_hz"] == "20"
        assert series["fps"] and series["olay_dongusu_ms"] and series["rtt_ms"]
    summary = (tmp_path / "karsilastirma-ozet.csv").read_text(encoding="utf-8")
    assert "fps_median" in summary
    png = tmp_path / "karsilastirma.png"
    assert png.exists() and png.stat().st_size > 5000
