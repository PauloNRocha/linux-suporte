"""Processos exclusivamente locais, com supervisor externo e alarmes nos filhos."""

from pathlib import Path
import subprocess
import sys
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]

# Até os processos que ignoram TERM têm um limite independente do executor.
FIXTURE = r"""
import os
import signal
import subprocess
import sys
import time

signal.alarm(6)
mode = sys.argv[1]

if mode in ("descendant", "detached"):
    ready = int(sys.argv[2])
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    os.write(ready, b"1")
    os.close(ready)
    if mode == "detached":
        time.sleep(.9)
    else:
        signal.pause()
elif mode in ("child_pipes", "child_closed", "both_alive", "child_detached"):
    reader, writer = os.pipe()
    redirects = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL} if mode == "child_closed" else {}
    detached = mode == "child_detached"
    role = "detached" if detached else "descendant"
    child = subprocess.Popen([sys.executable, "-c", sys.argv[2], role, str(writer)],
                             pass_fds=(writer,), start_new_session=detached, **redirects)
    os.close(writer)
    if os.read(reader, 1) != b"1":
        raise RuntimeError("Descendente não iniciou")
    os.close(reader)
    print(child.pid, flush=True)
    if mode == "both_alive":
        signal.pause()
elif mode == "term":
    os.kill(os.getpid(), signal.SIGTERM)
elif mode == "int":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    os.kill(os.getpid(), signal.SIGINT)
elif mode in ("slow", "blocked", "ignores_term", "cli"):
    if mode in ("ignores_term", "cli"):
        def on_term(sig, frame):
            os.write(2, b"TERM recebido\n")
        signal.signal(signal.SIGTERM, on_term)
    print(f"PRONTO {os.getpid()}", flush=True)
    os.write(2, b"stderr antes\n")
    if mode == "slow":
        time.sleep(.15)
    else:
        while True:
            signal.pause()
elif mode == "large":
    from threading import Thread
    out = Thread(target=os.write, args=(1, b"a" * 800_000))
    out.start()
    os.write(2, b"b" * 800_000)
    out.join()
elif mode == "invalid":
    os.write(1, b"\xc3")
    os.write(1, b"\xa1\xff")
    os.write(2, b"\xff")
"""

SUPERVISOR = """
import errno
import locale
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import executor as ex
import suporte

def fixture(mode):
    return [sys.executable, "-c", FIXTURE, mode, FIXTURE]

def active(pid):
    try:
        state = Path(f"/proc/{pid}/stat").read_bytes().rsplit(b")", 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state not in (b"Z", b"X")

def reaped(pid):
    try:
        os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        return True
    return False
"""

CLI_DRIVER = """
original_execute = ex.execute
def injected(args, **options):
    return original_execute(fixture("cli"), timeout=4, term_grace=.5,
                            cancellation=options["cancellation"], on_output=options["on_output"])

def cli():
    suporte.has_cmd = lambda command: command != "clear"
    ex.execute = injected
    raise SystemExit(suporte.cli())
"""

CLI_SCENARIO = r"""
import pty
import re

if MODE == "tty":
    pid, master = pty.fork()
    if pid == 0:
        cli()
    streams = (master,)
    send = lambda data: os.write(master, data)
    proc = None
else:
    proc = subprocess.Popen([sys.executable, "-c", CHILD], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    pid = proc.pid
    streams = (proc.stdout, proc.stderr)
    def send(data):
        proc.stdin.write(data)
        proc.stdin.flush()

output = bytearray()
child = None
waited = False
try:
    with selectors.DefaultSelector() as selector:
        for stream in streams:
            selector.register(stream, selectors.EVENT_READ)
        def until(pattern):
            pattern = re.compile(pattern)
            deadline = time.monotonic() + 3
            while True:
                match = pattern.search(output)
                if match:
                    return match
                remaining = deadline - time.monotonic()
                assert remaining > 0, output
                for key, _ in selector.select(remaining):
                    try:
                        part = os.read(key.fd, 8192)
                    except OSError as error:
                        if MODE != "tty" or error.errno != errno.EIO:
                            raise
                        part = b""
                    if not part:
                        selector.unregister(key.fileobj)
                    output.extend(part)

        send(b"1\n127.0.0.1\n")
        until(b"stderr antes")
        child = int(until(rb"PRONTO (\d+)\r?\n").group(1))
        assert active(child)
        if MODE == "tty":
            send(b"\x03")
        else:
            os.kill(pid, getattr(signal, MODE))
        until(b"TERM recebido")
        # Sinais repetidos enquanto o filho ainda recusa TERM.
        assert active(child)
        os.kill(pid, signal.SIGINT)
        os.kill(pid, signal.SIGTERM)
        until(b"Interrompido")
    if proc is not None:
        code = proc.wait(timeout=2)
    else:
        deadline = time.monotonic() + 2
        while not os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT):
            assert time.monotonic() < deadline
            time.sleep(.01)
        _, status = os.waitpid(pid, 0)
        code = os.waitstatus_to_exitcode(status)
    waited = True
    assert code == 130, (code, output)
    assert not active(child), output
finally:
    if not waited:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if proc is not None:
            proc.wait(timeout=2)
        else:
            os.waitpid(pid, 0)
    for stream in streams:
        if isinstance(stream, int):
            os.close(stream)
        else:
            stream.close()
    if proc is not None:
        proc.stdin.close()
"""


