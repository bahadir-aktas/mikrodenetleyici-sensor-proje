"""Protokol çözücü ve mesaj oluşturucu testleri (TST-02; ILT-01..04).

Kaynak: docs/protokol.md. Belge ile kod çelişirse belge esastır.
"""
import pytest

from panel.protocol import (
    AckMsg,
    CommandMsg,
    DataMsg,
    ErrorKind,
    EventMsg,
    HelloMsg,
    PingReply,
    PingRequest,
    ProtocolError,
    build_command,
    build_line,
    build_ping,
    checksum,
    encode,
    next_cmd_id,
    parse_line,
    seq_gap,
)
from .protokol_ornekleri import doc_examples

EXAMPLES = doc_examples()


def with_checksum(body: str) -> str:
    """Gövdeye doğru doğrulama kodunu ekleyip tam satır yapar (test yardımcısı)."""
    return f"${body}*{checksum(body)}"


# --- Doğrulama kodu ---------------------------------------------------------

def test_checksum_matches_doc_example() -> None:
    """Belge bölüm 10'daki örnek: P,42 -> 7A."""
    assert checksum("P,42") == "7A"


def test_checksum_is_two_uppercase_hex_digits() -> None:
    """Küçük değerler iki haneyle, büyük harfle yazılmalı."""
    assert checksum("") == "00"
    assert checksum("A") == "41"
    result = checksum("D,152,48213,23.5,61,87.4,0,128,M,0")
    assert result == "1C"


# --- Belgedeki örnekler -----------------------------------------------------

def test_doc_has_expected_number_of_examples() -> None:
    """Örnek çıkarıcı belgedeki örneklerin hepsini bulmalı (28 farklı satır)."""
    assert len(EXAMPLES) >= 28


@pytest.mark.parametrize("line", EXAMPLES)
def test_doc_example_parses(line: str) -> None:
    """Belgedeki her örnek hatasız çözülmeli."""
    parse_line(line)


@pytest.mark.parametrize("line", EXAMPLES)
def test_doc_example_round_trips(line: str) -> None:
    """Çözülen her örnek yeniden kodlanınca birebir aynı satırı vermeli."""
    assert encode(parse_line(line)) == line


# --- Mesaj türleri ve alanlar -----------------------------------------------

def test_data_fields() -> None:
    """$D alanları doğru tür ve değerde."""
    msg = parse_line("$D,152,48213,23.5,61,87.4,0,128,M,0*1C")
    assert msg == DataMsg(seq=152, millis=48213, temp=23.5, light=61, dist=87.4,
                          led=0, fan=128, mode="M", err_mask=0)
    assert isinstance(msg.seq, int) and isinstance(msg.temp, float)
    assert isinstance(msg.light, int) and isinstance(msg.dist, float)


def test_data_empty_fields_are_none_not_zero() -> None:
    """Boş alan 'ölçülemedi' demek: None olmalı, 0 değil; maske 5 = sıcaklık + mesafe."""
    msg = parse_line("$D,154,48313,,60,,0,128,M,5*10")
    assert isinstance(msg, DataMsg)
    assert msg.temp is None and msg.dist is None and msg.light == 60
    assert msg.err_mask == 5
    assert msg.temp_error and msg.dist_error and not msg.light_error


def test_data_empty_light_is_none() -> None:
    """Işık da boş gelebilir."""
    msg = parse_line(with_checksum("D,1,2,23.5,,87.4,0,0,A,2"))
    assert msg.light is None and msg.mode == "A" and msg.light_error


def test_hello_fields() -> None:
    """$H: protokol sürümü tam sayı, yazılım sürümü metin."""
    assert parse_line("$H,1,0.1.0*48") == HelloMsg(proto=1, fw="0.1.0")


def test_ack_ok_and_err() -> None:
    """$A: başarılıda ret kodu yok, başarısızda var."""
    assert parse_line("$A,7,OK*72") == AckMsg(cmd_id=7, ok=True, reason=None)
    assert parse_line("$A,8,ERR,6*26") == AckMsg(cmd_id=8, ok=False, reason=6)


def test_ack_for_unreadable_command_uses_zero() -> None:
    """Komut numarası okunamayan bozuk komuta 0 ile cevap verilir (ret kodu 3)."""
    assert parse_line(with_checksum("A,0,ERR,3")) == AckMsg(cmd_id=0, ok=False, reason=3)


