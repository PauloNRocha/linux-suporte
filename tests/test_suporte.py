"""Paridade da v0.2.8 e falhas recuperáveis, sem rede nem instalação real."""
import contextlib
import importlib
import io
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import ANY, Mock, call, patch

import suporte as s
from test_diagnostics import invalid_rtt_data, ping_data

ROOT = Path(__file__).resolve().parents[1]
VALID4 = ("8.8.8.8", "127.0.0.1", "192.168.1.1", "10.0.0.1", "0.0.0.0", "255.255.255.255")
INVALID4 = ("999.1.1.1", "256.0.0.1", "example.com", "1.2.3", "1.2.3.4.5", "-1.2.3.4", "1234.2.3.4")
VALID6 = ("2001:db8::1", "::1", "::", "fe80::1%eth0", "::ffff:192.168.1.1",
          "2001:db8:0:1:1:1:1:1", "fe80::1%2", "fe80::1%enp0s3.10",
          "::ffff:127.0.0.1")
INVALID6 = ("8.8.8.8", "1::2::3", "12345::1", "de:ad:be:ef:00:01", "2001:db8:::1",
            "gggg::1", "2001:db8:192.0.2.1", "::ffff:999.1.1.1", "fe80::1%",
            "fe80::1%eth0%bad", "1:2:3:4:5:6:7:8:9", "1:2:3:4:5:6:7:8:",
            "fe80::1%eth/0", "fe80::1%eth 0")
NUMERIC_IPV4 = (
    "001.002.003.004", "010.000.000.001", "010.000.000.009", "0177.0.0.1",
    "127.1", "127.0.1", "2130706433", "4294967296", "0x7f000001", "0x", "0x7f.01",
    "0X7F.0.0.0x1", "256.0.0.1", "1.2.3.4.5", "1..2", "+127.1", "-127.1", "7",
    "127.1.", "127.0.0.1.", "１２７。１",
)
INVALID_IPV4_IN_IPV6 = (
    "::ffff:001.002.003.004", "::ffff:010.000.000.001", "::ffff:0177.0.0.1",
    "::ffff:0x7f.0.0.1", "::ffff:127.1", "::ffff:2130706433", "::ffff:256.0.0.1",
)
NUMERIC_URLS = (
    "https://127.1:443/path?host=example.com",
    "http://user:pass@0x7f000001:80/",
    "https://%31%32%37%2e1/",
    "https://[::ffff:010.000.000.001%eth0]:65535/",
    "010.000.000.001:0",
)
HOSTS = {
    "8.8.8.8": "8.8.8.8", "8.8.8.8:53": "8.8.8.8",
    "https://uol.com.br/games?a=1#x": "uol.com.br",
    "[2001:db8::1]": "2001:db8::1", "[2001:db8::1]:443": "2001:db8::1",
    "https://[2001:db8::1]:443/test": "2001:db8::1", "2001:db8::1": "2001:db8::1",
    "   example.com   ": "example.com", "example.com:443": "example.com",
    "tcp://user:pass@example.com:80/path": "example.com", "uol.com.br/games": "uol.com.br",
    "example.com?q=1": "example.com", "example.com#fragment": "example.com",
    "[fe80::1%eth0]:80": "fe80::1%eth0", "::ffff:192.168.1.1": "::ffff:192.168.1.1",
    "\x1b[A\t example.com\n": "example.com", "\x1b[A": "", "": "", "   ": "",
}


def completed(args=None, code=0, stdout="", stderr=None):
    return subprocess.CompletedProcess(args or [], code, stdout=stdout, stderr=stderr)


def execution(args, code=0, **changes):
    state = changes.pop("state", s.ex.COMPLETED)
    return s.ex.ExecutionResult(tuple(args), state, 0, 0, 30, code, **changes)


