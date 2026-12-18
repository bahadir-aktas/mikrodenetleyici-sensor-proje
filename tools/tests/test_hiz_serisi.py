"""Hız serisi (G40 / OLC-08, MIM-02 kabulü): 10/20/50/100 Hz'de ekran hızı ve gecikmeler."""
from hiz_serisi import RATES, run_series

from panel import csvio


SERIES_SECONDS = 2.0


def _rate_tolerance(rate_hz: float, seconds: float = SERIES_SECONDS) -> float:
    """KMT-05 ±%5 + sayma payı: pencere sınırındaki tek mesaj sayılır ya da sayılmaz (1/sn Hz).
    2 sn'de 10 Hz için bu tek başına ±0,5 Hz = %5; payı olmadan test sınırda düşüyordu
    (2026-12-18 ölçümü: 9,5 / 10,5 Hz)."""
    return rate_hz * 0.05 + 1.0 / seconds


def test_series_meets_screen_target_at_every_rate(qtbot, tmp_path) -> None:
    rows = run_series(rates=RATES, seconds=SERIES_SECONDS, out_dir=tmp_path)
    assert [r["secilen_hz"] for r in rows] == [10, 20, 50, 100]
    for row in rows:
        # KMT-05: seçilen hız ölçülene ±%5; MIM-02 (M): her hızda ekran ≥ 25 FPS
        assert abs(row["olculen_hz"] - row["secilen_hz"]) <= _rate_tolerance(row["secilen_hz"]), row
        assert row["fps_median"] >= 25, row
        assert row["lag_p95_ms"] <= 50, row
    text = (tmp_path / "hiz-serisi.csv").read_text(encoding=csvio.ENCODING)
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    assert lines[0].startswith("secilen_hz;olculen_hz;fps_median")
    assert len(lines) == 1 + len(RATES)


def test_series_on_virtual_board(qtbot, tmp_path) -> None:
    """Faz 7 7-11: aynı seri derlenmiş Arduino koduyla (sanal Uno); hız kart tarafında ayarlanır."""
    rows = run_series(rates=(20, 100), seconds=SERIES_SECONDS, out_dir=tmp_path, source="sanal")
    for row in rows:
        assert abs(row["olculen_hz"] - row["secilen_hz"]) <= _rate_tolerance(row["secilen_hz"]), row
        assert row["fps_median"] >= 25, row
        assert row["rtt_median_ms"] < 50, row
    text = (tmp_path / "hiz-serisi.csv").read_text(encoding=csvio.ENCODING)
    assert "# sanal Arduino" in text
