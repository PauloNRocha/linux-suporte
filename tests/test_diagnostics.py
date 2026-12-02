"""Testes do núcleo estruturado de diagnósticos, sem rede real."""

import subprocess
import unittest
from unittest.mock import Mock, call

import diagnostics as d
import executor as ex


def completed(code=0, stderr=""):
    return subprocess.CompletedProcess([], code, stderr=stderr)


class PingCoreTests(unittest.TestCase):
    def test_timeout_is_execution_error_even_with_ping_no_reply_code(self):
        execution = ex.ExecutionResult((), ex.TIMEOUT, 0, 30, 30, returncode=1, stderr="parcial")
        result = d.run_ping("example.com", (4,), Mock(return_value=execution))
        self.assertEqual(result.status, d.STATUS_ERROR)
        evidence = result.evidence[0]
        self.assertIn("Tempo limite", evidence.details["error_message"])
        self.assertIs(evidence.details["execution"], execution)
        self.assertNotIn("Nenhum ping", result.summary)

    def test_cancelled_battery_stops_before_next_family(self):
        execution = ex.ExecutionResult((), ex.CANCELLED, 0, 0, 30, cancellation_reason="SIGINT")
        runner = Mock(return_value=execution)
        result = d.run_ping("example.com", (4, 6), runner)
        self.assertEqual(result.status, d.STATUS_SKIPPED)
        self.assertIn("cancelado", result.summary)
        runner.assert_called_once_with(["ping", "-4", "-c", "4", "example.com"])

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


class TraceCoreTests(unittest.TestCase):
    def test_timeout_does_not_use_fallback(self):
        execution = ex.ExecutionResult((), ex.TIMEOUT, 0, 180, 180, returncode=0, output_partial=True)
        exists = Mock(return_value=True)
        runner = Mock(return_value=execution)
        result = d.run_trace("::1", (6,), runner, exists)
        self.assertEqual(result.status, d.STATUS_ERROR)
        self.assertIn("Tempo limite", result.evidence[0].details["error_message"])
        exists.assert_called_once_with("traceroute")
        runner.assert_called_once_with(["traceroute", "-6", "::1"])

    def test_trace_check_records_tool_family_and_command(self):
        for tool in ("traceroute", "tracepath"):
            for family in (4, 6):
                with self.subTest(tool=tool, family=family):
                    runner = Mock(return_value=completed())
                    exists = Mock(side_effect=lambda name: name == tool)

                    evidence = d.trace_check("example.com", family, runner, exists)

                    args = [tool, f"-{family}", "example.com"]
                    runner.assert_called_once_with(args)
                    self.assertEqual(evidence.name, f"traceroute_ipv{family}")
                    self.assertEqual(evidence.status, d.STATUS_OK)
                    self.assertEqual(evidence.details["tool"], tool)
                    self.assertEqual(evidence.details["command"], tuple(args))
                    self.assertEqual(evidence.details["host"], "example.com")
                    self.assertEqual(evidence.details["family"], family)
                    self.assertEqual(evidence.details["returncode"], 0)
                    self.assertIsNone(evidence.details["destination_reached"])

    def test_zero_return_does_not_claim_destination_reached(self):
        outputs = (
            " 1  * * *\n30  * * *\n",
            "     Too many hops: pmtu 1500\n     Resume: pmtu 1500\n",
            " 1:  127.0.0.1  0.1ms reached\n",
        )
        for output in outputs:
            with self.subTest(output=output):
                response = subprocess.CompletedProcess([], 0, stdout=output, stderr="")
                evidence = d.trace_check("example.com", 4, Mock(return_value=response), Mock(return_value=True))
                result = d.summarize_trace("example.com", [evidence])

                self.assertEqual(result.status, d.STATUS_OK)
                self.assertIsNone(evidence.details["destination_reached"])
                self.assertEqual(result.summary, "Execução do traceroute concluída.")

    def test_nonzero_returns_preserve_errors_and_do_not_trigger_fallback(self):
        for tool in ("traceroute", "tracepath"):
            for code in (1, 2, 127, -15):
                with self.subTest(tool=tool, code=code):
                    message = f"{tool}: não foi possível executar\n"
                    runner = Mock(return_value=completed(code, message))
                    exists = Mock(side_effect=lambda name: name == tool)

                    evidence = d.trace_check("example.com", 6, runner, exists)

                    self.assertEqual(evidence.status, d.STATUS_ERROR)
                    self.assertEqual(evidence.details["error_message"], message.strip())
                    self.assertEqual(evidence.details["returncode"], code)
                    self.assertIsNone(evidence.details["destination_reached"])
                    runner.assert_called_once_with([tool, "-6", "example.com"])
                    if tool == "traceroute":
                        exists.assert_called_once_with("traceroute")

    def test_missing_tools_return_error_without_executing(self):
        runner = Mock(side_effect=AssertionError("Sem ferramenta não deve executar"))
        evidence = d.trace_check("::1", 6, runner, Mock(return_value=False))

        runner.assert_not_called()
        self.assertEqual(evidence.status, d.STATUS_ERROR)
        self.assertIsNone(evidence.details["tool"])
        self.assertIsNone(evidence.details["returncode"])
        self.assertEqual(evidence.details["command"], ())
        self.assertEqual(evidence.details["error_message"], "Nem 'traceroute' nem 'tracepath' estão instalados.")

    def test_empty_stderr_has_explicit_fallback_reason(self):
        evidence = d.trace_check("::1", 6, Mock(return_value=completed(1, None)), Mock(return_value=True))
        self.assertEqual(evidence.status, d.STATUS_ERROR)
        self.assertEqual(evidence.details["error_message"], "traceroute encerrou com código 1 sem mensagem adicional.")

    def test_trace_aggregate_preserves_partial_success_and_evidence(self):
        for codes in ((0, 0), (0, 1), (1, 0), (1, 2)):
            with self.subTest(codes=codes):
                runner = Mock(side_effect=[completed(code, "erro" if code else "") for code in codes])
                result = d.run_trace("example.com", (4, 6), runner, Mock(return_value=True))

                self.assertEqual(result.status, d.STATUS_OK if 0 in codes else d.STATUS_ERROR)
                self.assertEqual(tuple(item.details["returncode"] for item in result.evidence), codes)
                self.assertEqual(result.details["families"], (4, 6))
                self.assertEqual(runner.call_count, 2)
                if 0 not in codes:
                    self.assertEqual(result.summary, "Não foi possível concluir o traceroute devido a erro de execução.")

    def test_trace_without_families_is_skipped(self):
        runner, exists = Mock(), Mock()
        result = d.run_trace("example.com", iter(()), runner, exists)

        runner.assert_not_called()
        exists.assert_not_called()
        self.assertEqual(result.status, d.STATUS_SKIPPED)
        self.assertEqual(result.summary, "Nenhum traceroute foi executado.")
        self.assertEqual(result.evidence, ())
        self.assertEqual(result.details["families"], ())


if __name__ == "__main__":
    unittest.main()