class QuietTest(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.out, self.err = io.StringIO(), io.StringIO()
        self.stack.enter_context(contextlib.redirect_stdout(self.out))
        self.stack.enter_context(contextlib.redirect_stderr(self.err))
        # Uma falha de mock jamais deve alcançar comandos/instalações reais.
        self.external = self.stack.enter_context(patch.object(s.subprocess, "run", side_effect=AssertionError("Instalação não mockada")))
        self.managed = self.stack.enter_context(patch.object(s.ex, "execute", side_effect=AssertionError("Diagnóstico não mockado")))


class ParserTests(QuietTest):
    def test_version(self):
        self.assertEqual(s.VERSION, "0.5.0")

    def test_host(self):
        for value, expected in HOSTS.items():
            with self.subTest(value=value):
                self.assertEqual(s.extrair_host(value), expected)

    def test_scheme_inside_path_or_query_does_not_change_destination(self):
        for value in (
            "srv.intra/https://outro.test",
            "srv.intra?url=https://outro.test",
            "https://srv.intra/https://outro.test",
        ):
            with self.subTest(value=value):
                self.assertEqual(s.extrair_host(value), "srv.intra")

    def test_preserves_internal_names_idn_fqdn_and_literal_spelling(self):
        for value in ("a", "srv_1.intra", "ação.test", "exemplo.test.",
                      "host-127", "127.intra.", "1.2.intra", "0x7f.lab", "nó27.42",
                      "42.ação.test", "fe80::1%eth0", "::ffff:7f00:1"):
            with self.subTest(value=value):
                self.assertEqual(s.extrair_host(value), value)
        self.assertEqual(s.extrair_host("https://127.0.0.1:0/"), "127.0.0.1")
        self.assertEqual(s.extrair_host("https://[::ffff:127.0.0.1]:443/"), "::ffff:127.0.0.1")
        self.assertEqual(s.extrair_host("https://[fe80::1%eth0]:65535/"), "fe80::1%eth0")

    def test_rejects_noncanonical_numeric_ipv4(self):
        for value in NUMERIC_IPV4:
            with self.subTest(value=value):
                self.assertFalse(s.is_ipv4_literal(value))
                self.assertEqual(s.extrair_host(value), "")

    def test_rejects_invalid_ipv4_tails_and_numeric_urls(self):
        for value in INVALID_IPV4_IN_IPV6:
            with self.subTest(value=value):
                self.assertFalse(s.is_ipv6_literal(value))
                self.assertEqual(s.extrair_host(value), "")
        for value in NUMERIC_URLS:
            with self.subTest(value=value):
                self.assertEqual(s.extrair_host(value), "")

    def test_ipv4(self):
        for value in VALID4 + INVALID4:
            with self.subTest(value=value):
                self.assertEqual(s.is_ipv4_literal(value), value in VALID4)
        for value in VALID4:
            with self.subTest(value=value):
                self.assertEqual(s.extrair_host(value), value)

    def test_ipv6(self):
        for value in VALID6 + INVALID6:
            with self.subTest(value=value):
                self.assertEqual(s.is_ipv6_literal(value), value in VALID6)

    def test_unspecified_and_option_injection(self):
        for value in ("::", "[::]", "https://[::]:80/"):
            self.assertEqual(s.extrair_host(value), "::")
        for value in ("-f", "--help", "https://-f/", " -c10 "):
            self.assertEqual(s.extrair_host(value), "")

    def test_auto_protocol(self):
        with patch.object(s, "ask", side_effect=AssertionError("Literal não deve perguntar")):
            for host in VALID4 + VALID6:
                self.assertEqual(s.choose_protocol(host), "1" if host in VALID4 else "2")

    def test_protocol_choices_default_retry_and_invalid_ipv6(self):
        for answer, expected in (("1", "1"), ("2", "2"), ("3", "3"), ("", "3")):
            with patch.object(s, "ask", side_effect=["bad", answer]) as ask:
                self.assertEqual(s.choose_protocol("example.com"), expected)
                self.assertEqual(ask.call_count, 2)
        for host in INVALID6:
            if s.is_ipv4_literal(host):
                continue  # IPv4 válido é inválido como IPv6, mas continua automático.
            with patch.object(s, "ask", return_value="1") as ask:
                self.assertEqual(s.choose_protocol(host), "1")
                ask.assert_called_once()


class DependencyTests(QuietTest):
    def test_package_matrix(self):
        for pm in ("apt", "apt-get", "dnf", "yum", "pacman"):
            expected = ("iputils-ping" if pm in ("apt", "apt-get") else "iputils",
                        "iproute" if pm in ("dnf", "yum") else "iproute2", "traceroute")
            for command, package in zip(("ping", "ip", "traceroute"), expected):
                self.assertEqual(s.package_for_cmd(command, pm), package)
            self.assertEqual(s.package_for_cmd("unknown", pm), "")
        self.assertEqual(s.package_for_cmd("ping", "unknown"), "")

    def test_manager_priority(self):
        managers = ["apt-get", "apt", "dnf", "yum", "pacman"]
        for index, expected in enumerate(managers):
            with patch.object(s, "has_cmd", side_effect=lambda cmd: cmd in managers[index:]):
                self.assertEqual(s.detect_pkg_manager(), expected)
        with patch.object(s, "has_cmd", return_value=False):
            self.assertEqual(s.detect_pkg_manager(), "")

    def test_has_cmd(self):
        for path in (None, "/usr/bin/ping"):
            with patch.object(s.shutil, "which", return_value=path):
                self.assertEqual(s.has_cmd("ping"), path is not None)

    def test_existing_dependency(self):
        with patch.object(s, "has_cmd", return_value=True), patch.object(s, "ask") as ask:
            self.assertTrue(s.ensure_cmd("ping", "teste"))
            ask.assert_not_called()

    def test_missing_no_manager_or_mapping(self):
        for pm in ("", "apt"):
            with patch.object(s, "has_cmd", return_value=False), patch.object(s, "detect_pkg_manager", return_value=pm), patch.object(s, "ask") as ask:
                self.assertFalse(s.ensure_cmd("unknown", "teste"))
                ask.assert_not_called()

    def test_declined_installation(self):
        for answer in ("", "n", "yes"):
            with patch.object(s, "has_cmd", return_value=False), patch.object(s, "detect_pkg_manager", return_value="apt"), patch.object(s, "ask", return_value=answer), patch.object(s, "install_pkg") as install:
                self.assertFalse(s.ensure_cmd("ping", "teste"))
                install.assert_not_called()

    def test_authorized_installation_and_recheck(self):
        for installed, available in ((True, True), (True, False), (False, False)):
            with patch.object(s, "has_cmd", side_effect=[False, available]), patch.object(s, "detect_pkg_manager", return_value="dnf"), patch.object(s, "ask", return_value="SIM"), patch.object(s, "install_pkg", return_value=installed) as install:
                self.assertEqual(s.ensure_cmd("ping", "teste"), installed and available)
                install.assert_called_once_with("iputils")

    def test_install_commands_root_and_sudo(self):
        for pm in ("apt", "apt-get", "dnf", "yum", "pacman"):
            for uid in (0, 1000):
                with self.subTest(pm=pm, uid=uid), patch.object(s, "detect_pkg_manager", return_value=pm), patch.object(s.os, "geteuid", return_value=uid), patch.object(s, "has_cmd", return_value=True), patch.object(s.subprocess, "run", return_value=completed()) as run:
                    self.assertTrue(s.install_pkg("traceroute"))
                    args = [pm, "-S", "--noconfirm", "traceroute"] if pm == "pacman" else [pm, "install", "-y", "traceroute"]
                    run.assert_called_once_with((["sudo"] if uid else []) + args, check=False)

    def test_install_failure_no_sudo_no_manager(self):
        with patch.object(s, "detect_pkg_manager", return_value=""):
            self.assertFalse(s.install_pkg("traceroute"))
        with patch.object(s, "detect_pkg_manager", return_value="apt"), patch.object(s.os, "geteuid", return_value=1000), patch.object(s, "has_cmd", return_value=False):
            self.assertFalse(s.install_pkg("traceroute"))
        with patch.object(s, "detect_pkg_manager", return_value="apt"), patch.object(s.os, "geteuid", return_value=0), patch.object(s.subprocess, "run", return_value=completed(code=1)):
            self.assertFalse(s.install_pkg("traceroute"))


class DiagnosticTests(QuietTest):
    def test_inconsistent_ping_metrics_make_cli_summary_inconclusive(self):
        for code, received in ((0, 4), (1, 0)):
            with self.subTest(code=code):
                self.out.seek(0)
                self.out.truncate()
                text = invalid_rtt_data(code)

                def managed(args, **options):
                    options["on_output"]("stdout", text)
                    return execution(args, code, stdout=text)

                self.managed.side_effect = managed
                with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", side_effect=["example.test", "1"]):
                    s.teste_ping()
                output = self.out.getvalue()
                self.assertIn(text, output)
                self.assertIn(f"Recebidos: {received}", output)
                self.assertIn("Métricas: Valores inválidos ou inconsistentes.", output)
                self.assertIn("Resultado geral: Resultado inconclusivo.", output)
                self.assertNotIn("Sucesso integral.", output)
                self.assertNotIn("Nenhuma resposta", output)

    def test_icmp_error_without_echo_reply_preserves_original_error_and_no_response(self):
        error = "From 192.0.2.1 icmp_seq=1 Destination Host Unreachable"
        text = error + "\n" + ping_data(1).replace("0 received,", "0 received, +4 errors,")

        def managed(args, **options):
            options["on_output"]("stdout", text)
            return execution(args, 1, stdout=text)

        self.managed.side_effect = managed
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", side_effect=["lab.test", "1"]):
            s.teste_ping()
        output = self.out.getvalue()
        self.assertIn(error, output)
        self.assertIn("Erros reportados: 4", output)
        self.assertIn("Nenhuma resposta ao Ping recebida durante o teste.", output)
        self.assertNotIn("Destino respondeu", output)

    def test_conflict_summary_distinguishes_reported_address_and_reply_source(self):
        cases = (
            ("192.0.2.40", "64 bytes from 192.0.2.41: icmp_seq=1 (DIFFERENT ADDRESS!)\n"),
            ("2001:db8::40", ""),
        )
        for address, warning in cases:
            with self.subTest(address=address):
                self.out.seek(0)
                self.out.truncate()
                text = f"PING lab.test ({address}) 56 data bytes\n" + warning + ping_data(0)

                def managed(args, **options):
                    options["on_output"]("stdout", text)
                    return execution(args, 0, stdout=text)

                self.managed.side_effect = managed
                with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", side_effect=["lab.test", "1"]):
                    s.teste_ping()
                output = self.out.getvalue()
                self.assertIn(text, output)
                self.assertIn(f"Endereço informado pelo comando: {address}", output)
                self.assertIn("Inconsistência de endereço. Origem das respostas indeterminada.", output)
                self.assertIn("Resultado geral: Resultado inconclusivo.", output)
                self.assertNotIn("Destino respondeu", output)

    def test_progressive_ping_and_partial_summary_show_zero_and_unavailable(self):
        def managed(args, **options):
            code = 1 if args[1] == "-6" else 0
            text = ping_data(code)
            options["on_output"]("stdout", text)
            return execution(args, code, stdout=text)

        self.managed.side_effect = managed
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", side_effect=["example.com", ""]):
            s.teste_ping()
        output = self.out.getvalue()
        summary = output.index("===== RESUMO PING =====")
        self.assertLess(output.index("4 packets transmitted"), summary)
        self.assertIn("IPv4\n", output[summary:])
        self.assertIn("Perda: 0%", output[summary:])
        self.assertIn("IPv6\n", output[summary:])
        self.assertIn("Recebidos: 0", output[summary:])
        self.assertIn("RTT: Indisponível", output[summary:])
        self.assertIn("Resultado geral: Sucesso parcial.", output[summary:])

    def test_cancelled_battery_prints_previous_success_then_exits_130(self):
        def managed(args, **options):
            if args[1] == "-4":
                return execution(args, stdout=ping_data(0))
            options["cancellation"].cancel("SIGTERM")
            return execution(args, -15, state=s.ex.CANCELLED, cancellation_reason="SIGTERM")

        self.managed.side_effect = managed
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", side_effect=["1", "example.com", ""]):
            self.assertEqual(s.cli(), 130)
        self.assertEqual(self.managed.call_count, 2)
        output = self.out.getvalue()
        self.assertIn("Destino respondeu.", output)
        self.assertIn("Execução cancelada.", output)
        self.assertIn("Resultado geral: Ping cancelado.", output)

    def test_ping_calls(self):
        for host, answers, families in (("8.8.8.8", [], (4,)), ("::", [], (6,)), ("fe80::1%eth0", [], (6,)), ("https://[::1]:443/x", [], (6,)), ("example.com", [""], (4, 6)), ("example.com", ["1"], (4,)), ("example.com", ["2"], (6,))):
            with self.subTest(host=host, families=families), patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", side_effect=[host] + answers), patch.object(s, "run_command", return_value=completed()) as run:
                s.teste_ping()
                self.assertEqual(run.call_args_list, [call(["ping", f"-{f}", "-c", "4", s.extrair_host(host)], cancellation=ANY) for f in families])

    def test_trace_calls_and_precedence(self):
        for tool in ("traceroute", "tracepath"):
            for host, answers, families in (("8.8.8.8", [], (4,)), ("::1", [], (6,)), ("example.com", [""], (4, 6)), ("example.com", ["1"], (4,)), ("example.com", ["2"], (6,))):
                with patch.object(s, "has_cmd", side_effect=lambda c: c == tool or (tool == "traceroute" and c == "tracepath")), patch.object(s, "ask", side_effect=[host] + answers), patch.object(s, "run_command", return_value=completed()) as run, patch.object(s, "ensure_cmd") as ensure:
                    s.teste_traceroute()
                    self.assertEqual(run.call_args_list, [call([tool, f"-{f}", host], cancellation=ANY) for f in families])
                    ensure.assert_not_called()

    def test_trace_absence_and_install(self):
        with patch.object(s, "has_cmd", return_value=False), patch.object(s, "ensure_cmd", return_value=False) as ensure, patch.object(s, "ask") as ask:
            s.teste_traceroute()
            ensure.assert_called_once_with("traceroute", "executar o teste de traceroute")
            ask.assert_not_called()
            self.assertFalse(s._run_trace("-4", "example.com"))
        with patch.object(s, "has_cmd", side_effect=[False, False, True]), patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "ask", return_value="::1"), patch.object(s, "run_command", return_value=completed()) as run:
            s.teste_traceroute()
            run.assert_called_once_with(["traceroute", "-6", "::1"], cancellation=ANY)

    def test_trace_cli_preserves_partial_result_and_original_error(self):
        message = "traceroute: não há endereço para a família solicitada\n"
        def managed(args, **options):
            code = 2 if "-6" in args else 0
            if code:
                options["on_output"]("stderr", message)
            return execution(args, code, stderr=message if code else "")

        self.managed.side_effect = managed
        with patch.object(s, "has_cmd", return_value=True), patch.object(s, "ask", side_effect=["example.com", "3"]), patch.object(s.diag, "summarize_trace", wraps=s.diag.summarize_trace) as summarize:
            s.teste_traceroute()

        evidence = summarize.call_args.args[1]
        self.assertEqual([item.status for item in evidence], [s.diag.STATUS_OK, s.diag.STATUS_ERROR])
        self.assertEqual(evidence[1].details["error_message"], message.strip())
        self.assertIn(message, self.err.getvalue())
        self.assertIn("Resultado geral: Execução parcialmente concluída.", self.out.getvalue())
        self.assertIn("Erro de execução do rastreamento.", self.out.getvalue())
        for invocation in self.managed.call_args_list:
            self.assertEqual(invocation.kwargs["timeout"], 180)
            self.assertIsInstance(invocation.kwargs["cancellation"], s.ex.Cancellation)

    def test_trace_tool_disappearing_after_prompt_is_recoverable(self):
        with patch.object(s, "has_cmd", side_effect=[True, False, False]), patch.object(s, "ask", return_value="::1"), patch.object(s, "run_command") as run:
            s.teste_traceroute()

        run.assert_not_called()
        self.assertIn("Nem 'traceroute' nem 'tracepath'", self.out.getvalue())
        self.assertIn("Erro de execução do Traceroute.", self.out.getvalue())
        self.assertNotIn("[OK]", self.out.getvalue())

    def test_ping_absent(self):
        with patch.object(s, "ensure_cmd", return_value=False), patch.object(s, "ask") as ask:
            s.teste_ping()
            ask.assert_not_called()

    def test_invalid_input_no_command(self):
        for fn in (s.teste_ping, s.teste_traceroute):
            for host in (
                "", "\x1b[A", "--help", "srv interno", "srv\tintra",
                "srv\x00intra", "srv\x1b[Aintra", "srv\nintra",
                "999.1.1.1", "1::2::3", "[1::2::3]",
                "[::1]:x", "[srv.intra]", "srv.intra:65536", "srv.intra:",
            ):
                with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "has_cmd", return_value=True), patch.object(s, "ask", return_value=host), patch.object(s, "run_command") as run:
                    fn()
                    run.assert_not_called()

    def test_ambiguous_ipv4_returns_to_menu_without_diagnostics(self):
        for option in ("1", "2"):
            for host in (*NUMERIC_IPV4, *NUMERIC_URLS, "::ffff:010.000.000.001"):
                self.out.seek(0)
                self.out.truncate()
                self.err.seek(0)
                self.err.truncate()
                with self.subTest(option=option, host=host), contextlib.ExitStack() as stack:
                    stack.enter_context(patch.object(s, "has_cmd", return_value=True))
                    ask = stack.enter_context(patch.object(s, "ask", side_effect=[option, host, "", "q"]))
                    choose = stack.enter_context(patch.object(s, "choose_protocol", return_value="1"))
                    self.assertEqual(s.main(), 0)
                    choose.assert_not_called()
                    self.external.assert_not_called()
                    self.managed.assert_not_called()
                    self.assertIn("IPv4 em formato decimal", self.err.getvalue())
                    self.assertIn("nenhum diagnóstico foi executado", self.err.getvalue())
                    self.assertEqual(self.out.getvalue().count("Escolha uma opção:"), 2)
                    self.assertIn("voltar ao menu", ask.call_args_list[2].args[0])

    def test_partial_and_total_failures(self):
        for fn in (s.teste_ping, s.teste_traceroute):
            for codes in ((1, 1), (1, 0), (0, 1)):
                self.out.seek(0)
                self.out.truncate()
                with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "has_cmd", return_value=True), patch.object(s, "ask", side_effect=["example.com", ""]), patch.object(s, "run_command", side_effect=[completed(code=c, stdout=ping_data(c)) for c in codes]) as run:
                    fn()
                    self.assertEqual(run.call_count, 2)
                    if fn == s.teste_ping:
                        expected = "Sucesso parcial." if 0 in codes else "Nenhuma resposta nas famílias testadas."
                    else:
                        expected = "Execução parcialmente concluída." if 0 in codes else "Erro de execução do Traceroute."
                    self.assertIn(f"Resultado geral: {expected}", self.out.getvalue())


