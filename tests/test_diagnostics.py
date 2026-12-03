"""Testes do núcleo estruturado de diagnósticos, sem rede real."""

from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock, call

import diagnostics as d
import executor as ex
import ping_metrics as pm


def completed(code=0, stderr="", stdout=None):
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr=stderr)


def ping_data(code):
    received = 4 if code == 0 else 0
    loss = 0 if received else 100
    return f"--- example.com ping statistics ---\n4 packets transmitted, {received} received, {loss}% packet loss\n"


def invalid_rtt_data(code):
    name = {0: "invalid-rtt-order.txt", 1: "invalid-rtt-no-reply.txt"}[code]
    return (Path(__file__).with_name("fixtures") / name).read_text(encoding="utf-8")


class PingCoreTests(unittest.TestCase):
    def test_invalid_metrics_make_completed_ping_inconclusive(self):
        reply = ping_data(0)
        cases = (
            (1, invalid_rtt_data(1), 0, pm.INVALID),
            (0, invalid_rtt_data(0), 4, pm.INVALID),
            (0, reply + "rtt min/avg/max/mdev = -1/2/3/0 ms\n", 4, pm.INVALID),
            (0, reply + "rtt min/avg/max/mdev = 1/2/Inf/0 ms\n", 4, pm.INVALID),
            (0, reply + "rtt min/avg/max/mdev = 1/NaN/3/0 ms\n", 4, pm.INVALID),
            (0, reply.replace("4 received", "5 received"), None, pm.UNAVAILABLE),
            (0, reply.replace("0% packet loss", "50% packet loss")
             + "rtt min/avg/max/mdev = 1/2/3/0 ms\n", None, pm.KNOWN),
        )
        for code, text, received, rtt_state in cases:
            with self.subTest(code=code, text=text):
                result = d.run_ping("example.test", (4,), Mock(return_value=completed(code, stdout=text)))
                evidence = result.evidence[0]
                metrics = evidence.details["metrics"]
                self.assertEqual(metrics.availability, pm.INVALID)
                self.assertEqual(metrics.rtt_state, rtt_state)
                self.assertEqual(evidence.condition, d.INCONCLUSIVE)
                self.assertEqual(result.outcome, d.INCONCLUSIVE)
                self.assertEqual(evidence.details["returncode"], code)
                self.assertEqual(evidence.details["execution_state"], ex.COMPLETED)
                self.assertEqual(evidence.details["stdout"], text)
                if received is None:
                    self.assertIsNone(metrics.packets)
                else:
                    self.assertEqual(metrics.packets.transmitted, 4)
                    self.assertEqual(metrics.packets.received, received)
                if rtt_state == pm.KNOWN:
                    self.assertEqual(metrics.rtt.average, 2)
                else:
                    self.assertIsNone(metrics.rtt)

    def test_valid_ping_classification_accepts_unavailable_rtt(self):
        reply = ping_data(0)
        timing = "rtt min/avg/max/mdev = 1/2/3/0 ms\n"
        cases = (
            (1, ping_data(1), pm.UNAVAILABLE, d.NO_RESPONSE, d.NO_RESPONSE),
            (0, reply, pm.UNAVAILABLE, d.REPLIED, d.SUCCESS),
            (0, reply + timing, pm.KNOWN, d.REPLIED, d.SUCCESS),
            (0, reply.replace("4 received, 0%", "3 received, 25%") + timing,
             pm.KNOWN, d.REPLIED_WITH_LOSS, d.SUCCESS),
        )
        for code, text, rtt_state, condition, outcome in cases:
            with self.subTest(text=text):
                result = d.run_ping("example.test", (4,), Mock(return_value=completed(code, stdout=text)))
                evidence = result.evidence[0]
                self.assertEqual(evidence.details["metrics"].rtt_state, rtt_state)
                self.assertEqual(evidence.condition, condition)
                self.assertEqual(result.outcome, outcome)

    def test_execution_conditions_take_precedence_over_invalid_metrics(self):
        text = invalid_rtt_data(1)
        cases = (
            (ex.TIMEOUT, -15, None, None, d.TIMEOUT, "Tempo limite de 30 s excedido."),
            (ex.CANCELLED, -15, "SIGINT", None, d.CANCELLED, "Execução cancelada."),
            (ex.START_ERROR, None, None, PermissionError("acesso negado"),
             d.START_ERROR, "PermissionError: acesso negado"),
            (ex.ERROR, -15, None, OSError("falha de supervisão"),
             d.EXECUTION_ERROR, "OSError: falha de supervisão"),
            (ex.COMPLETED, 2, None, None, d.EXECUTION_ERROR, "Network is unreachable"),
        )
        for state, code, reason, exception, condition, message in cases:
            with self.subTest(state=state):
                execution = ex.ExecutionResult((), state, 0, 30, 30, returncode=code,
                                               cancellation_reason=reason, exception=exception,
                                               stdout=text, stderr="Network is unreachable")
                evidence = d.ping_check("example.test", 4, Mock(return_value=execution))
                self.assertEqual(evidence.details["metrics"].availability, pm.INVALID)
                self.assertEqual(evidence.details["metrics"].packets.received, 0)
                self.assertEqual(evidence.condition, condition)
                self.assertEqual(evidence.details["error_message"], message)
                self.assertEqual(evidence.details["returncode"], code)
                self.assertEqual(evidence.details["execution_state"], state)
                self.assertIs(evidence.details["execution"], execution)

    def test_ping_battery_does_not_count_invalid_metrics_as_success_or_failure(self):
        positive = completed(0, stdout=ping_data(0))
        negative = completed(1, stdout=ping_data(1))
        invalid_positive = completed(0, stdout=invalid_rtt_data(0))
        invalid_negative = completed(1, stdout=invalid_rtt_data(1))
        cancel = ex.ExecutionResult((), ex.CANCELLED, 0, 1, 30, returncode=-15,
                                    cancellation_reason="SIGINT")
        cases = (
            (positive, invalid_positive, (d.REPLIED, d.INCONCLUSIVE), d.PARTIAL_SUCCESS),
            (negative, invalid_negative, (d.NO_RESPONSE, d.INCONCLUSIVE), d.INCONCLUSIVE),
            (invalid_positive, invalid_negative, (d.INCONCLUSIVE, d.INCONCLUSIVE), d.INCONCLUSIVE),
            (positive, positive, (d.REPLIED, d.REPLIED), d.SUCCESS),
            (invalid_negative, cancel, (d.INCONCLUSIVE, d.CANCELLED), d.CANCELLED),
        )
        for first, second, conditions, outcome in cases:
            with self.subTest(conditions=conditions):
                result = d.run_ping("example.test", (4, 6), Mock(side_effect=[first, second]))
                self.assertEqual(tuple(item.condition for item in result.evidence), conditions)
                self.assertEqual(result.outcome, outcome)
                self.assertEqual(result.details["families_executed"], (4, 6))
                self.assertEqual(result.details["interruption_reason"], "SIGINT" if outcome == d.CANCELLED else None)
                for evidence, original in zip(result.evidence, (first, second)):
                    if original in (invalid_positive, invalid_negative):
                        metrics = evidence.details["metrics"]
                        self.assertEqual(metrics.availability, pm.INVALID)
                        self.assertEqual(metrics.packets.received, 4 if original is invalid_positive else 0)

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
        runner = Mock(return_value=completed(stdout=ping_data(0)))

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
        evidence = d.ping_check("example.com", 6, Mock(return_value=completed(1, stdout=ping_data(1))))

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
                self.assertEqual(result.details["families_requested"], ())
                self.assertFalse(result.details["complete"])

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

        self.assertEqual(result.status, d.STATUS_WARNING)
        self.assertEqual(result.outcome, d.PARTIAL_SUCCESS)
        self.assertEqual(result.evidence, (failed, succeeded))
        self.assertEqual(result.details["families"], (4, 6))

    def test_summarize_ping_preserves_execution_error_without_success(self):
        failed = d.DiagnosticEvidence("ping_ipv4", d.STATUS_FAIL, {"family": 4})
        execution_error = d.DiagnosticEvidence("ping_ipv6", d.STATUS_ERROR, {"family": 6})

        result = d.summarize_ping("example.com", [failed, execution_error])

        self.assertEqual(result.status, d.STATUS_ERROR)
        self.assertEqual(
            result.summary,
            "Resultado inconclusivo.",
        )
        self.assertEqual(result.evidence, (failed, execution_error))
        self.assertEqual(result.details["families"], (4, 6))

    def test_summarize_ping_keeps_partial_success_over_execution_error(self):
        execution_error = d.DiagnosticEvidence("ping_ipv4", d.STATUS_ERROR, {"family": 4})
        succeeded = d.DiagnosticEvidence("ping_ipv6", d.STATUS_OK, {"family": 6})

        result = d.summarize_ping("example.com", [execution_error, succeeded])

        self.assertEqual(result.status, d.STATUS_WARNING)
        self.assertEqual(result.outcome, d.PARTIAL_SUCCESS)

    def test_run_ping_executes_all_families_and_reports_total_failure(self):
        runner = Mock(side_effect=[completed(1, stdout=ping_data(1))] * 2)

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
            "Nenhuma resposta nas famílias testadas.",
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
                self.assertEqual(result.summary, "Execução concluída.")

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

                expected = d.STATUS_OK if codes == (0, 0) else d.STATUS_WARNING if 0 in codes else d.STATUS_ERROR
                self.assertEqual(result.status, expected)
                self.assertEqual(tuple(item.details["returncode"] for item in result.evidence), codes)
                self.assertEqual(result.details["families"], (4, 6))
                self.assertEqual(runner.call_count, 2)
                if 0 not in codes:
                    self.assertEqual(result.summary, "Erro de execução do Traceroute.")

    def test_trace_without_families_is_skipped(self):
        runner, exists = Mock(), Mock()
        result = d.run_trace("example.com", iter(()), runner, exists)

        runner.assert_not_called()
        exists.assert_not_called()
        self.assertEqual(result.status, d.STATUS_SKIPPED)
        self.assertEqual(result.summary, "Nenhum traceroute foi executado.")
        self.assertEqual(result.evidence, ())
        self.assertEqual(result.details["families"], ())


