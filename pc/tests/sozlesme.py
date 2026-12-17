"""Ortak sözleşme testi: sahte, sanal ve gerçek Arduino aynı ölçütle denenir (G16).

Faz 2 sahte Arduino ile (socket://...), Faz 7 sanal Arduino ile, Faz 9 gerçek kartla
(ör. "COM3") aynı run_contract fonksiyonu çağrılır. Ölçüt (faz-2 bölüm 6):
bağlan -> 3 sn içinde $H -> n $D hatasız çözülüyor -> sıra numaraları ardışık
-> 10 ping'in hepsi yanıtlı -> ölçülen hız 20 ± 1 Hz.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import serial

from panel.protocol import (
    PROTOCOL_VERSION,
    DataMsg,
    HelloMsg,
    PingReply,
    ProtocolError,
    build_ping,
    parse_line,
    seq_gap,
)

BAUD = 115200
HELLO_TIMEOUT_S = 3.0          # protokol bölüm 6: "hazırım" en çok 3 sn
READ_TIMEOUT_S = 0.5           # tek satır okuma zaman aşımı
PING_COUNT = 10
PING_WAIT_S = 1.0              # veri bitince geciken ping cevapları için bekleme
EXPECTED_RATE_HZ = 20.0
RATE_TOLERANCE_HZ = 1.0


@dataclass
class ContractResult:
    """Sözleşme testinin sonucu; problems boşsa geçti."""

    problems: list[str] = field(default_factory=list)
    hello: HelloMsg | None = None
    data_count: int = 0
    bad_count: int = 0
    lost_count: int = 0
    pings_sent: int = 0
    pings_answered: int = 0
    rate_hz: float = 0.0
    max_rtt_ms: float = 0.0

    @property
    def ok(self) -> bool:
        """Tüm ölçütler sağlandı mı."""
        return not self.problems


def _read_line(port: serial.SerialBase) -> str | None:
    """Bir satır okur; zaman aşımında None."""
    raw = port.readline()
    if not raw:
        return None
    return raw.decode("ascii", errors="replace")


def _wait_hello(port: serial.SerialBase, result: ContractResult) -> bool:
    """$H bekler; öncesindeki satırlar (açılış çöpü) yok sayılır."""
    deadline = time.perf_counter() + HELLO_TIMEOUT_S
    while time.perf_counter() < deadline:
        line = _read_line(port)
        if line is None:
            continue
        try:
            msg = parse_line(line)
        except ProtocolError:
            continue
        if isinstance(msg, HelloMsg):
            result.hello = msg
            if msg.proto != PROTOCOL_VERSION:
                result.problems.append(f"$H protokol sürümü {msg.proto}, beklenen {PROTOCOL_VERSION}")
            return True
    result.problems.append(f"$H {HELLO_TIMEOUT_S:.0f} sn içinde gelmedi")
    return False


def run_contract(url: str, n: int = 100, expected_rate_hz: float = EXPECTED_RATE_HZ) -> ContractResult:
    """url'deki cihaza bağlanıp sözleşmeyi dener (url: socket://host:port ya da COM3)."""
    result = ContractResult()
    ping_target = min(PING_COUNT, n)          # veri sayısından fazla ping gönderilemez
    ping_every = max(1, n // PING_COUNT)
    sent_at: dict[int, float] = {}
    arrivals: list[float] = []
    prev_seq: int | None = None
    data_deadline = time.perf_counter() + HELLO_TIMEOUT_S + 2.0 * n / expected_rate_hz + 2.0

    with serial.serial_for_url(url, baudrate=BAUD, timeout=READ_TIMEOUT_S) as port:
        if not _wait_hello(port, result):
            return result
        reply_deadline: float | None = None
        while True:
            now = time.perf_counter()
            if result.data_count >= n and reply_deadline is None:
                reply_deadline = now + PING_WAIT_S
            if reply_deadline is not None and (now > reply_deadline or result.pings_answered == result.pings_sent):
                break
            if now > data_deadline:
                result.problems.append(f"süre doldu: {result.data_count}/{n} veri mesajı geldi")
                break
            line = _read_line(port)
            if line is None:
                continue
            try:
                msg = parse_line(line)
            except ProtocolError as exc:
                result.bad_count += 1
                result.problems.append(f"bozuk satır: {line.strip()!r} ({exc})")
                continue
            if isinstance(msg, DataMsg) and result.data_count < n:
                arrivals.append(time.perf_counter())
                if prev_seq is not None:
                    result.lost_count += seq_gap(prev_seq, msg.seq)
                prev_seq = msg.seq
                result.data_count += 1
                if result.data_count % ping_every == 0 and result.pings_sent < ping_target:
                    result.pings_sent += 1
                    sent_at[result.pings_sent] = time.perf_counter()
                    port.write((build_ping(result.pings_sent) + "\n").encode("ascii"))
            elif isinstance(msg, PingReply) and msg.ping_id in sent_at:
                rtt_ms = (time.perf_counter() - sent_at.pop(msg.ping_id)) * 1000
                result.max_rtt_ms = max(result.max_rtt_ms, rtt_ms)
                result.pings_answered += 1

    if result.lost_count:
        result.problems.append(f"sıra numaralarında {result.lost_count} kayıp")
    if result.pings_answered < ping_target:
        result.problems.append(f"ping: {result.pings_answered}/{ping_target} yanıtlandı")
    if len(arrivals) >= 2:
        result.rate_hz = (len(arrivals) - 1) / (arrivals[-1] - arrivals[0])
    if abs(result.rate_hz - expected_rate_hz) > RATE_TOLERANCE_HZ:
        result.problems.append(f"hız {result.rate_hz:.2f} Hz, beklenen {expected_rate_hz:.0f} ± {RATE_TOLERANCE_HZ:.0f}")
    return result