class InformationTests(QuietTest):
    def test_incomplete_collection_does_not_interpret_partial_stdout(self):
        timeout = execution(["df"], 0, state=s.ex.TIMEOUT, stdout="parcial disk", output_partial=True)
        truncated = execution(["ip"], 0, stdout="1: iface inet6 2001:db8::10/64",
                              stdout_truncated=True)
        run = Mock(side_effect=[timeout, truncated, truncated, truncated, truncated, completed()])
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(s, "has_cmd", side_effect=lambda tool: tool not in ("lscpu", "free")))
            stack.enter_context(patch.object(s, "read_file", return_value=""))
            stack.enter_context(patch.object(s, "run_command", run))
            s.info_sistema()
            s.info_rede()
        output = self.out.getvalue()
        self.assertIn("Uso de disco indisponível", output)
        self.assertIn("Gateway IPv4: N/D", output)
        self.assertNotIn("2001:db8", output)
        self.assertNotIn("parcial disk", output)
        self.assertNotIn(call(["df", "-h"]), run.call_args_list)

    def test_system_commands_and_cpu_languages(self):
        for key in ("Model name", "Nome do modelo"):
            with patch.object(s, "has_cmd", return_value=True), patch.object(s, "run_command", side_effect=[completed(stdout=f"{key}: CPU exemplo\n"), completed(), completed(stdout="header\n/dev/a 1G\ntotal 1G\n")]) as run:
                s.info_sistema()
                self.assertEqual(run.call_args_list, [call(["lscpu"], capture=True), call(["free", "-h"]), call(["df", "-h", "--total"], capture=True)])
                self.assertIn("CPU: CPU exemplo", self.out.getvalue())
                self.assertIn("total 1G", self.out.getvalue())
                self.assertNotIn("/dev/a", self.out.getvalue())

    def test_cpu_fallback_and_missing_tools(self):
        with patch.object(s, "has_cmd", return_value=False), patch.object(s, "read_file", return_value="model name : CPU proc\n") as read:
            s.info_sistema()
            read.assert_called_once_with("/proc/cpuinfo")
            self.assertIn("CPU proc", self.out.getvalue())
            self.assertIn("'free' não encontrado", self.out.getvalue())
            self.assertIn("'df' não encontrado", self.out.getvalue())
        with patch.object(s, "has_cmd", return_value=False), patch.object(s, "read_file", return_value=""):
            s.info_sistema()
            self.assertIn("Não foi possível detectar", self.out.getvalue())

    def test_lscpu_failure_df_fallback_free_failure(self):
        with patch.object(s, "has_cmd", return_value=True), patch.object(s, "read_file", return_value="model name: CPU fallback"), patch.object(s, "run_command", side_effect=[completed(code=1), completed(code=1), completed(code=1), completed(code=1)]) as run:
            s.info_sistema()
            self.assertEqual(run.call_args_list[-1], call(["df", "-h"]))
            for text in ("CPU fallback", "'df --total'", "'df' falhou", "'free' falhou"):
                self.assertIn(text, self.out.getvalue())

    def test_network_commands_addresses_gateways_dns(self):
        outputs = ["2: eth0 inet 192.0.2.2/24 scope global\n", "2: eth0 inet6 2001:db8::2/64 scope global\n", "default via 192.0.2.1 dev eth0\ndefault via 192.0.2.9 dev eth1\n", "default via fe80::1 dev eth0\n", ""]
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "has_cmd", return_value=True), patch.object(s, "run_command", side_effect=[completed(stdout=x) for x in outputs]) as run:
            s.info_rede()
            self.assertEqual(
                run.call_args_list,
                [
                    call(["ip", "-o", "-4", "addr", "show"], capture=True),
                    call(["ip", "-o", "-6", "addr", "show"], capture=True),
                    call(["ip", "-4", "route", "show", "default"], capture=True, quiet_error=True),
                    call(["ip", "-6", "route", "show", "default"], capture=True, quiet_error=True),
                    call(["resolvectl", "dns"]),
                ],
            )
            for text in ("eth0: 192.0.2.2/24", "eth0: 2001:db8::2/64", "Gateway IPv4: 192.0.2.1", "Gateway IPv6: fe80::1"):
                self.assertIn(text, self.out.getvalue())
            self.assertNotIn("192.0.2.9", self.out.getvalue())

    def test_network_missing_ip(self):
        with patch.object(s, "ensure_cmd", return_value=False), patch.object(s, "run_command") as run:
            s.info_rede()
            run.assert_not_called()

    def test_network_failures_and_resolv_conf_fallback(self):
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "has_cmd", return_value=False), patch.object(s, "run_command", return_value=completed(code=1)), patch.object(s, "read_file", return_value="# comment\nnameserver 192.0.2.53\nnameserver 2001:db8::53\n") as read:
            s.info_rede()
            read.assert_called_once_with("/etc/resolv.conf")
            for text in ("Gateway IPv4: N/D", "Gateway IPv6: N/D", "192.0.2.53", "2001:db8::53", "Falha ao listar"):
                self.assertIn(text, self.out.getvalue())

    def test_resolvectl_failure_preserves_bash_selection(self):
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "has_cmd", return_value=True), patch.object(s, "run_command", return_value=completed(code=1)), patch.object(s, "read_file") as read:
            s.info_rede()
            read.assert_not_called()
            self.assertIn("'resolvectl dns' falhou", self.out.getvalue())

    def test_no_dns_file(self):
        with patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "has_cmd", return_value=False), patch.object(s, "run_command", return_value=completed()), patch.object(s, "read_file", return_value=""):
            s.info_rede()
            self.assertIn("Não foi possível determinar DNS", self.out.getvalue())

    def test_read_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "file"
            self.assertEqual(s.read_file(path), "")
            path.write_text("conteúdo", encoding="utf-8")
            self.assertEqual(s.read_file(path), "conteúdo")


