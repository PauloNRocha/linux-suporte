"""Interpretador de rodapés de Ping. Opera apenas em texto capturado."""

from dataclasses import dataclass, replace
from decimal import Decimal
import ipaddress
import re
from typing import Optional

KNOWN = "known"
UNAVAILABLE = "unavailable"
PARTIAL = "partial"
UNRECOGNIZED = "unrecognized"
INVALID = "invalid"


@dataclass(frozen=True)
class PacketMetrics:
    transmitted: int
    received: int
    loss_percent: Optional[Decimal] = None
    duplicates: Optional[int] = None
    errors: Optional[int] = None


@dataclass(frozen=True)
class RttMetrics:
    minimum: Decimal
    average: Decimal
    maximum: Decimal
    mdev: Optional[Decimal] = None
    unit: str = "ms"


@dataclass(frozen=True)
class PingMetrics:
    address: Optional[str] = None
    packets: Optional[PacketMetrics] = None
    rtt: Optional[RttMetrics] = None
    packet_state: str = UNAVAILABLE
    rtt_state: str = UNAVAILABLE
    availability: str = UNAVAILABLE
    address_conflict: bool = False
    reported_address: Optional[str] = None


_HEADER = re.compile(r"PING[ \t]+[^()]+?\(([^()\s]+)\):?(?=[ \t]|$)")
_FOOTER = re.compile(r"---[ \t]+.+[ \t]+(?:ping[ \t]+statistics|estatísticas[ \t]+de[ \t]+ping)[ \t]+---")
_COUNTS = re.compile(
    r"(?P<tx>\S+)[ \t]+(?:packets?[ \t]+transmitted|pacotes?[ \t]+transmitidos?)[ \t]*,[ \t]*"
    r"(?P<rx>\S+)[ \t]+(?P<word>(?:packets?[ \t]+)?received|recebidos?)(?=[ \t]*,|$)(?P<tail>.*)"
)
_LOSS_LABEL = r"(?:packet[ \t]+loss|perda[ \t]+de[ \t]+pacotes?)"
_LOSS = re.compile(r",[ \t]*([^\s%]+)[ \t]*%[ \t]*" + _LOSS_LABEL + r"(?=[ \t]*,|$)")
_DUPLICATES = re.compile(r",[ \t]*(\S+)[ \t]+(?:duplicates?|duplicados?)(?=[ \t]*,|$)")
_ERRORS = re.compile(r",[ \t]*(\S+)[ \t]+(?:errors?|erros?)(?=[ \t]*,|$)")
_RTT = re.compile(
    r"(?P<label>rtt[ \t]+(?:min/avg/max|mín/méd/máx)/mdev|"
    r"round-trip[ \t]+min/avg/max(?:/stddev)?)[ \t]*=[ \t]*"
    r"(?P<values>[^\s]+(?:[ \t]*/[ \t]*[^\s]+)*?)[ \t]+ms(?=[ \t]*,|$)"
)


def _decimal(text):
    if not re.fullmatch(r"[+-]?[0-9]{1,19}(?:[.,][0-9]{1,12})?(?:[eE][+-]?[0-9]{1,2})?", text):
        raise ValueError("número fora da gramática")
    result = Decimal(text.replace(",", "."))
    if not result.is_finite() or result < 0:
        raise ValueError("número inválido")
    return result


def _count(text):
    if not re.fullmatch(r"\+?[0-9]{1,19}", text):
        raise ValueError("contagem inválida")
    return int(text)


def _optional(pattern, tail, convert):
    matches = pattern.findall(tail)
    if len(matches) > 1:
        raise ValueError("campo repetido")
    return convert(matches[0]) if matches else None