class DiagnosticOutcomeTests(unittest.TestCase):
    def test_required_ping_aggregation_matrix(self):
        reply = completed(stdout=ping_data(0))
        fail = completed(1, stdout=ping_data(1))
        error = completed(2, stderr="falha temporária na resolução")
        timeout = ex.ExecutionResult((), ex.TIMEOUT, 0, 31, 30, returncode=-15,
                                     stdout=ping_data(1), output_partial=True)
        cancel = ex.ExecutionResult((), ex.CANCELLED, 0, 1, 30, returncode=-15,
                                    output_partial=True, cancellation_reason="SIGINT")
        for values, expected in (
            ([reply, reply], d.SUCCESS),
            ([reply, fail], d.PARTIAL_SUCCESS),
            ([reply, timeout], d.PARTIAL_SUCCESS),
            ([reply, error], d.PARTIAL_SUCCESS),
            ([fail, fail], d.NO_RESPONSE),
            ([fail, error], d.INCONCLUSIVE),
            ([timeout, timeout], d.INCONCLUSIVE),
            ([error, error], d.INCONCLUSIVE),
            ([cancel], d.CANCELLED),
            ([reply, cancel], d.CANCELLED),
        ):
            with self.subTest(values=values):
                run = Mock(side_effect=values)
                result = d.run_ping("example.com", (4, 6), run)
                self.assertEqual(result.outcome, expected)
                self.assertEqual(result.details["families_requested"], (4, 6))
                self.assertEqual(result.details["families_executed"], (4, 6)[:len(values)])
                self.assertEqual(result.details["families_not_executed"], (6,) if len(values) == 1 else ())
                self.assertEqual(result.details["complete"], expected != d.CANCELLED)
                self.assertEqual(run.call_count, len(values))
                for evidence, original in zip(result.evidence, values):
                    if original is error:
                        self.assertEqual(evidence.condition, d.EXECUTION_ERROR)
                        self.assertEqual(evidence.details["error_message"], original.stderr)
                    if original is timeout:
                        self.assertEqual(evidence.condition, d.TIMEOUT)
                        self.assertEqual(evidence.details["metrics"].packets.received, 0)
                if expected == d.CANCELLED:
                    self.assertEqual(result.details["interruption_reason"], "SIGINT")
                    self.assertEqual(result.status, d.STATUS_SKIPPED)
                    if len(values) == 2:
                        self.assertEqual(result.evidence[0].condition, d.REPLIED)

    def test_ping_condition_does_not_certify_missing_or_conflicting_evidence(self):
        cases = (
            (completed(1), d.INCONCLUSIVE),
            (completed(0, stdout="formato alheio"), d.INCONCLUSIVE),
            (completed(1, stdout=ping_data(0)), d.INCONCLUSIVE),
            (completed(0, stdout=ping_data(1)), d.INCONCLUSIVE),
            (completed(1, stdout="--- example.com ping statistics ---\n0 packets transmitted, 0 received\n"), d.INCONCLUSIVE),
            (completed(0, stdout="(DIFFERENT ADDRESS!)\n" + ping_data(0)), d.INCONCLUSIVE),
            (completed(0, stdout=ping_data(0).replace("4 received, 0%", "3 received, 25%")), d.REPLIED_WITH_LOSS),
        )
        for original, expected in cases:
            with self.subTest(original=original):
                evidence = d.ping_check("example.com", 4, Mock(return_value=original))
                self.assertEqual(evidence.condition, expected)

    def test_presentation_loss_and_unknown_cleanup_are_not_capture_loss(self):
        presentation = ex.PresentationResult(("stdout",), 5, 0, None, None, None)
        cleanup = ex.CleanupResult(False, False, ex.REAPED, ex.GroupObservation(ex.GROUP_UNKNOWN))
        original = ex.ExecutionResult((), ex.COMPLETED, 0, 3, 30, returncode=0,
                                      stdout=ping_data(0), cleanup=cleanup, presentation=presentation)
        evidence = d.ping_check("example.com", 4, Mock(return_value=original))
        self.assertIs(evidence.details["execution"], original)
        self.assertEqual(evidence.condition, d.REPLIED)
        self.assertEqual(evidence.details["duration"], 3)
        self.assertFalse(cleanup.complete)
        self.assertFalse(presentation.complete)

    def test_truncated_capture_preserves_partially_known_counts(self):
        original = ex.ExecutionResult((), ex.COMPLETED, 0, 3, 30, returncode=0,
                                      stdout=ping_data(0), stdout_truncated=True)
        evidence = d.ping_check("example.com", 4, Mock(return_value=original))
        self.assertEqual(evidence.condition, d.INCONCLUSIVE)
        self.assertEqual(evidence.details["metrics"].packet_state, "partial")
        self.assertEqual(evidence.details["metrics"].packets.received, 4)
        self.assertEqual(evidence.details["returncode"], 0)

    def test_cancellation_between_families_and_before_start(self):
        for pre in (True, False):
            token = ex.Cancellation()
            def reply(_):
                token.cancel("SIGTERM")
                return completed(stdout=ping_data(0))
            if pre:
                token.cancel("SIGTERM")
            runner = Mock(side_effect=reply)
            result = d.run_ping("example.com", (4, 6), runner, cancellation=token)
            self.assertEqual(result.outcome, d.CANCELLED)
            self.assertEqual(result.details["families_executed"], () if pre else (4,))
            self.assertEqual(result.details["families_not_executed"], (4, 6) if pre else (6,))
            self.assertEqual(runner.call_count, 0 if pre else 1)

    def test_trace_cancel_timeout_and_missing_tools_never_claim_arrival(self):
        timeout = ex.ExecutionResult((), ex.TIMEOUT, 0, 180, 180, returncode=-15)
        cancel = ex.ExecutionResult((), ex.CANCELLED, 0, 1, 30, returncode=-15,
                                    cancellation_reason="SIGTERM")
        for results, expected in (([completed(), cancel], d.CANCELLED),
                                  ([completed(), timeout], d.PARTIAL_COMPLETION),
                                  ([timeout, timeout], d.TIMEOUT)):
            exists = Mock(return_value=True)
            checked = d.run_trace("example.com", (4, 6), Mock(side_effect=results), exists)
            self.assertEqual(checked.outcome, expected)
            self.assertEqual(len(checked.evidence), 2)
            self.assertEqual(exists.call_args_list, [call("traceroute"), call("traceroute")])
            self.assertTrue(all(item.details["destination_reached"] is None for item in checked.evidence))
        run = Mock()
        absent = d.run_trace("::1", (6,), run, Mock(return_value=False))
        run.assert_not_called()
        self.assertEqual(absent.details["families_not_executed"], (6,))
        self.assertFalse(absent.details["complete"])

if __name__ == "__main__":
    unittest.main()
