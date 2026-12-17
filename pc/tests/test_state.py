"""state.py testleri: halka tampon, son 60 sn penceresi, sayaçlar (G21, MIM-01 sınırlı bellek)."""
import math

import numpy as np
import pytest

from panel.protocol import DataMsg, ErrorKind
from panel.state import CAPACITY, COLUMNS, Counters, PanelState, RingBuffer


def _data(seq: int, temp: float | None = 24.0, light: int | None = 50, dist: float | None = 80.0) -> DataMsg:
    return DataMsg(seq=seq, millis=seq * 50, temp=temp, light=light, dist=dist,
                   led=0, fan=0, mode="M", err_mask=0)


# --- RingBuffer ---------------------------------------------------------------------
def test_ring_buffer_keeps_order_before_full() -> None:
    buf = RingBuffer(capacity=4, width=2)
    buf.append((1, 10))
    buf.append((2, 20))
    assert len(buf) == 2
    np.testing.assert_array_equal(buf.snapshot(), [[1, 10], [2, 20]])


def test_ring_buffer_overwrites_oldest_when_full() -> None:
    buf = RingBuffer(capacity=3, width=1)
    for i in range(1, 8):
        buf.append((i,))
    assert len(buf) == 3
    np.testing.assert_array_equal(buf.snapshot()[:, 0], [5, 6, 7])


def test_ring_buffer_memory_does_not_grow() -> None:
    """Kapasite aşılınca bellek büyümez (sınırlı tampon kuralı)."""
    buf = RingBuffer(capacity=100, width=4)
    nbytes = buf.nbytes
    for i in range(10_000):
        buf.append((i, i, i, i))
    assert buf.nbytes == nbytes
    assert len(buf) == 100


def test_ring_buffer_snapshot_is_copy() -> None:
    buf = RingBuffer(capacity=2, width=1)
    buf.append((1,))
    snap = buf.snapshot()
    snap[0, 0] = 99
    assert buf.snapshot()[0, 0] == 1


def test_ring_buffer_rejects_wrong_width() -> None:
    buf = RingBuffer(capacity=2, width=2)
    with pytest.raises(ValueError):
        buf.append((1, 2, 3))


def test_ring_buffer_clear() -> None:
    buf = RingBuffer(capacity=2, width=1)
    buf.append((1,))
    buf.clear()
    assert len(buf) == 0
    assert buf.snapshot().shape == (0, 1)


def test_capacity_is_60s_at_100hz() -> None:
    assert CAPACITY == 6000


# --- Counters -----------------------------------------------------------------------
def test_counters_no_loss_on_consecutive_seq() -> None:
    c = Counters()
    for seq in range(5):
        assert c.count_data(seq) == 0
    assert c.lost == 0 and c.received == 5


def test_counters_count_gap_as_lost() -> None:
    c = Counters()
    c.count_data(10)
    assert c.count_data(14) == 3
    assert c.lost == 3


def test_counters_seq_wrap_is_not_loss() -> None:
    """65535'ten sonra 0 kayıp değildir; 65534 -> 1 iki kayıptır."""
    c = Counters()
    c.count_data(65535)
    assert c.count_data(0) == 0
    c2 = Counters()
    c2.count_data(65534)
    assert c2.count_data(1) == 2


def test_counters_new_session_does_not_count_restart_as_loss() -> None:
    """Kart yeniden başlayınca sıra 0'dan başlar; bu kayıp sayılmaz."""
    c = Counters()
    c.count_data(500)
    c.new_session()
    assert c.count_data(0) == 0
    assert c.lost == 0


def test_counters_bad_by_kind() -> None:
    c = Counters()
    c.count_bad(ErrorKind.BAD_CHECKSUM)
    c.count_bad(ErrorKind.BAD_CHECKSUM)
    c.count_bad(ErrorKind.NO_START)
    assert c.bad == 3
    assert c.bad_by_kind == {"BAD_CHECKSUM": 2, "NO_START": 1}


def test_counters_as_dict_is_independent_copy() -> None:
    c = Counters()
    c.count_bad(ErrorKind.TOO_LONG)
    c.disconnects += 1
    d = c.as_dict()
    assert d == {"received": 0, "bad": 1, "bad_by_kind": {"TOO_LONG": 1}, "lost": 0,
                 "disconnects": 1, "unacked": 0}
    d["bad_by_kind"]["TOO_LONG"] = 99
    assert c.bad_by_kind["TOO_LONG"] == 1


# --- PanelState -------------------------------------------------------------------------
def test_panel_state_stores_samples_and_last() -> None:
    st = PanelState()
    st.on_data(_data(0, temp=23.5, light=40, dist=12.5), 100.0)
    st.on_data(_data(1, temp=None, light=41, dist=None), 100.05)
    assert st.last is not None and st.last.seq == 1
    assert st.last_arrival == 100.05
    rows = st.samples()
    assert rows.shape == (2, len(COLUMNS))
    assert COLUMNS == ("t", "temp", "light", "dist")
    np.testing.assert_array_equal(rows[0], [100.0, 23.5, 40, 12.5])
    assert rows[1, 0] == 100.05 and rows[1, 2] == 41
    assert math.isnan(rows[1, 1]) and math.isnan(rows[1, 3])  # ölçülemedi: 0 değil NaN


def test_panel_state_window_last_60s() -> None:
    st = PanelState()
    for i in range(100):                 # 0..99 sn, saniyede bir
        st.on_data(_data(i), float(i))
    win = st.window(60.0)                # son örneğe göre: 39..99 (son 60 sn, sınır dahil)
    assert win[0, 0] == 39.0 and win[-1, 0] == 99.0
    assert len(win) == 61
    win_now = st.window(10.0, now=200.0)
    assert len(win_now) == 0


def test_panel_state_window_empty() -> None:
    assert PanelState().window(60.0).shape == (0, len(COLUMNS))


def test_panel_state_mark_gap_inserts_nan_row_once() -> None:
    """Bağlantı kesintisi grafikte çizgiyle birleştirilmesin diye NaN satırı."""
    st = PanelState()
    st.mark_gap(5.0)                     # boş tamponda işaret gerekmez
    assert len(st.samples()) == 0
    st.on_data(_data(0), 1.0)
    st.mark_gap(2.0)
    st.mark_gap(3.0)                     # art arda ikinci işaret eklenmez
    rows = st.samples()
    assert len(rows) == 2
    assert rows[1, 0] == 2.0 and np.isnan(rows[1, 1:]).all()
    assert st.last is not None and st.last.seq == 0   # göstergeler etkilenmez


def test_panel_state_counters_snapshot() -> None:
    st = PanelState()
    st.on_counters({"bad": 2})
    assert st.counters == {"bad": 2}
