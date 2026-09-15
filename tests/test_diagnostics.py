"""Testes do núcleo estruturado de diagnósticos, sem rede real."""

import subprocess
import unittest
from unittest.mock import Mock, call

import diagnostics as d


def completed(code=0, stderr=""):
    return subprocess.CompletedProcess([], code, stderr=stderr)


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
        self.assertNotIn("error_message", evidence.details)
        self.assertEqual(
            evidence.details["command"],
            ("ping", "-4", "-c", "4", "example.com"),
        )

    def test_ping_check_records_no_reply_as_failure(self):
        evidence = d.ping_check("example.com", 6, Mock(return_value=completed(1)))

        self.assertEqual(evidence.status, d.STATUS_FAIL)
        self.assertEqual(evidence.details["returncode"], 1)
        self.assertNotIn("error_message", evidence.details)

    def test_ping_check_preserves_error_reason(self):
        cases = (
            (2, "ping: example.com: Temporary failure in name resolution"),
            (127, "FileNotFoundError: [Errno 2] No such file or directory: 'ping'"),
        )
        for code, message in cases:
            with self.subTest(code=code):
                evidence = d.ping_check(
                    "example.com",
                    4,
                    Mock(return_value=completed(code, stderr=message)),
                )

                self.assertEqual(evidence.status, d.STATUS_ERROR)
                self.assertEqual(evidence.details["returncode"], code)
                self.assertEqual(evidence.details["error_message"], message)

    def test_ping_check_has_fallback_reason_when_stderr_is_empty(self):
        evidence = d.ping_check("example.com", 4, Mock(return_value=completed(2)))

        self.assertEqual(evidence.status, d.STATUS_ERROR)
        self.assertEqual(
            evidence.details["error_message"],
            "ping encerrou com código 2 sem mensagem adicional.",
        )

    def test_summarize_ping_without_evidence_is_skipped(self):
        for evidence in ([], (), iter(())):
            with self.subTest(container=type(evidence).__name__):
                result = d.summarize_ping("example.com", evidence)

                self.assertEqual(result.status, d.STATUS_SKIPPED)
                self.assertEqual(result.summary, "Nenhum teste de ping foi executado.")
                self.assertEqual(result.evidence, ())
                self.assertEqual(result.details, {"host": "example.com", "families": ()})

    def test_run_ping_without_families_does_not_call_runner(self):
        for families in ([], (), iter(())):
            with self.subTest(container=type(families).__name__):
                runner = Mock(side_effect=AssertionError("Ping não deve ser executado"))

                result = d.run_ping("example.com", families, runner)

                runner.assert_not_called()
                self.assertEqual(result.status, d.STATUS_SKIPPED)
                self.assertEqual(result.evidence, ())
                self.assertEqual(result.details["families"], ())

    def test_summarize_ping_preserves_partial_success_rule(self):
        failed = d.DiagnosticEvidence("ping_ipv4", d.STATUS_FAIL, {"family": 4})
        succeeded = d.DiagnosticEvidence("ping_ipv6", d.STATUS_OK, {"family": 6})

        result = d.summarize_ping("example.com", [failed, succeeded])

        self.assertEqual(result.status, d.STATUS_OK)
        self.assertEqual(result.summary, "Teste de ping concluído com sucesso.")
        self.assertEqual(result.evidence, (failed, succeeded))
        self.assertEqual(result.details["families"], (4, 6))

    def test_summarize_ping_preserves_execution_error_without_success(self):
        failed = d.DiagnosticEvidence("ping_ipv4", d.STATUS_FAIL, {"family": 4})
        execution_error = d.DiagnosticEvidence("ping_ipv6", d.STATUS_ERROR, {"family": 6})

        result = d.summarize_ping("example.com", [failed, execution_error])

        self.assertEqual(result.status, d.STATUS_ERROR)
        self.assertEqual(
            result.summary,
            "Não foi possível concluir o teste de ping devido a erro de execução.",
        )
        self.assertEqual(result.evidence, (failed, execution_error))
        self.assertEqual(result.details["families"], (4, 6))

    def test_summarize_ping_keeps_partial_success_over_execution_error(self):
        execution_error = d.DiagnosticEvidence("ping_ipv4", d.STATUS_ERROR, {"family": 4})
        succeeded = d.DiagnosticEvidence("ping_ipv6", d.STATUS_OK, {"family": 6})

        result = d.summarize_ping("example.com", [execution_error, succeeded])

        self.assertEqual(result.status, d.STATUS_OK)
        self.assertEqual(result.summary, "Teste de ping concluído com sucesso.")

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
