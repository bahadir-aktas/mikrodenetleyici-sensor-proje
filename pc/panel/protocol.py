"""Seri haberleşme protokolü v1: satır çözücü ve mesaj oluşturucular.

Tek kaynak: docs/protokol.md. Mesaj biçimi burada değiştirilmez; değişiklik
önce belgeye yazılır. Bu modül yalnız metinle çalışır (port, soket, zaman yok),
bu yüzden bilgisayar programı, sahte Arduino ve testler ortak kullanır.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Union

# --- Sabitler (docs/protokol.md bölüm 2, 5, 6) ---------------------------------
PROTOCOL_VERSION = 1
START_CHAR = "$"
CHECKSUM_CHAR = "*"
FIELD_SEP = ","
LINE_END = "\n"
MAX_LINE_FROM_ARDUINO = 80   # Arduino -> bilgisayar en uzun mesaj
MAX_LINE_TO_ARDUINO = 48     # bilgisayar -> Arduino en uzun mesaj (komut)

SEQ_MODULO = 65536           # $D sıra numarası 0..65535, sonra 0
CMD_ID_MIN = 1               # komut numarası 1..65535, sonra 1
CMD_ID_MAX = 65535
UINT32_MAX = 4_294_967_295   # millis ve ping numarası üst sınırı
PWM_MAX = 255
LIGHT_MAX = 100
TEMP_MIN, TEMP_MAX = 2.0, 110.0
DIST_MIN, DIST_MAX = 2.0, 400.0
DATA_FIELD_COUNT = 9

# Sensör hata maskesi bitleri
ERR_TEMP = 1
ERR_LIGHT = 2
ERR_DIST = 4
ERR_MASK_MAX = ERR_TEMP | ERR_LIGHT | ERR_DIST

MODE_MANUAL = "M"
MODE_AUTO = "A"
MODES = (MODE_MANUAL, MODE_AUTO)

# Onay ret kodları
REASON_UNKNOWN_COMMAND = 1
REASON_BAD_VALUE = 2
REASON_BAD_CHECKSUM = 3
REASON_TOO_LONG = 4
REASON_OUT_OF_RANGE = 5
REASON_AUTO_MODE = 6
REASONS = range(REASON_UNKNOWN_COMMAND, REASON_AUTO_MODE + 1)

# Olay kodları ve adları
EVENT_NAMES: dict[int, str] = {
    10: "TEMP_FAIL",
    11: "LIGHT_FAIL",
    12: "ECHO_TIMEOUT",
    19: "SENSOR_OK",
    20: "FAILSAFE_ON",
    21: "FAILSAFE_OFF",
}

_INT_RE = re.compile(r"[0-9]+")
_FLOAT_RE = re.compile(r"[0-9]+(\.[0-9]+)?")
_HEX2_RE = re.compile(r"[0-9A-F]{2}")
_VERSION_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
_NAME_RE = re.compile(r"[A-Z][A-Z_]*")


# --- Hata -----------------------------------------------------------------------
class ErrorKind(Enum):
    """Reddedilen satırın nedeni (bozuk mesaj sayacı türe göre ayrılabilir)."""

    NO_START = "satırda '$' yok"
    NO_STAR = "satırda '*' yok"
    BAD_CHECKSUM = "doğrulama kodu tutmuyor"
    TOO_LONG = "mesaj çok uzun"
    BAD_FIELDS = "değer sayısı, türü ya da aralığı hatalı"
    UNKNOWN_TYPE = "bilinmeyen mesaj türü"


class ProtocolError(ValueError):
    """Protokole uymayan satır. kind: neden, line: gelen satır."""

    def __init__(self, kind: ErrorKind, line: str, detail: str = "") -> None:
        self.kind = kind
        self.line = line
        message = f"Bozuk mesaj ({kind.value})"
        if detail:
            message += f": {detail}"
        super().__init__(message)


# --- Mesaj türleri -----------------------------------------------------------------
@dataclass(frozen=True)
class HelloMsg:
    """$H: Arduino hazır; protokol ve yazılım sürümü."""

    proto: int
    fw: str


@dataclass(frozen=True)
class DataMsg:
    """$D: veri. Ölçülemeyen değer None (0 değil)."""

    seq: int
    millis: int
    temp: float | None
    light: int | None
    dist: float | None
    led: int
    fan: int
    mode: str
    err_mask: int

    @property
    def temp_error(self) -> bool:
        """Sıcaklık sensöründe hata var mı."""
        return bool(self.err_mask & ERR_TEMP)

    @property
    def light_error(self) -> bool:
        """Işık sensöründe hata var mı."""
        return bool(self.err_mask & ERR_LIGHT)

    @property
    def dist_error(self) -> bool:
        """Mesafe sensöründe hata var mı."""
        return bool(self.err_mask & ERR_DIST)


@dataclass(frozen=True)
class AckMsg:
    """$A: komut onayı. ok=False ise reason ret kodudur."""

    cmd_id: int
    ok: bool
    reason: int | None = None


@dataclass(frozen=True)
class EventMsg:
    """$E: olay / hata bildirimi."""

    code: int
    name: str


@dataclass(frozen=True)
class PingRequest:
    """$P (bilgisayardan): "orada mısın?"."""

    ping_id: int


@dataclass(frozen=True)
class PingReply:
    """$P (Arduino'dan): ping cevabı ve o anki millis."""

    ping_id: int
    millis: int


@dataclass(frozen=True)
class CommandMsg:
    """$C (bilgisayardan): komut. Değerler metin kalır; denetimi Arduino yapar."""

    cmd_id: int
    name: str
    values: tuple[str, ...]


Message = Union[HelloMsg, DataMsg, AckMsg, EventMsg, PingRequest, PingReply, CommandMsg]


# --- Doğrulama kodu ------------------------------------------------------------------
def checksum(body: str) -> str:
    """'$' ile '*' arasındaki metnin XOR'u, iki haneli büyük harf onaltılık."""
    x = 0
    for ch in body:
        x ^= ord(ch)
    return f"{x:02X}"


# --- Çözücü ---------------------------------------------------------------------------
class _FieldError(Exception):
    """Alan denetimi hatası (iç kullanım; ProtocolError'a çevrilir)."""


def _int(text: str, low: int, high: int) -> int:
    """Boş olmayan, aralıkta, yalnız ASCII rakamlı tam sayı."""
    if not _INT_RE.fullmatch(text):
        raise _FieldError(f"tam sayı değil: {text!r}")
    value = int(text)
    if not low <= value <= high:
        raise _FieldError(f"aralık dışı: {value}")
    return value


def _opt_int(text: str, low: int, high: int) -> int | None:
    """Boşsa None, değilse aralıkta tam sayı."""
    return None if text == "" else _int(text, low, high)


def _opt_float(text: str, low: float, high: float) -> float | None:
    """Boşsa None, değilse noktalı ondalık ve aralıkta."""
    if text == "":
        return None
    if not _FLOAT_RE.fullmatch(text):
        raise _FieldError(f"ondalık sayı değil: {text!r}")
    value = float(text)
    if not low <= value <= high:
        raise _FieldError(f"aralık dışı: {value}")
    return value


def _count(fields: list[str], *allowed: int) -> None:
    """Değer sayısını denetler."""
    if len(fields) not in allowed:
        raise _FieldError(f"değer sayısı {len(fields)}, beklenen {allowed}")


def _parse_hello(f: list[str]) -> HelloMsg:
    """$H değerleri: protokol sürümü, yazılım sürümü."""
    _count(f, 2)
    if not _VERSION_RE.fullmatch(f[1]):
        raise _FieldError(f"yazılım sürümü hatalı: {f[1]!r}")
    return HelloMsg(proto=_int(f[0], 0, UINT32_MAX), fw=f[1])


def _parse_data(f: list[str]) -> DataMsg:
    """$D değerleri: 9 alan, belgedeki sıra ve aralıklarla."""
    _count(f, DATA_FIELD_COUNT)
    if f[7] not in MODES:
        raise _FieldError(f"mod hatalı: {f[7]!r}")
    return DataMsg(
        seq=_int(f[0], 0, SEQ_MODULO - 1),
        millis=_int(f[1], 0, UINT32_MAX),
        temp=_opt_float(f[2], TEMP_MIN, TEMP_MAX),
        light=_opt_int(f[3], 0, LIGHT_MAX),
        dist=_opt_float(f[4], DIST_MIN, DIST_MAX),
        led=_int(f[5], 0, PWM_MAX),
        fan=_int(f[6], 0, PWM_MAX),
        mode=f[7],
        err_mask=_int(f[8], 0, ERR_MASK_MAX),
    )


def _parse_ack(f: list[str]) -> AckMsg:
    """$A değerleri: numara,OK ya da numara,ERR,ret kodu."""
    _count(f, 2, 3)
    cmd_id = _int(f[0], 0, CMD_ID_MAX)   # 0: numarası okunamayan bozuk komut
    if f[1] == "OK" and len(f) == 2:
        return AckMsg(cmd_id=cmd_id, ok=True, reason=None)
    if f[1] == "ERR" and len(f) == 3:
        return AckMsg(cmd_id=cmd_id, ok=False,
                      reason=_int(f[2], REASONS.start, REASONS.stop - 1))
    raise _FieldError(f"onay biçimi hatalı: {f!r}")


def _parse_event(f: list[str]) -> EventMsg:
    """$E değerleri: olay kodu ve ona ait ad."""
    _count(f, 2)
    code = _int(f[0], 0, UINT32_MAX)
    if EVENT_NAMES.get(code) != f[1]:
        raise _FieldError(f"olay kodu ile adı uyuşmuyor: {code} {f[1]!r}")
    return EventMsg(code=code, name=f[1])


def _parse_ping(f: list[str]) -> PingRequest | PingReply:
    """$P: tek değer istek, iki değer cevap."""
    _count(f, 1, 2)
    ping_id = _int(f[0], 0, UINT32_MAX)
    if len(f) == 1:
        return PingRequest(ping_id=ping_id)
    return PingReply(ping_id=ping_id, millis=_int(f[1], 0, UINT32_MAX))


def _parse_command(f: list[str]) -> CommandMsg:
    """$C: numara, ad ve metin olarak değerler."""
    if len(f) < 2:
        raise _FieldError("komut numarası ya da adı eksik")
    if not _NAME_RE.fullmatch(f[1]):
        raise _FieldError(f"komut adı hatalı: {f[1]!r}")
    return CommandMsg(cmd_id=_int(f[0], CMD_ID_MIN, CMD_ID_MAX), name=f[1],
                      values=tuple(f[2:]))


_PARSERS: dict[str, Callable[[list[str]], Message]] = {
    "H": _parse_hello,
    "D": _parse_data,
    "A": _parse_ack,
    "E": _parse_event,
    "P": _parse_ping,
    "C": _parse_command,
}


def parse_line(line: str, max_len: int = MAX_LINE_FROM_ARDUINO) -> Message:
    """Bir satırı çözüp mesaj nesnesi döndürür; uymuyorsa ProtocolError.

    Son '$'dan önceki her şey çöp sayılır (yarım satıra yapışmış mesaj kurtarılır).
    Satır sonundaki \\r ve \\n yok sayılır. max_len: '$'dan doğrulama kodunun
    sonuna kadar en çok karakter (Arduino'dan 80, komutlarda 48).
    """
    text = line.rstrip("\r\n")
    start = text.rfind(START_CHAR)
    if start < 0:
        raise ProtocolError(ErrorKind.NO_START, line)
    msg = text[start:]
    if len(msg) > max_len:
        raise ProtocolError(ErrorKind.TOO_LONG, line, f"{len(msg)} > {max_len}")
    if not msg.isascii():
        raise ProtocolError(ErrorKind.BAD_FIELDS, line, "İngilizce olmayan karakter")
    star = msg.find(CHECKSUM_CHAR)
    if star < 0:
        raise ProtocolError(ErrorKind.NO_STAR, line)
    body, code = msg[1:star], msg[star + 1:]
    if not _HEX2_RE.fullmatch(code) or code != checksum(body):
        raise ProtocolError(ErrorKind.BAD_CHECKSUM, line)
    kind, *fields = body.split(FIELD_SEP)
    parser = _PARSERS.get(kind)
    if parser is None:
        raise ProtocolError(ErrorKind.UNKNOWN_TYPE, line, repr(kind))
    try:
        return parser(fields)
    except _FieldError as exc:
        raise ProtocolError(ErrorKind.BAD_FIELDS, line, str(exc)) from None


# --- Oluşturucular ---------------------------------------------------------------------
FieldValue = Union[str, int, float, None]


def _format(value: FieldValue) -> str:
    """Alan yazımı: None boş, ondalık 1 hane, gerisi olduğu gibi."""
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def build_line(kind: str, *values: FieldValue) -> str:
    """Tür harfi ve değerlerden doğrulama kodlu tam satır (satır sonu hariç)."""
    body = FIELD_SEP.join([kind, *(_format(v) for v in values)])
    return f"{START_CHAR}{body}{CHECKSUM_CHAR}{checksum(body)}"


def build_command(cmd_id: int, name: str, *values: FieldValue) -> str:
    """Komut satırı $C,numara,AD,değerler*KOD; 48 karakteri aşarsa ValueError."""
    if not CMD_ID_MIN <= cmd_id <= CMD_ID_MAX:
        raise ValueError(f"Komut numarası {CMD_ID_MIN}..{CMD_ID_MAX} olmalı: {cmd_id}")
    if not _NAME_RE.fullmatch(name):
        raise ValueError(f"Komut adı büyük İngilizce harflerle yazılmalı: {name!r}")
    line = build_line("C", cmd_id, name, *values)
    if len(line) > MAX_LINE_TO_ARDUINO:
        raise ValueError(f"Komut {MAX_LINE_TO_ARDUINO} karakteri aşıyor: {line}")
    return line


def build_ping(ping_id: int) -> str:
    """Ping satırı $P,numara*KOD."""
    if not 0 <= ping_id <= UINT32_MAX:
        raise ValueError(f"Ping numarası 0..{UINT32_MAX} olmalı: {ping_id}")
    return build_line("P", ping_id)


def encode(msg: Message) -> str:
    """Mesaj nesnesini protokol satırına çevirir (satır sonu hariç)."""
    if isinstance(msg, HelloMsg):
        return build_line("H", msg.proto, msg.fw)
    if isinstance(msg, DataMsg):
        return build_line("D", msg.seq, msg.millis, msg.temp, msg.light, msg.dist,
                          msg.led, msg.fan, msg.mode, msg.err_mask)
    if isinstance(msg, AckMsg):
        if msg.ok:
            return build_line("A", msg.cmd_id, "OK")
        return build_line("A", msg.cmd_id, "ERR", msg.reason)
    if isinstance(msg, EventMsg):
        return build_line("E", msg.code, msg.name)
    if isinstance(msg, PingRequest):
        return build_line("P", msg.ping_id)
    if isinstance(msg, PingReply):
        return build_line("P", msg.ping_id, msg.millis)
    if isinstance(msg, CommandMsg):
        return build_line("C", msg.cmd_id, msg.name, *msg.values)
    raise TypeError(f"Bilinmeyen mesaj türü: {type(msg).__name__}")


# --- Sayaçlar ---------------------------------------------------------------------------
def seq_gap(prev: int, cur: int) -> int:
    """İki $D arasında kaybolan mesaj sayısı (65536 modülü; 65535 -> 0 kayıp değil).

    Aynı numaranın tekrarı kayıp sayılmaz (0).
    """
    if cur == prev:
        return 0
    return (cur - prev - 1) % SEQ_MODULO


def next_cmd_id(cmd_id: int) -> int:
    """Sonraki komut numarası: 65535'ten sonra 1 (0 kullanılmaz)."""
    return CMD_ID_MIN if cmd_id >= CMD_ID_MAX else cmd_id + 1
