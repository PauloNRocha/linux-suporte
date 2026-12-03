"""Fixtures de Ping sem rede. A origem dos exemplos está em fixtures/README.md."""

from decimal import Decimal
from pathlib import Path
import unittest

import ping_metrics as pm


def stats(line, timing="", header=""):
    return f"{header}\n--- example.test ping statistics ---\n{line}\n{timing}"


class PingMetricsTests(unittest.TestCase):
    def test_iputils_loopback_reference_c_locale(self):
        for family, address, average in ((4, "127.0.0.1", "0.040"), (6, "::1", "0.048")):
            with self.subTest(family=family):
                path = Path(__file__).with_name("fixtures") / f"iputils-20250605-loopback-v{family}.txt"
                metrics = pm.parse_ping(path.read_text(encoding="utf-8"), family)
                self.assertEqual(metrics.address, address)
                self.assertEqual(metrics.availability, pm.KNOWN)
                self.assertEqual(metrics.packets, pm.PacketMetrics(2, 2, Decimal(0)))
                self.assertEqual(metrics.rtt.average, Decimal(average))
                self.assertEqual(metrics.rtt.unit, "ms")

    def test_locale_and_precision_preserve_duplicate_and_error_counts(self):
        sample = (
            "PING ação.example (192.0.2.42) 56(84) bytes de dados.\r\n"
            "--- ação.example estatísticas de ping ---\r\n"
            "4   pacotes transmitidos, 3 recebidos, +2 duplicados, +1 erros, 25,0% perda de pacote, tempo 3ms\r\n"
            "rtt mín/méd/máx/mdev = 0 / 12,50 / 121,12345 / 0,001 ms, pipe 2\r\n"
        )
        metrics = pm.parse_ping(sample, 4)
        self.assertEqual(metrics.address, "192.0.2.42")
        self.assertEqual(metrics.packets, pm.PacketMetrics(4, 3, Decimal("25.0"), 2, 1))
        self.assertEqual(metrics.rtt.minimum, Decimal(0))
        self.assertEqual(metrics.rtt.average, Decimal("12.50"))
        self.assertEqual(metrics.rtt.maximum, Decimal("121.12345"))
        self.assertEqual(metrics.rtt.mdev, Decimal("0.001"))

    def test_source_based_alternate_footer_variants(self):
        outputs = (
            stats("3 packets transmitted, 2 packets received, 33% packet loss",
                  "round-trip min/avg/max = 0.1/0.10/0.100 ms", "PING example.test (192.0.2.42): 56 data bytes"),
            stats("3 packets transmitted, 2 packets received, 33% packet loss",
                  "round-trip min/avg/max/stddev = 1.2/1.4/1.6/0.2 ms"),
        )
        for output in outputs:
            with self.subTest(output=output):
                metrics = pm.parse_ping(output, 4)
                self.assertEqual(metrics.packet_state, pm.KNOWN)
                self.assertEqual(metrics.packets.loss_percent, Decimal(33))
                self.assertEqual(metrics.rtt_state, pm.KNOWN)
                self.assertIsNone(metrics.rtt.mdev)

    def test_icmp_error_text_is_not_counted_as_reply(self):
        output = stats("4 packets transmitted, 0 received, +4 errors, 100% packet loss",
                       header="PING example.test (192.0.2.42) 56(84) bytes of data.\n"
                              "From 192.0.2.1 icmp_seq=1 Destination Host Unreachable")
        metrics = pm.parse_ping(output, 4)
        self.assertEqual(metrics.packets.received, 0)
        self.assertEqual(metrics.packets.errors, 4)
        self.assertEqual(metrics.packets.loss_percent, Decimal(100))
        self.assertEqual(metrics.availability, pm.KNOWN)
        self.assertEqual(metrics.rtt_state, pm.UNAVAILABLE)
        self.assertIsNone(metrics.rtt)

    def test_undefined_loss_and_zero_are_not_interchangeable(self):
        metrics = pm.parse_ping(stats("0 packets transmitted, 0 received"), 4)
        self.assertEqual(metrics.packets.transmitted, 0)
        self.assertIsNone(metrics.packets.loss_percent)
        self.assertEqual(pm.parse_ping("", 4).availability, pm.UNAVAILABLE)

    def test_captured_prefix_uses_only_terminated_lines(self):
        for tail in ("rtt min/avg/max/mdev = 0/0/0/0 ms", "rtt min/avg/max/mdev = 0/0/"):
            with self.subTest(tail=tail):
                output = stats("4 packets transmitted, 2 received, 50% packet loss", tail)
                metrics = pm.parse_ping(output, 4, incomplete=True)
                self.assertEqual(metrics.availability, pm.PARTIAL)
                self.assertEqual(metrics.packet_state, pm.PARTIAL)
                self.assertEqual(metrics.packets.received, 2)
                self.assertIsNone(metrics.rtt)
        output = stats("4 packets transmitted, 2 received, 50% packet loss",
                       "rtt min/avg/max/mdev = 0/0/0/0 ms\n")
        metrics = pm.parse_ping(output, 4, incomplete=True)
        self.assertEqual(metrics.rtt_state, pm.PARTIAL)
        self.assertEqual(metrics.rtt.average, Decimal(0))

    def test_malformed_unknown_conflicting_and_nonfinite_statistics(self):
        for counters in (
            "-1 packets transmitted, 0 received",
            "4 packets transmitted, 5 received, 0% packet loss",
            "4 packets transmitted, 1 received, 60% packet loss",
            "4 packets transmitted, 4 received, -1% packet loss",
            "4 packets transmitted, 0 received, 101% packet loss",
            "4 packets transmitted, 0 received, +1 duplicates, 100% packet loss",
            "4 packets transmitted, 2 received, NaN% packet loss",
            "4 packets transmitted, 2 received, 50 packet loss",
            "4 packets transmitted, 2 received, 50% packet loss, 50% packet loss",
            "4 packets transmitted, � received, 50% packet loss",
        ):
            with self.subTest(counters=counters):
                metrics = pm.parse_ping(stats(counters), 4)
                self.assertEqual(metrics.packet_state, pm.INVALID)
                self.assertIsNone(metrics.packets)
        for rtt in ("2/1/3/0", "1/2/1/0", "1/2/3/NaN", "1/2/inf/0", "1/2/3/-1", "0/0/0"):
            with self.subTest(rtt=rtt):
                metrics = pm.parse_ping(stats("1 packet transmitted, 1 received, 0% packet loss",
                                               f"rtt min/avg/max/mdev = {rtt} ms"), 4)
                self.assertEqual(metrics.rtt_state, pm.INVALID)
                self.assertIsNone(metrics.rtt)
        self.assertEqual(pm.parse_ping("formato alheio\n", 4).availability, pm.UNRECOGNIZED)
        omitted = stats("4 packets transmitted, 3 received", "")
        self.assertEqual(pm.parse_ping(omitted, 4).packet_state, pm.PARTIAL)

    def test_loss_rounding_and_address_family_check(self):
        output = stats("3 packets\ttransmitted,2 received,33.3333% packet loss",
                       header="PING example.test (fe80::1%eth0) 56 data bytes")
        self.assertEqual(pm.parse_ping(output, 6).address, "fe80::1%eth0")
        other = pm.parse_ping(output, 4)
        self.assertIsNone(other.address)
        self.assertEqual(other.reported_address, "fe80::1%eth0")
        self.assertTrue(other.address_conflict)
        self.assertEqual(other.packets.loss_percent, Decimal("33.3333"))

    def test_multiple_footers_are_not_merged(self):
        data = stats("4 packets transmitted, 3 received, 25% packet loss")
        self.assertEqual(pm.parse_ping(data + data, 4).packet_state, pm.INVALID)