class ExecutorTests(unittest.TestCase):
    def supervise(self, script, prefix=""):
        program = f"FIXTURE = {FIXTURE!r}\n" + SUPERVISOR + prefix + textwrap.dedent(script)
        result = subprocess.run([sys.executable, "-c", program], cwd=ROOT, capture_output=True,
                                text=True, timeout=10, start_new_session=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_normal_status_duration_and_literal_arguments(self):
        self.supervise("""
            for code in (0, 5):
                literal = "aspas e ;$(literal) | > <"
                args = [sys.executable, "-c",
                        "import sys; print(sys.argv[1]); print('erro',file=sys.stderr); sys.exit(int(sys.argv[2]))",
                        literal, str(code)]
                result = ex.execute(args, timeout=2)
                assert result.args == tuple(args) and result.returncode == code, result
                assert result.state == ex.COMPLETED and result.signal is None
                assert result.stdout == literal + "\\n" and result.stderr == "erro\\n"
                assert result.started_at <= time.time() and 0 < result.duration < 2
                assert result.cleanup.complete and not result.cleanup.term_sent
            assert ex.execute(fixture("slow"), timeout=2).returncode == 0
        """)

    def test_explicit_environment_reaches_child_without_mutating_parent(self):
        self.supervise("""
            before = os.environ.copy()
            env = {**before, "SUPORTE_FIXTURE_VALUE": "child"}
            args = [sys.executable, "-c", "import os; print(os.environ['SUPORTE_FIXTURE_VALUE'])"]
            result = ex.execute(args, timeout=2, env=env)
            assert result.state == ex.COMPLETED and result.stdout == "child\\n", result
            assert os.environ.copy() == before
        """)

    def test_startup_errors_and_real_signal_codes(self):
        self.supervise("""
            with tempfile.TemporaryDirectory() as tmp:
                missing = Path(tmp) / "missing"
                denied = Path(tmp) / "denied"
                denied.touch(mode=0o600)
                for path, error in ((missing, FileNotFoundError), (denied, PermissionError)):
                    result = ex.execute([str(path)], timeout=1)
                    assert result.state == ex.START_ERROR and isinstance(result.exception, error)
                    assert result.returncode is None and result.cleanup is None
            for name in ("term", "int"):
                result = ex.execute(fixture(name), timeout=1)
                assert result.state == ex.SIGNALED, result
                sig = getattr(signal, "SIG" + name.upper())
                assert result.signal == sig and result.returncode == -sig
                assert result.cleanup.complete
        """)

    def test_timeout_preserves_both_streams_and_reaps_direct_child(self):
        self.supervise("""
            for mode, expected in (("blocked", signal.SIGTERM), ("ignores_term", signal.SIGKILL)):
                result = ex.execute(fixture(mode), timeout=.4, term_grace=.15, kill_grace=.3)
                assert result.state == ex.TIMEOUT and result.signal == expected, result
                assert .38 <= result.duration < 2 and result.output_partial, result
                assert "PRONTO " in result.stdout and "stderr antes" in result.stderr
                pid = int(result.stdout.split()[1])
                assert result.cleanup.complete and result.cleanup.term_sent and reaped(pid)
                assert result.cleanup.kill_sent == (mode == "ignores_term")
        """)

    def test_descendants_with_and_without_pipes_and_unrelated_group(self):
        self.supervise("""
            unrelated = subprocess.Popen(fixture("blocked"), start_new_session=True, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
            try:
                for mode, expected in (("child_pipes", ex.COMPLETED), ("child_closed", ex.COMPLETED),
                                       ("both_alive", ex.TIMEOUT)):
                    result = ex.execute(fixture(mode), timeout=.4, term_grace=.15, kill_grace=.4)
                    assert result.state == expected and result.cleanup.complete, result
                    assert result.cleanup.kill_sent and not active(int(result.stdout)), result
                    assert unrelated.poll() is None
            finally:
                unrelated.kill()
                unrelated.wait(timeout=2)
        """)

    def test_cancellation_before_spawn_during_spawn_and_progress(self):
        self.supervise("""
            token = ex.Cancellation()
            token.cancel("before")
            with patch.object(ex.subprocess, "Popen", side_effect=AssertionError("inicialização indevida")):
                result = ex.execute(fixture("blocked"), timeout=4, cancellation=token)
            assert result.state == ex.CANCELLED and result.returncode is None
            token = ex.Cancellation()
            popen = ex.subprocess.Popen
            def during_spawn(*args, **kwargs):
                child = popen(*args, **kwargs)
                token.cancel("startup")
                return child
            with patch.object(ex.subprocess, "Popen", side_effect=during_spawn):
                result = ex.execute(fixture("blocked"), timeout=4, cancellation=token)
            assert result.state == ex.CANCELLED and result.cancellation_reason == "startup"
            assert result.cleanup.complete
            token = ex.Cancellation()
            def progress(name, text):
                if name == "stdout" and "PRONTO" in text:
                    assert active(int(text.split()[1]))
                    token.cancel("first")
                    token.cancel("repeated")
            result = ex.execute(fixture("ignores_term"), timeout=4, cancellation=token,
                                on_output=progress, term_grace=.15)
            assert result.state == ex.CANCELLED and result.cancellation_reason == "first", result
            assert result.output_partial and result.cleanup.kill_sent and result.cleanup.complete
            assert "stderr antes" in result.stderr
        """)

    def test_escaped_session_keeps_pipe_and_reports_partial_output(self):
        self.supervise("""
            started = time.monotonic()
            result = ex.execute(fixture("child_detached"), timeout=2, term_grace=.1, kill_grace=.15)
            assert time.monotonic() - started < 1.5, result
            assert result.state == ex.ERROR and result.output_partial, result
            assert result.returncode == 0 and result.cleanup.reaped
            assert not result.cleanup.term_sent and not result.cleanup.kill_sent
            child = int(result.stdout)
            deadline = time.monotonic() + 2
            while active(child) and time.monotonic() < deadline:
                time.sleep(.02)
            assert not active(child)
        """)

    def test_two_full_pipes_bounded_capture_and_invalid_encoding(self):
        self.supervise("""
            counts = {"stdout": 0, "stderr": 0}
            def progress(name, text):
                counts[name] += len(text)
            result = ex.execute(fixture("large"), timeout=3, capture_limit=128, on_output=progress)
            assert result.state == ex.COMPLETED and result.cleanup.complete, result
            for name in counts:
                assert 0 < counts[name] <= 800_000, counts
                if counts[name] != 800_000:
                    assert getattr(result.presentation, name + "_dropped") or result.presentation.in_flight == name
            assert result.stdout == "a" * 128 and result.stderr == "b" * 128
            assert result.stdout_truncated and result.stderr_truncated
            events = {"stdout": "", "stderr": ""}
            def remember(name, text):
                events[name] += text
            result = ex.execute(fixture("invalid"), timeout=2, on_output=remember)
            encoding = locale.getpreferredencoding(False)
            assert result.stdout == bytes([195, 161, 255]).decode(encoding, "replace")
            assert events == {"stdout": result.stdout, "stderr": result.stderr}
        """)

    def test_callback_error_is_separate_from_process_and_capture(self):
        self.supervise("""
            def broken(name, text):
                raise BrokenPipeError("canal indisponível")
            result = ex.execute(fixture("slow"), timeout=4, on_output=broken)
            assert result.state == ex.COMPLETED and result.returncode == 0 and result.exception is None
            assert result.cleanup.complete and not result.output_partial
            assert "PRONTO" in result.stdout and "stderr antes" in result.stderr
            assert "BrokenPipeError" in result.presentation.stdout_error
            assert "BrokenPipeError" in result.presentation.stderr_error
            assert not result.presentation.complete
        """)

    def test_cli_signals_and_terminal_ctrl_c_during_repeated_cleanup(self):
        for mode in ("SIGINT", "SIGTERM", "tty"):
            with self.subTest(mode=mode):
                child = f"FIXTURE = {FIXTURE!r}\n" + SUPERVISOR + CLI_DRIVER + "\ncli()"
                self.supervise(CLI_SCENARIO, prefix=f"MODE = {mode!r}\nCHILD = {child!r}\n" + CLI_DRIVER)
