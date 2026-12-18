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
    # Göreli kıyas: bloke okuyucunun %95'i beklemelerin 50 ms veri aralığına denk gelişine göre
    # 44–90 ms oynar; mutlak "> 50 ms" sınırı boşta bile düşürüyordu (2026-12-18: 43,8 ms).
    assert blocking["lag_p95_ms"] > 3 * thread["lag_p95_ms"]
    for mode in MODES:
        conditions, series = read_csv(tmp_path / f"karsilastirma-{mode}.csv")
        assert conditions["okuyucu"] == mode and conditions["veri_hizi_hz"] == "20"
        assert series["fps"] and series["olay_dongusu_ms"] and series["rtt_ms"]
    summary = (tmp_path / "karsilastirma-ozet.csv").read_text(encoding="utf-8")
    assert summary.startswith("﻿")                         # Türkçe Excel: BOM, ';', virgül
    assert any(line.startswith("fps_median;") and "," in line for line in summary.splitlines())
    png = tmp_path / "karsilastirma.png"
    assert png.exists() and png.stat().st_size > 5000


def test_comparison_rejects_too_short_duration(tmp_path) -> None:
    """Bulgu 2: çok kısa süre anlaşılır hatayla reddedilir (özet hesaplanamazdı)."""
    import pytest
    with pytest.raises(ValueError):
        run_comparison(seconds=0.5, rate_hz=20, out_dir=tmp_path)


def test_meters_keep_whole_run(qtbot) -> None:
    """Bulgu 2: deneyde kayıtlar 60 sn ile sınırlanmaz (FPS dizisiyle aynı süreyi kapsar)."""
    from karsilastirma import prepare_meters
    from panel.ui.main_window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    prepare_meters(win)
    assert win.frames.intervals.window_s is None and win.loop_lag.log.window_s is None
    win.close()


def test_comparison_on_virtual_board(qtbot, tmp_path) -> None:
    """Faz 7 7-11: karşılaştırma derlenmiş Arduino koduyla (sanal Uno) da aynı sonucu verir."""
    results = run_comparison(seconds=3.0, rate_hz=20, out_dir=tmp_path, source="sanal")
    thread, blocking = results["thread"], results["bloke"]
    assert thread["fps_median"] >= 25 and thread["lag_p95_ms"] <= 50
    assert blocking["fps_median"] < thread["fps_median"] * 0.8
    conditions, _ = read_csv(tmp_path / "karsilastirma-thread.csv")
    assert conditions["kaynak"] == "sanal"
    summary = (tmp_path / "karsilastirma-ozet.csv").read_text(encoding="utf-8")
    assert "# sanal Arduino" in summary


def test_unknown_source_rejected(tmp_path) -> None:
    import pytest
    with pytest.raises(ValueError):
        run_comparison(seconds=3.0, rate_hz=20, out_dir=tmp_path, source="gercek")


def test_virtual_source_rejects_rate_not_in_choices(qtbot, tmp_path) -> None:
    """İnceleme bulgusu: sanal kartın hızı arayüzden seçilir (10/20/50/100); başka hız anlaşılır
    hatayla, kart başlatılmadan reddedilir (önceden 'ValueError: 30 is not in list')."""
    import pytest
    with pytest.raises(ValueError, match="10, 20, 50, 100"):
        run_comparison(seconds=3.0, rate_hz=30, out_dir=tmp_path, source="sanal")