def _packets(line):
    match = _COUNTS.fullmatch(line)
    if not match:
        raise ValueError("contagens malformadas")
    tx, rx = _count(match["tx"]), _count(match["rx"])
    tail = match["tail"]
    loss = _optional(_LOSS, tail, _decimal)
    duplicates = _optional(_DUPLICATES, tail, _count)
    errors = _optional(_ERRORS, tail, _count)
    if rx > tx or (duplicates and not rx):
        raise ValueError("contagens contraditórias")
    if loss is None and re.search(_LOSS_LABEL, tail):
        raise ValueError("perda malformada")
    if loss is not None:
        if not tx or loss > 100 or (rx == tx and loss != 0) or (rx == 0 and loss != 100):
            raise ValueError("perda contraditória")
        # iputils usa %g. Formatos com "packets received" podem truncar
        # porcentagens inteiras. A margem acompanha a precisão exibida.
        quantum = Decimal(1).scaleb(loss.as_tuple().exponent)
        tolerance = max(Decimal("0.00006"), min(Decimal("0.5"), quantum / 2))
        discrepancy = loss * tx - 100 * (tx - rx)
        if match["word"].startswith("packet") and quantum >= 1:
            consistent = -tx < discrepancy <= tx * tolerance
        else:
            consistent = abs(discrepancy) <= tx * tolerance
        if not consistent:
            raise ValueError("perda incompatível com as contagens")
    return PacketMetrics(tx, rx, loss, duplicates, errors)


def _rtt(line):
    match = _RTT.match(line)
    if not match:
        raise ValueError("RTT malformado")
    label = match["label"]
    fields = [_decimal(value.strip()) for value in match["values"].split("/")]
    if len(fields) != (4 if label.endswith(("mdev", "stddev")) else 3):
        raise ValueError("quantidade inválida de campos RTT")
    low, average, high = fields[:3]
    if not low <= average <= high:
        raise ValueError("ordem RTT inválida")
    return RttMetrics(low, average, high, fields[3] if label.endswith("mdev") else None)


def _address(lines, family):
    for line in lines:
        match = _HEADER.match(line)
        if match:
            candidate = match[1]
            literal, scope, zone = candidate.partition("%")
            try:
                address = ipaddress.ip_address(literal)
            except ValueError:
                continue
            if scope and (address.version != 6 or not re.fullmatch(r"[\w.-]+", zone)):
                continue
            return candidate, address.version != family
    return None, False


def parse_ping(stdout, family, *, incomplete=False):
    """Extrai linhas verificáveis do rodapé; captura cortada conserva apenas linhas fechadas."""
    lines = stdout.split("\n")
    if incomplete:
        lines.pop()
    lines = [line.strip(" \t\r") for line in lines if line.strip(" \t\r")]
    sections = [i for i, line in enumerate(lines) if _FOOTER.fullmatch(line)]
    reported, wrong_family = _address(lines, family)
    conflict = wrong_family
    conflict |= any("(DIFFERENT ADDRESS!)" in line or "(ENDEREÇO DIFERENTE!)" in line
                    for line in lines)
    address = None if wrong_family else reported
    metrics = PingMetrics(address=address, address_conflict=conflict, reported_address=reported)
    if not sections:
        return replace(metrics, availability=PARTIAL if incomplete and stdout.strip()
                       else UNRECOGNIZED if stdout.strip() else UNAVAILABLE)
    if len(sections) != 1:
        return replace(metrics, packet_state=INVALID, rtt_state=INVALID, availability=INVALID)

    footer = lines[sections[0] + 1:]
    counts = [line for line in footer if re.search(r"\b(?:transmitted|transmitidos?)\b", line)]
    timing = [line for line in footer if re.match(r"(?:rtt|round-trip)[ \t]", line)]
    packets, rtt = None, None
    packet_state = rtt_state = UNAVAILABLE
    if counts:
        try:
            if len(counts) != 1:
                raise ValueError("contagens repetidas")
            packets = _packets(counts[0])
            packet_state = PARTIAL if incomplete or (packets.transmitted and packets.loss_percent is None) else KNOWN
        except ValueError:
            packet_state = INVALID
    elif footer and not timing:
        packet_state = UNRECOGNIZED
    if timing:
        try:
            if len(timing) != 1 or (packets is not None and not packets.received):
                raise ValueError("RTT contraditório")
            rtt = _rtt(timing[0])
            rtt_state = PARTIAL if incomplete else KNOWN
        except ValueError:
            rtt_state = INVALID

    if INVALID in (packet_state, rtt_state):
        availability = INVALID
    elif packets and not incomplete and packet_state == KNOWN and (not packets.received or rtt):
        availability = KNOWN
    elif incomplete or packets or rtt or address:
        availability = PARTIAL
    else:
        availability = packet_state
    return replace(metrics, packets=packets, rtt=rtt, packet_state=packet_state,
                   rtt_state=rtt_state, availability=availability)