def test_event_fields() -> None:
    """$E: olay kodu ve adı."""
    assert parse_line("$E,12,ECHO_TIMEOUT*43") == EventMsg(code=12, name="ECHO_TIMEOUT")


def test_ping_request_and_reply() -> None:
    """$P tek değerliyse istek (bilgisayardan), iki değerliyse cevap (Arduino'dan)."""
    assert parse_line("$P,42*7A") == PingRequest(ping_id=42)
    assert parse_line("$P,42,48300*69") == PingReply(ping_id=42, millis=48300)


def test_command_fields_kept_as_text() -> None:
    """$C: değerler metin olarak kalır (denetim Arduino'nun işi, ret kodlarıyla)."""
    msg = parse_line("$C,10,THR,T,30.0,28.0*7D")
    assert msg == CommandMsg(cmd_id=10, name="THR", values=("T", "30.0", "28.0"))


def test_command_with_empty_value_still_parses() -> None:
    """Eksik değerli komut çözülür ki Arduino numarasıyla ERR,2 dönebilsin."""
    msg = parse_line(with_checksum("C,5,FAN,"))
    assert msg == CommandMsg(cmd_id=5, name="FAN", values=("",))


# --- Kabul edilenler ----------------------------------------------------------

def test_garbage_before_dollar_is_dropped() -> None:
    """$'dan önceki çöp atılır."""
    assert parse_line("\x00#ab$A,7,OK*72") == AckMsg(7, True, None)


def test_last_dollar_wins() -> None:
    """Yarım kalan satıra yapışmış sağlam mesaj kurtarılır."""
    assert parse_line("$D,15,48$A,7,OK*72") == AckMsg(7, True, None)


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
def test_line_endings_accepted(ending: str) -> None:
    """\\n ve \\r\\n sonlu satırlar kabul edilir."""
    assert parse_line("$A,7,OK*72" + ending) == AckMsg(7, True, None)


# --- Reddedilenler ------------------------------------------------------------

def reject_kind(line: str, **kwargs: int) -> ErrorKind:
    """Satırın reddedildiğini doğrular ve hata türünü döndürür."""
    with pytest.raises(ProtocolError) as info:
        parse_line(line, **kwargs)
    return info.value.kind


@pytest.mark.parametrize("line", ["", "\n", "A,7,OK*72", "hello"])
def test_reject_no_start(line: str) -> None:
    """$ yoksa reddedilir."""
    assert reject_kind(line) is ErrorKind.NO_START


def test_reject_no_star() -> None:
    """* yoksa reddedilir."""
    assert reject_kind("$A,7,OK") is ErrorKind.NO_STAR


@pytest.mark.parametrize("line", [
    "$A,7,OK*73",       # yanlış kod
    "$D,152,48213,28.5,61,87.4,0,128,M,0*1C",  # yolda bozulmuş değer
    "$P,42*7a",         # küçük harf (karar: reddedilir)
    "$A,7,OK*7",        # tek hane
    "$A,7,OK*720",      # üç hane
    "$A,7,OK*",         # kod yok
    "$A,7,OK*72 ",      # sonda boşluk
])
def test_reject_bad_checksum(line: str) -> None:
    """Doğrulama kodu tutmayan ya da biçimi bozuk satır reddedilir."""
    assert reject_kind(line) is ErrorKind.BAD_CHECKSUM


def test_reject_too_long() -> None:
    """Arduino'dan gelen satır 80 karakteri aşarsa reddedilir."""
    body = "E,10," + "X" * 80
    assert reject_kind(with_checksum(body)) is ErrorKind.TOO_LONG


def test_length_limit_counts_message_not_garbage_or_line_end() -> None:
    """Sınır: $'dan doğrulama kodunun sonuna kadar; tam 80 kabul, 81 ret."""
    def line_of(total: int) -> str:
        """Tam total karakterlik geçerli bir komut satırı."""
        fill = total - len("$C,1,X,") - len("*XX")
        return with_checksum("C,1,X," + "9" * fill)
    ok = line_of(80)
    assert len(ok) == 80
    parse_line("çöp" + ok + "\r\n")
    assert reject_kind(line_of(81)) is ErrorKind.TOO_LONG


