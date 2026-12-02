"""Regressões de contrapressão, observação incompleta e recuperação excepcional."""

import errno
from contextlib import ExitStack
from io import BytesIO, StringIO
import os
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import executor as ex
import test_executor as prior


class ObservationTests(unittest.TestCase):
    def scan(self, read, group):
        entries = MagicMock()
        entries.__enter__.return_value = [SimpleNamespace(name="21", path="/proc/21")]
        with ExitStack() as stack:
            stack.enter_context(patch.object(ex.os, "scandir", return_value=entries))
            stack.enter_context(patch("builtins.open", side_effect=read))
            stack.enter_context(patch.object(ex.os, "getpgid", side_effect=group))
            signal_group = stack.enter_context(patch.object(ex.os, "killpg"))
            result = ex._group_alive(55, (True, ex.GroupObservation(ex.GROUP_ABSENT)))
        signal_group.assert_not_called()
        return result

    def test_access_denied_only_makes_candidate_group_uncertain(self):
        unreadable = PermissionError(errno.EACCES, "restrito")
        self.assertEqual(self.scan(unreadable, lambda _: 54).state, ex.GROUP_ABSENT)
        self.assertEqual(self.scan(unreadable, lambda _: 55).state, ex.GROUP_UNKNOWN)
        self.assertEqual(self.scan(unreadable, PermissionError()).state, ex.GROUP_UNKNOWN)

    def test_disappearance_and_malformed_stat_have_distinct_results(self):
        self.assertEqual(self.scan(FileNotFoundError(), ProcessLookupError()).state, ex.GROUP_ABSENT)
        self.assertEqual(self.scan(lambda *_: BytesIO(b"21 (incompleto) S"), lambda _: 55).state,
                         ex.GROUP_ERROR)
        self.assertEqual(self.scan(lambda *_: BytesIO(b"21 (com ) parenteses) S 1 55 55"), None).state,
                         ex.GROUP_ACTIVE)
        self.assertEqual(self.scan(lambda *_: BytesIO(b"21 (zumbi) Z 1 55 55"), None).state,
                         ex.GROUP_ABSENT)

    def test_visibility_modes_and_missing_proc(self):
        status = f"NSpid:\t{os.getpid()}\n"
        prefix = "1 2 0:1 / /proc rw - proc proc rw"
        for mode, expected in (("off", ex.GROUP_ABSENT), ("noaccess", ex.GROUP_ABSENT),
                               ("invisible", ex.GROUP_UNKNOWN), ("ptraceable", ex.GROUP_UNKNOWN)):
            with self.subTest(mode=mode), patch("builtins.open", side_effect=[
                StringIO(status), StringIO(prefix + ",hidepid=" + mode),
            ]):
                visible, observation = ex._proc_scope()
                self.assertTrue(visible)
                self.assertEqual(observation.state, expected)
        with patch("builtins.open", return_value=StringIO(f"NSpid:\t123\t{os.getpid()}\n")):
            scope = ex._proc_scope()
        self.assertFalse(scope[0])
        self.assertEqual(scope[1].state, ex.GROUP_UNKNOWN)
        with patch.object(ex.os, "scandir", side_effect=OSError(errno.EIO, "proc")):
            observation = ex._group_alive(55, (True, ex.GroupObservation(ex.GROUP_ABSENT)))
        self.assertEqual(observation.state, ex.GROUP_ERROR)
        with patch("builtins.open", side_effect=FileNotFoundError()):
            self.assertEqual(ex._proc_scope()[1].state, ex.GROUP_ERROR)


