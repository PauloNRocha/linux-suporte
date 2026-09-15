"""Testes do núcleo estruturado de diagnósticos, sem rede real."""

import subprocess
import unittest
from unittest.mock import Mock, call

import diagnostics as d


def completed(code=0):
    return subprocess.CompletedProcess([], code)


class PingCoreTests(unittest.TestCase):
    def test_ping_check_returns_structured_evidence(self):
        runner = Mock(return_value=completed())

        evidence = d.ping_check("example.com", 4, runner)

        runner.assert_called_once_with(["ping", "-4", "-c", "4", "example.com"])
        self.assertEqual(evidence.name, "ping_ipv4")
        self.assertEqual(evidence.status, d.STATUS_OK)
        self.assertEqual(evidence.details["host"], "example.com")
        self.assertEqual(evidence.details["family"], 4)
        self.assertEqual(evidence.details["returncode"], 0)
        self.assertEqual(
            evidence.details["command"],
            ("ping", "-4", "-c", "4", "example.com"),
        )

    def test_ping_check_records_failure_without_hiding_returncode(self):
        evidence = d.ping_check("example.com", 6, Mock(return_value=completed(2)))

        self.assertEqual(evidence.status, d.STATUS_FAIL)
        self.assertEqual(evidence.details["returncode"], 2)

    def test_summarize_ping_preserves_partial_success_rule(self):
        failed = d.DiagnosticEvidence("ping_ipv4", d.STATUS_FAIL, {"family": 4})
        succeeded = d.DiagnosticEvidence("ping_ipv6", d.STATUS_OK, {"family": 6})

        result = d.summarize_ping("example.com", [failed, succeeded])

        self.assertEqual(result.status, d.STATUS_OK)
        self.assertEqual(result.summary, "Teste de ping concluído com sucesso.")
        self.assertEqual(result.evidence, (failed, succeeded))
        self.assertEqual(result.details["families"], (4, 6))

    def test_run_ping_executes_all_families_and_reports_total_failure(self):
        runner = Mock(side_effect=[completed(1), completed(1)])

        result = d.run_ping("example.com", (4, 6), runner)

        self.assertEqual(
            runner.call_args_list,
            [
                call(["ping", "-4", "-c", "4", "example.com"]),
                call(["ping", "-6", "-c", "4", "example.com"]),
            ],
        )
        self.assertEqual(result.status, d.STATUS_FAIL)
        self.assertEqual(
            result.summary,
            "Nenhum ping obteve resposta. Verifique o host ou a conectividade.",
        )
        self.assertEqual(result.details["families"], (4, 6))


if __name__ == "__main__":
    unittest.main()