def test_custom_length_limit_for_commands() -> None:
    """Komutlar için 48 sınırı verilebilir (Arduino tarafı / sahte Arduino)."""
    line = with_checksum("C,1,RGB,255,255,255," + "1" * 30)
    assert len(line) > 48
    assert reject_kind(line, max_len=48) is ErrorKind.TOO_LONG


@pytest.mark.parametrize("body", ["X,1,2", "", "d,1", "DD,1"])
def test_reject_unknown_type(body: str) -> None:
    """Bilinmeyen tür harfi reddedilir."""
    assert reject_kind(with_checksum(body)) is ErrorKind.UNKNOWN_TYPE


@pytest.mark.parametrize("body", [
    "D,152,48213,23.5,61,87.4,0,128,M",          # 8 alan
    "D,152,48213,23.5,61,87.4,0,128,M,0,0",      # 10 alan
    "D,152,48213,23,5,61,87.4,0,128,M,0",        # virgüllü ondalık -> fazla alan
    "D,152,48213,abc,61,87.4,0,128,M,0",         # sayı değil
    "D,152,48213,23.5,61,87.4,0,128,X,0",        # mod yanlış
    "D,152,48213,23.5,61,87.4,256,128,M,0",      # LED aralık dışı
    "D,152,48213,23.5,61,87.4,0,-1,M,0",         # fan negatif
    "D,152,48213,23.5,61,87.4,0,128,M,8",        # maske 0..7
    "D,65536,48213,23.5,61,87.4,0,128,M,0",      # sıra no 0..65535
    "D,,48213,23.5,61,87.4,0,128,M,0",           # sıra no boş olamaz
    "D,152,48213,23.5,101,87.4,0,128,M,0",       # ışık 0..100
    "D,152,48213,1.9,61,87.4,0,128,M,1",         # sıcaklık 2..110
    "D,152,48213,23.5,61,400.1,0,128,M,0",       # mesafe 2..400
    "D,152,48213, 23.5,61,87.4,0,128,M,0",       # boşluk
    "D,152,48213,23.5,61.0,87.4,0,128,M,0",      # ışık tam sayı olmalı
    "H,1",                                       # eksik
    "H,x,0.1.0",
    "A,7",
    "A,7,OK,1",
    "A,7,ERR",
    "A,7,ERR,9",                                 # ret kodu 1..6
    "A,7,MAYBE",
    "E,12",
    "E,12,TEMP_FAIL",                            # kod ile ad uyuşmuyor
    "E,99,UNKNOWN",
    "P",
    "P,x",
    "P,1,2,3",
    "C,1",
    "C,x,LED,1",
    "C,1,,1",
])
def test_reject_bad_fields(body: str) -> None:
    """Alan sayısı, türü ya da aralığı yanlışsa reddedilir."""
    assert reject_kind(with_checksum(body)) is ErrorKind.BAD_FIELDS


def test_reject_non_ascii_digits() -> None:
    """Yalnız ASCII rakamlar sayı sayılır."""
    assert reject_kind("$P,٤٢*00") is ErrorKind.BAD_FIELDS


def test_error_kind_is_countable() -> None:
    """Hata türü ve satır, sayaç ve kayıt için hatada bulunur."""
    with pytest.raises(ProtocolError) as info:
        parse_line("$A,7,OK*73")
    assert info.value.kind is ErrorKind.BAD_CHECKSUM
    assert info.value.line == "$A,7,OK*73"
    assert str(info.value)  # Türkçe açıklama boş değil


# --- Oluşturucular --------------------------------------------------------------

@pytest.mark.parametrize("args, expected", [
    ((7, "LED", 255), "$C,7,LED,255*27"),
    ((8, "FAN", 180), "$C,8,FAN,180*27"),
    ((9, "MODE", "A"), "$C,9,MODE,A*14"),
    ((10, "THR", "T", 30.0, 28.0), "$C,10,THR,T,30.0,28.0*7D"),
    ((11, "THR", "L", 20, 30), "$C,11,THR,L,20,30*6C"),
    ((12, "RATE", 50), "$C,12,RATE,50*6B"),
    ((13, "RGB", 255, 0, 0), "$C,13,RGB,255,0,0*08"),
    ((1, "FAN", 180), "$C,1,FAN,180*2E"),
    ((2, "MODE", "A"), "$C,2,MODE,A*1F"),
    ((3, "LED", 128), "$C,3,LED,128*2A"),
])
def test_build_command_matches_doc(args: tuple, expected: str) -> None:
    """build_command belgedeki komutları birebir üretir (ondalık 1 hane)."""
    assert build_command(*args) == expected