PIPE_SCENARIO = r"""
import json

with tempfile.TemporaryDirectory() as temp:
    temp = Path(temp)
    marker = temp / "pid"
    release = temp / "ready"
    result_file = temp / "result"
    fake = temp / "ping"
    fake.write_text(f"#!{sys.executable}\n"
                    "import os, signal, time\n"
                    "signal.alarm(4)\n"
                    f"open({str(marker)!r}, 'w').write(str(os.getpid()))\n"
                    f"while not os.path.exists({str(release)!r}): time.sleep(.002)\n"
                    "os.write(1,b'x'*600000)\n"
                    "os.write(2,b'y'*600000)\n"
                    "signal.pause()\n")
    fake.chmod(0o700)
    driver = f'''
import json
import executor as ex
import suporte
from pathlib import Path
execute = ex.execute
def record(*args, **kwargs):
    result = execute(*args, **kwargs)
    Path({str(result_file)!r}).write_text(json.dumps({{
        "state": result.state, "duration": result.duration,
        "recovery": result.cleanup.recovery, "cancel": result.cancellation_reason,
        "truncated": [result.stdout_truncated, result.stderr_truncated],
        "partial": result.output_partial, "dropped": result.presentation.stdout_dropped,
        "stdout_error": result.presentation.stdout_error,
        "stderr_error": result.presentation.stderr_error,
        "size": [len(result.stdout), len(result.stderr)]
    }}))
    return result
ex.execute = record
suporte.COMMAND_TIMEOUTS["ping"] = {1.5 if MODE.startswith("SIG") else .35}
raise SystemExit(suporte.cli())
'''
    cli = subprocess.Popen([sys.executable, "-c", driver], stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           start_new_session=True,
                           env={**os.environ, "PATH": str(temp) + ":" + os.environ["PATH"]})
    pid = None
    try:
        cli.stdin.write(b"1\n127.0.0.1\n\nq\n")
        cli.stdin.flush()
        started = time.monotonic()
        deadline = started + 2
        while not marker.exists() or not marker.read_text():
            assert time.monotonic() < deadline, "filho não iniciou"
            time.sleep(.01)
        pid = int(marker.read_text())
        if MODE in ("close_stdout", "close_stderr"):
            getattr(cli, MODE.removeprefix("close_")).close()
        release.touch()
        if MODE.startswith("SIG"):
            time.sleep(.10)
            assert active(pid)
            os.kill(cli.pid, getattr(signal, MODE))
        elif MODE == "resume":
            time.sleep(.1)
            # Libera somente uma parte da capacidade, sem drenar a produção inteira.
            assert os.read(cli.stdout.fileno(), 4096)
        outcome = None
        while outcome is None:
            try:
                outcome = json.loads(result_file.read_text())
            except (FileNotFoundError, ValueError):
                assert time.monotonic() < deadline, "supervisão esperou o consumidor"
                time.sleep(.01)
        assert not active(pid)
        assert outcome["recovery"] == "reaped", outcome
        assert outcome["partial"], outcome
        assert 0 < outcome["size"][0] <= 256 * 1024, outcome
        assert outcome["duration"] < 1.2, outcome
        if MODE.startswith("SIG"):
            assert outcome["state"] == "cancelled" and outcome["cancel"] == MODE, outcome
            assert cli.wait(timeout=1) == 130
        else:
            assert outcome["state"] == "timeout", outcome
            if MODE.startswith("close"):
                key = MODE.removeprefix("close_") + "_error"
                assert outcome[key], outcome
            else:
                assert outcome["dropped"] and outcome["truncated"] == [True, True], outcome
        print(MODE, json.dumps(outcome, sort_keys=True))
    finally:
        if cli.poll() is None:
            cli.kill()
        cli.wait(timeout=2)
        for stream in (cli.stdin, cli.stdout, cli.stderr):
            stream.close()
        if pid is not None:
            deadline = time.monotonic() + 4.5
            while active(pid) and time.monotonic() < deadline:
                time.sleep(.02)
            assert not active(pid), "alarme independente do filho não encerrou a reprodução"
"""