class RuntimeTests(QuietTest):
    def test_ping_locale_is_local_to_child_and_preserves_idn_argument(self):
        self.managed.side_effect = None
        with patch.dict(s.os.environ, {"LANG": "pt_BR.UTF-8", "LC_ALL": "pt_PT.UTF-8",
                                        "LC_CTYPE": "C", "LC_TIME": "C", "LANGUAGE": "pt_BR"}, clear=True):
            original = s.os.environ.copy()
            ping = ["ping", "-4", "-c", "4", "ação.example"]
            self.managed.return_value = execution(ping, stdout=ping_data(0))
            s.run_command(ping)
            call_ping = self.managed.call_args
            self.assertEqual(call_ping.args[0][-1], "ação.example")
            env = call_ping.kwargs["env"]
            self.assertNotIn("LC_ALL", env)
            self.assertNotIn("LANGUAGE", env)
            for key in ("LANG", "LC_CTYPE", "LC_TIME"):
                self.assertEqual(env[key], "pt_PT.UTF-8")
            self.assertEqual(env["LC_MESSAGES"], "C")
            self.assertEqual(env["LC_NUMERIC"], "C")
            trace = ["traceroute", "-4", "127.0.0.1"]
            self.managed.return_value = execution(trace)
            s.run_command(trace)
            self.assertIsNone(self.managed.call_args.kwargs["env"])
            self.assertEqual(s.os.environ.copy(), original)

    def test_run_command_argument_boundaries(self):
        args = ["ping", "-4", "-c", "4", "example;literal"]
        self.managed.side_effect = None
        self.managed.return_value = execution(args)
        self.assertEqual(s.run_command(args).args, tuple(args))
        self.assertEqual(self.managed.call_args.args, (args,))
        self.assertEqual(self.managed.call_args.kwargs["timeout"], 30)

    def test_os_errors_recover(self):
        for error in (FileNotFoundError("ausente"), PermissionError("negado")):
            self.managed.side_effect = None
            self.managed.return_value = execution(["ping"], None, state=s.ex.START_ERROR, exception=error)
            result = s.run_command(["ping"], capture=True)
            self.assertIsNone(result.returncode)
            self.assertIs(result.exception, error)
            self.assertIn("Não foi possível executar", self.err.getvalue())
            self.assertIn(str(error), self.err.getvalue())

    def test_ping_runner_preserves_process_status_and_error_evidence(self):
        args = ["ping", "-4", "-c", "4", "example.com"]
        for code, status in ((0, s.diag.STATUS_OK), (1, s.diag.STATUS_FAIL),
                             (2, s.diag.STATUS_ERROR), (127, s.diag.STATUS_ERROR)):
            with self.subTest(code=code):
                result = execution(args, code, stdout=ping_data(code) if code in (0, 1) else "",
                                   stderr="mensagem do processo")
                self.managed.side_effect = None
                self.managed.return_value = result
                evidence = s.diag.ping_check("example.com", 4, s.run_command)
                self.assertEqual(evidence.status, status)
                self.assertEqual(evidence.details["returncode"], code)
                self.assertIs(evidence.details["execution"], result)
                if status == s.diag.STATUS_ERROR:
                    self.assertEqual(evidence.details["error_message"], result.stderr)

    def test_ping_and_trace_preserve_local_exception_without_inventing_returncode(self):
        for error in (FileNotFoundError("ausente"), PermissionError("execução negada")):
            self.managed.side_effect = (
                lambda args, **_: execution(args, None, state=s.ex.START_ERROR, exception=error)
            )
            evidence = s.diag.run_ping("example.com", (4,), s.run_command).evidence[0]
            trace = s.diag.run_trace("::1", (6,), s.run_command, lambda tool: True).evidence[0]
            for item in (evidence, trace):
                self.assertEqual(item.status, s.diag.STATUS_ERROR)
                self.assertIsNone(item.details["returncode"])
                self.assertEqual(item.details["error_message"], f"{type(error).__name__}: {error}")
            self.assertIsNone(trace.details["destination_reached"])

    def test_menu_recovers_after_trace_process_error(self):
        error = PermissionError("execução negada")
        self.managed.side_effect = (
            lambda args, **_: execution(args, None, state=s.ex.START_ERROR, exception=error)
        )
        with patch.object(s, "has_cmd", return_value=True), patch.object(s, "ask", side_effect=["2", "::1", "", "q"]):
            self.assertEqual(s.main(), 0)
        self.assertIn("Erro de execução do Traceroute.", self.out.getvalue())
        self.assertIn("execução negada", self.err.getvalue())
        self.assertIn("Saindo...", self.out.getvalue())
        self.assertNotIn("[OK]", self.out.getvalue())

    def test_menu_exit_and_dispatch(self):
        for key in ("0", "q", "Q"):
            with patch.object(s, "ask", return_value=key):
                self.assertEqual(s.main(), 0)
        for key, name in (("1", "teste_ping"), ("2", "teste_traceroute"), ("3", "info_sistema"), ("4", "info_rede")):
            with patch.object(s, name) as action, patch.object(s, "ask", side_effect=[key, "", "q"]):
                self.assertEqual(s.main(), 0)
                action.assert_called_once()

    def test_menu_recovers_invalid_option_input_and_command_failure(self):
        with patch.object(s, "ask", side_effect=["bad", "", "1", "", "", "1", "::1", "", "q"]), patch.object(s, "ensure_cmd", return_value=True), patch.object(s, "run_command", return_value=completed(code=1, stdout=ping_data(1))):
            self.assertEqual(s.main(), 0)
            self.assertIn("Opção inválida", self.err.getvalue())
            self.assertIn("Entrada inválida", self.err.getvalue())
            self.assertIn("Nenhuma resposta nas famílias testadas.", self.out.getvalue())

    def test_ask_stdin_without_tty_and_eof(self):
        with patch.object(s.sys, "stdin", io.StringIO("q\n")), patch("builtins.open", side_effect=OSError("sem tty")):
            self.assertEqual(s.ask("Opção: "), "q")
            with self.assertRaises(EOFError):
                s.ask("Opção: ")

    def test_ask_controlling_tty(self):
        from unittest.mock import MagicMock
        tty = MagicMock()
        tty.__enter__.return_value = tty
        tty.readline.return_value = "2\n"
        with patch.object(s.sys, "stdin", io.StringIO("ignorado")), patch("builtins.open", return_value=tty):
            self.assertEqual(s.ask("Protocolo: "), "2")
            tty.write.assert_called_once_with("Protocolo: ")
            tty.readline.return_value = ""
            with self.assertRaises(EOFError):
                s.ask("Protocolo: ")

    def test_cli_eof_interrupt_and_signal_restore(self):
        before = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}
        for exception, code in ((EOFError, 0), (KeyboardInterrupt, 130)):
            with patch.object(s, "main", side_effect=exception):
                self.assertEqual(s.cli(), code)
            self.assertEqual(before, {sig: signal.getsignal(sig) for sig in before})
        with self.assertRaises(KeyboardInterrupt):
            s._interrupt(signal.SIGTERM, None)

    def test_import_no_menu_or_signal_change(self):
        with patch.object(s.signal, "signal") as signals:
            importlib.reload(s)
            signals.assert_not_called()
            self.external.assert_not_called()
            self.managed.assert_not_called()
            self.assertEqual(self.out.getvalue(), "")

    def test_message_colors_only_tty(self):
        for tty in (False, True):
            self.out.seek(0)
            self.out.truncate()
            with patch.object(self.out, "isatty", return_value=tty):
                s.ok("sucesso")
                s.warn("aviso")
                s.header("seção")
            self.assertEqual("\x1b[" in self.out.getvalue(), tty)
        s.err("erro")
        self.assertIn("[X] erro", self.err.getvalue())