def test_build_command_length_limit() -> None:
    """48 karakteri aşan komut oluşturulmaz; tam 48 olur."""
    exact = build_command(65535, "RGB", 255, 255, 255, "1" * 20)
    assert len(exact) == 48
    with pytest.raises(ValueError):
        build_command(65535, "RGB", 255, 255, 255, "1" * 21)


@pytest.mark.parametrize("cmd_id", [0, 65536, -1])
def test_build_command_rejects_bad_id(cmd_id: int) -> None:
    """Komut numarası 1..65535."""
    with pytest.raises(ValueError):
        build_command(cmd_id, "LED", 1)


def test_build_command_rejects_bad_name() -> None:
    """Komut adı büyük İngilizce harflerden oluşur."""
    with pytest.raises(ValueError):
        build_command(1, "led", 1)


def test_build_ping() -> None:
    """Ping: $P,n*KOD."""
    assert build_ping(42) == "$P,42*7A"
    assert build_ping(1) == "$P,1*4D"


def test_build_line_formats_none_and_float() -> None:
    """Genel oluşturucu: None boş alan, ondalık 1 hane."""
    assert build_line("D", 154, 48313, None, 60, None, 0, 128, "M", 5) == "$D,154,48313,,60,,0,128,M,5*10"
    assert build_line("D", 152, 48213, 23.5, 61, 87.4, 0, 128, "M", 0) == "$D,152,48213,23.5,61,87.4,0,128,M,0*1C"


def test_encode_rounds_floats_to_one_decimal() -> None:
    """Ölçüm değerleri 1 ondalıkla yazılır."""
    msg = DataMsg(seq=1, millis=2, temp=23.456, light=5, dist=87.0, led=0, fan=0, mode="M", err_mask=0)
    assert encode(msg) == with_checksum("D,1,2,23.5,5,87.0,0,0,M,0")


# --- Sıra numarası ve komut numarası ---------------------------------------------

@pytest.mark.parametrize("prev, cur, lost", [
    (10, 11, 0),
    (10, 13, 2),
    (65534, 65535, 0),
    (65535, 0, 0),      # taşma kayıp sayılmaz
    (0, 1, 0),
    (65534, 1, 2),      # taşma üstünden 65535 ve 0 kayıp
    (5, 5, 0),          # tekrar kayıp değil
])
def test_seq_gap(prev: int, cur: int, lost: int) -> None:
    """Kayıp mesaj sayısı 65536 modülüne göre."""
    assert seq_gap(prev, cur) == lost


@pytest.mark.parametrize("cur, nxt", [(1, 2), (100, 101), (65534, 65535), (65535, 1)])
def test_next_cmd_id(cur: int, nxt: int) -> None:
    """Komut numarası 65535'ten sonra 1'e döner (0 kullanılmaz)."""
    assert next_cmd_id(cur) == nxt


# --- Ek birim testleri (G45 / TST-02): her belge örneğinden yarım ve bozuk satırlar ----------

@pytest.mark.parametrize("line", EXAMPLES)
def test_every_truncated_example_is_rejected(line: str) -> None:
    """Yarım mesaj: doğrulama kodunun son hanesi gelmeden kesilen hiçbir satır kabul edilmez."""
    full = line.rstrip("\r\n")
    for cut in range(len(full) - 1):
        with pytest.raises(ProtocolError):
            parse_line(full[:cut])


@pytest.mark.parametrize("line", EXAMPLES)
def test_every_single_char_corruption_is_rejected(line: str) -> None:
    """Bozuk mesaj: '$' ile '*' arasında herhangi bir karakter değişirse satır reddedilir
    (XOR doğrulama kodu tek karakter değişimini her zaman yakalar)."""
    full = line.rstrip("\r\n")
    start, star = full.index("$"), full.index("*")
    for i in range(start + 1, star):
        for repl in ("0", "9", "X", ","):
            if full[i] != repl:
                with pytest.raises(ProtocolError):
                    parse_line(full[:i] + repl + full[i + 1:])


@pytest.mark.parametrize("line", EXAMPLES)
def test_example_parses_same_with_or_without_line_end(line: str) -> None:
    full = line.rstrip("\r\n")
    assert parse_line(full) == parse_line(full + "\n") == parse_line(full + "\r\n")