class SupervisionFaultTests(unittest.TestCase):
    supervise = prior.ExecutorTests.supervise

    def test_cli_timeout_and_signals_with_unread_or_closed_pipes(self):
        for mode in ("blocked", "resume", "close_stdout", "close_stderr", "SIGINT", "SIGTERM"):
            with self.subTest(mode=mode):
                self.supervise(PIPE_SCENARIO, prefix=f"MODE = {mode!r}\n")

    def test_slow_and_blocked_callbacks_preserve_timeout_and_cancellation(self):
        self.supervise("""
            from threading import Event
            for cancel in (False, True):
                started = Event()
                release = Event()
                token = ex.Cancellation()
                calls = []
                def blocked(name, text):
                    calls.append(name)
                    started.set()
                    if cancel:
                        token.cancel("simulated")
                    release.wait(3)
                try:
                    result = ex.execute(fixture("blocked"), timeout=.35, cancellation=token,
                                        on_output=blocked)
                    assert started.is_set() and result.duration < 1.2, result
                    assert result.state == (ex.CANCELLED if cancel else ex.TIMEOUT), result
                    assert result.cleanup.reaped and result.output_partial
                    assert result.presentation.in_flight and not result.presentation.complete
                    assert result.stderr and result.stdout
                    next_result = ex.execute(fixture("slow"), timeout=1, on_output=blocked)
                    assert next_result.state == ex.COMPLETED and not next_result.presentation.complete
                    assert len(calls) == 1
                finally:
                    release.set()
                deadline = time.monotonic() + 1
                while ex._PRESENTATION_SLOT.locked() and time.monotonic() < deadline:
                    time.sleep(.01)
                assert not ex._PRESENTATION_SLOT.locked()
            events = []
            def slow(name, text):
                time.sleep(.08)
                events.append(name)
            result = ex.execute(fixture("large"), timeout=2, on_output=slow)
            assert result.state == ex.COMPLETED and result.stdout_truncated and result.stderr_truncated
            assert result.presentation.stdout_dropped + result.presentation.stderr_dropped > 0
            assert len(events) < 20
        """)

    def test_unknown_scope_is_not_a_claim_of_cleanup_or_failure_of_ordinary_command(self):
        self.supervise("""
            scope = (False, ex.GroupObservation(ex.GROUP_UNKNOWN, "namespace de fixture"))
            with patch.object(ex, "_proc_scope", return_value=scope):
                result = ex.execute(fixture("slow"), timeout=2, term_grace=.04, kill_grace=.04)
            assert result.state == ex.COMPLETED and result.returncode == 0, result
            assert result.cleanup.reaped and result.cleanup.group_alive is None
            assert not result.cleanup.complete and result.cleanup.group.state == ex.GROUP_UNKNOWN
        """)

    def test_failed_settle_after_term_still_recovers_process(self):
        self.supervise("""
            with patch.object(ex, "_settle", side_effect=OSError(errno.EIO, "falha após TERM")):
                result = ex.execute(fixture("ignores_term"), timeout=.2, term_grace=.08)
            assert result.state == ex.TIMEOUT and result.cleanup.term_sent, result
            assert result.cleanup.kill_sent and not result.cleanup.complete, result
            assert "falha após TERM" in " ".join(result.cleanup.errors)
            pid = int(result.stdout.split()[1])
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                try:
                    os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                except ChildProcessError:
                    break
                time.sleep(.01)
            else:
                raise AssertionError("O filho não foi recuperado")
        """)

    def test_no_signals_after_wait_ownership_is_lost_or_already_reaped(self):
        self.supervise("""
            with ex.selectors.DefaultSelector() as selector:
                for externally_reaped in (False, True):
                    p = subprocess.Popen(fixture("slow"), start_new_session=True)
                    if externally_reaped:
                        _, status = os.waitpid(p.pid, 0)
                        expected = ex.WAIT_LOST
                    else:
                        p.wait(timeout=2)
                        expected = ex.ALREADY_REAPED
                    with patch.object(ex.os, "killpg") as kill:
                        result = ex._cleanup(p, ex._Output(selector, 10, None), .05, .05)
                    kill.assert_not_called()
                    assert result.recovery == expected and not result.complete, result
                    if externally_reaped:
                        assert p.returncode is None
                        p.returncode = os.waitstatus_to_exitcode(status)
        """)

    def test_wait_error_delegates_and_delegation_failure_remains_explicit(self):
        self.supervise("""
            original_wait = ex._wait_once
            p = subprocess.Popen(fixture("slow"), start_new_session=True)
            calls = []
            def flaky_wait(process):
                calls.append(process)
                if len(calls) == 1:
                    raise OSError(errno.EIO, "fixture wait")
                return original_wait(process)
            errors = []
            with patch.object(ex, "_wait_once", side_effect=flaky_wait):
                assert ex._recover(p, errors) == ex.WAIT_DELEGATED
                deadline = time.monotonic() + 2
                while p.returncode is None and time.monotonic() < deadline:
                    time.sleep(.02)
            assert p.returncode == 0 and "fixture wait" in " ".join(errors)
            p = subprocess.Popen(fixture("slow"), start_new_session=True)
            try:
                with patch.object(ex, "_defer", side_effect=RuntimeError("sem thread")):
                    state = ex._recover(p, errors)
                assert state in (ex.WAIT_PENDING, ex.REAPED), state
                assert "sem thread" in " ".join(errors)
            finally:
                p.wait(timeout=2)
            errors = []
            with patch.object(ex, "_wait_once", side_effect=OSError(errno.EIO, "wait não confirmado")), (
                patch.object(ex, "_defer", return_value=False)
            ):
                assert ex._recover(p, errors) == ex.WAIT_UNCONFIRMED
            assert "wait não confirmado" in " ".join(errors)
        """)

    def test_signal_and_pipe_failures_keep_structured_evidence(self):
        self.supervise("""
            with patch.object(ex.os, "killpg", side_effect=PermissionError(errno.EPERM, "fixture signal")):
                result = ex.execute(fixture("slow"), timeout=.04, term_grace=.04, kill_grace=.2)
            assert result.state == ex.TIMEOUT and "fixture signal" in " ".join(result.cleanup.errors)
            assert not result.cleanup.complete and result.cleanup.reaped
            with patch.object(ex._Output, "register", side_effect=OSError(errno.EBADF, "fixture register")):
                result = ex.execute(fixture("slow"), timeout=1, term_grace=.04, kill_grace=.04)
            assert result.state == ex.ERROR and "fixture register" in str(result.exception)
            assert result.cleanup.reaped and result.output_partial
            with patch.object(ex._Output, "read", side_effect=OSError(errno.EIO, "fixture read")):
                result = ex.execute(fixture("slow"), timeout=1, term_grace=.04, kill_grace=.04)
            assert result.state == ex.ERROR and "fixture read" in str(result.exception)
            assert result.cleanup.reaped and result.output_partial
        """)

    def test_failure_closing_one_pipe_does_not_skip_other_descriptors_or_recovery(self):
        self.supervise("""
            original = subprocess.Popen
            handles = []
            class FaultyClose:
                def __init__(self, stream):
                    self.stream = stream
                def fileno(self):
                    return self.stream.fileno()
                def close(self):
                    self.stream.close()
                    raise OSError(errno.EIO, "fixture close")
            def popen(*args, **kwargs):
                process = original(*args, **kwargs)
                handles.append(process)
                process.stdout = FaultyClose(process.stdout)
                return process
            with patch.object(ex.subprocess, "Popen", side_effect=popen):
                result = ex.execute(fixture("slow"), timeout=2)
            assert result.state == ex.ERROR and result.cleanup.reaped, result
            assert "fixture close" in " ".join(result.cleanup.errors)
            assert handles[0].stdout.stream.closed and handles[0].stderr.closed
        """)