class BashParityTests(unittest.TestCase):
    """Compara os casos com o Bash preservado; nunca chama diagnósticos reais."""
    def bash(self, function, value):
        return subprocess.run(["bash", "-c", 'source "$1"; "$2" "$3"', "_",
                               str(ROOT / "legacy/suporte-v0.2.8.sh"), function, value],
                              capture_output=True, text=True, check=False, timeout=10)

    def test_parser_against_bash(self):
        for value in HOSTS:
            with self.subTest(value=value):
                self.assertEqual(s.extrair_host(value), self.bash("extrair_host", value).stdout.rstrip("\n"))

    def test_ip_classification_against_bash(self):
        for fn, cases in (("is_ipv4_literal", VALID4 + INVALID4), ("is_ipv6_literal", VALID6 + INVALID6)):
            for value in cases:
                with self.subTest(fn=fn, value=value):
                    self.assertEqual(getattr(s, fn)(value), self.bash(fn, value).returncode == 0)

    def test_intentional_numeric_ipv4_differences_from_bash(self):
        for value, validator in (("010.000.000.001", "is_ipv4_literal"),
                                 ("::ffff:010.000.000.001", "is_ipv6_literal")):
            with self.subTest(value=value):
                self.assertEqual(self.bash(validator, value).returncode, 0)
                self.assertFalse(getattr(s, validator)(value))
        for value in ("010.000.000.001", "::ffff:010.000.000.001", "127.1", "0x7f000001"):
            with self.subTest(value=value):
                self.assertEqual(self.bash("extrair_host", value).stdout.rstrip("\n"), value)
                self.assertEqual(s.extrair_host(value), "")

    def test_diagnostic_arguments_against_bash(self):
        # Funções Bash substituem os binários; nenhum pacote ou rede é acessado.
        code = r'''source "$1"
          has_cmd() { return 0; }
          ask() { if [[ "$1" == Protocolo* ]]; then printf -v "$2" 3; else printf -v "$2" example.com; fi; }
          ping() { printf 'ARGV ping'; printf ' <%s>' "$@"; printf '\n'; }
          traceroute() { printf 'ARGV traceroute'; printf ' <%s>' "$@"; printf '\n'; }
          "$2"
        '''
        for name in ("teste_ping", "teste_traceroute"):
            bash = subprocess.run(["bash", "-c", code, "_", str(ROOT / "legacy/suporte-v0.2.8.sh"), name], capture_output=True, text=True, timeout=5, check=True)
            with contextlib.redirect_stdout(io.StringIO()), patch.object(s, "has_cmd", return_value=True), patch.object(s, "ask", side_effect=["example.com", "3"]), patch.object(s, "run_command", return_value=completed()) as run:
                getattr(s, name)()
            expected = ["ARGV " + c.args[0][0] + "".join(f" <{arg}>" for arg in c.args[0][1:]) for c in run.call_args_list]
            self.assertEqual([line for line in bash.stdout.splitlines() if line.startswith("ARGV ")], expected)

    def test_real_signals(self):
        code = (
            "import os, signal, sys, suporte; "
            "sig = getattr(signal, sys.argv[1]); "
            "suporte.main = lambda: os.kill(os.getpid(), sig); "
            "raise SystemExit(suporte.cli())"
        )
        for sig_name in ("SIGINT", "SIGTERM"):
            result = subprocess.run(
                [sys.executable, "-c", code, sig_name],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            self.assertEqual(result.returncode, 130, result.stderr)
            self.assertIn("Interrompido", result.stdout)

    def test_launcher_missing_python(self):
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(["/bin/bash", str(ROOT / "suporte.sh")], env={"PATH": temp}, capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 127)
            self.assertIn("Python 3 não encontrado", result.stderr)

    def test_launcher_from_other_directory_with_spaces(self):
        import shutil
        with tempfile.TemporaryDirectory(prefix="suporte teste ") as temp:
            for name in ("suporte.sh", "suporte.py", "diagnostics.py", "executor.py", "ping_metrics.py"):
                shutil.copyfile(ROOT / name, Path(temp) / name)
            result = subprocess.run(["bash", str(Path(temp) / "suporte.sh")], input="q\n", capture_output=True, text=True, cwd="/tmp", start_new_session=True, timeout=5)
            self.assertEqual(result.returncode, 0)
            self.assertIn("v0.5.0", result.stdout)
            self.assertIn("Saindo...", result.stdout)

    def test_launcher_symlinks(self):
        import os
        import shutil
        with tempfile.TemporaryDirectory(prefix="suporte links ") as temp:
            base = Path(temp)
            repo = base / "repo com espaços"
            repo.mkdir()
            (repo / "legacy").mkdir()
            for name in ("suporte.sh", "suporte.py", "diagnostics.py", "executor.py", "ping_metrics.py", "legacy/suporte-v0.2.8.sh"):
                shutil.copyfile(ROOT / name, repo / name)
            absolute = base / "absoluto"
            absolute.symlink_to(repo / "suporte.sh")
            relative = base / "relativo"
            relative.symlink_to(Path("repo com espaços") / "suporte.sh")
            chained = base / "encadeado"
            chained.symlink_to("relativo")
            directory = base / "diretorio"
            directory.symlink_to(repo, target_is_directory=True)
            for launcher in (absolute, relative, chained, directory / "suporte.sh"):
                with self.subTest(launcher=launcher.name):
                    result = subprocess.run(["bash", str(launcher)], input="q\n",
                                            capture_output=True, text=True, cwd="/tmp",
                                            start_new_session=True, timeout=5)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("v0.5.0", result.stdout)
                    # Testa resolução pelo PATH e opções/traps do chamador.
                    code = r'''set -euo pipefail
                        trap ':' INT TERM
                        before_options=$(set +o)
                        before_traps=$(trap -p INT TERM)
                        before_pwd=$PWD
                        source "$1"
                        [[ "$VERSION" == 0.2.8 ]]
                        [[ "$(set +o)" == "$before_options" ]]
                        [[ "$(trap -p INT TERM)" == "$before_traps" ]]
                        [[ "$PWD" == "$before_pwd" ]]
                        declare -F extrair_host >/dev/null
                    '''
                    result = subprocess.run(["bash", "-c", code, "_", launcher.name],
                                            env=dict(os.environ, PATH=str(launcher.parent) + os.pathsep + os.environ["PATH"]),
                                            capture_output=True, text=True, cwd="/tmp", timeout=5)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_real_controlling_tty_with_redirected_stdin(self):
        import os
        import pty
        master, slave = pty.openpty()
        try:
            code = ("import os, fcntl, termios, sys; os.setsid(); "
                    "fcntl.ioctl(int(sys.argv[1]), termios.TIOCSCTTY, 0); "
                    "import suporte; print('RESPOSTA=' + suporte.ask('Protocolo: '))")
            with subprocess.Popen([sys.executable, "-c", code, str(slave)],
                                  pass_fds=(slave,), cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
                os.write(master, b"2\n")
                try:
                    stdout, stderr = proc.communicate("entrada errada\n", timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
                    self.fail("Leitura do TTY não terminou")
                self.assertEqual(proc.returncode, 0, stderr)
                self.assertIn("RESPOSTA=2", stdout)
        finally:
            os.close(slave)
            os.close(master)

    def test_redirected_eof_does_not_loop(self):
        result = subprocess.run([sys.executable, str(ROOT / "suporte.py")], input="", capture_output=True, text=True, start_new_session=True, timeout=5)
        self.assertEqual(result.returncode, 0)
        self.assertIn("fim da entrada", result.stdout)


if __name__ == "__main__":
    unittest.main()
