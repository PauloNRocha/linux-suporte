"""CLI real sob contrapressão, com um Ping sintético e supervisor por processo."""

import fcntl
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest



DRIVER = """
import inspect
import json
import os
from pathlib import Path
import sys
import suporte

command_fd, event_fd, phase, base = sys.argv[1:]
commands, events = int(command_fd), int(event_fd)
root = Path(base)
original_interrupt = suporte._interrupt
lines, start = inspect.getsourcelines(suporte._network_test)
before_execute = next(start + index for index, line in enumerate(lines)
                      if 'return run_command(args, cancellation=cancellation)' in line)

def interrupt(signum, frame):
    original_interrupt(signum, frame)
    os.write(events, b"S")

def gate(label):
    os.write(events, label)
    if os.read(commands, 1) != b"G":
        raise RuntimeError("Supervisor encerrou a barreira")

def trace(frame, event, arg):
    if frame.f_code.co_filename != suporte.__file__:
        return None
    if frame.f_code.co_name == "runner" and phase in ("first", "between"):
        args = frame.f_locals.get("args", [])
        if len(args) > 1 and args[1] == ("-4" if phase == "first" else "-6"):
            if event == "call":
                assert suporte._active_cancellation is not None
                gate(b"A")
            elif event == "line" and frame.f_lineno == before_execute:
                gate(b"W")
    if frame.f_code.co_name == "_show_battery" and event == "call":
        result = frame.f_locals["result"]
        (root / "evidence").write_text(json.dumps({
            "outcome": result.outcome,
            "executed": result.details["families_executed"],
            "not_executed": result.details["families_not_executed"],
            "first_received": (
                result.evidence[0].details["metrics"].packets.received
                if result.evidence and result.evidence[0].details["metrics"].packets else None
            ),
        }))
        if phase == "summary":
            assert suporte._active_cancellation is not None
            gate(b"A")
    return trace

suporte._interrupt = interrupt
sys.settrace(trace)
raise SystemExit(suporte.cli())
"""

FAKE_PING = """
import signal
import sys

signal.alarm(3)
with open({marker!r}, "a", encoding="utf-8") as calls:
    print(sys.argv[1], file=calls)
ip = "192.0.2.40" if sys.argv[1] == "-4" else "2001:db8::40"
print(f"PING lab.test ({{ip}}) 56 data bytes")
print("--- lab.test ping statistics ---")
print("4 packets transmitted, 4 received, 0% packet loss")
print("rtt min/avg/max/mdev = 0.001/0.002/0.003/0.001 ms")
"""


def drain(fd):
    chunks = []
    while True:
        try:
            data = os.read(fd, 65536)
        except BlockingIOError:
            break
        if not data:
            break
        chunks.append(data)
    return b"".join(chunks)


def saturate(write_fd):
    independent = os.open(f"/proc/self/fd/{write_fd}", os.O_WRONLY | os.O_NONBLOCK)
    try:
        size = os.fpathconf(independent, "PC_PIPE_BUF")
        while True:
            try:
                os.write(independent, b"x" * size)
            except BlockingIOError:
                break
        while True:
            try:
                os.write(independent, b"x")
            except BlockingIOError:
                return
    finally:
        os.close(independent)


def run_case(phase, *, signums=(), channel="blocked", baseline=False):
    """O processo externo controla a leitura e os sinais por pipes separados."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        marker = root / "calls"
        fake = root / "ping"
        fake.write_text("#!" + sys.executable + "\n" + FAKE_PING.format(marker=str(marker)))
        fake.chmod(0o700)
        reader, writer = os.pipe()
        command_reader, command_writer = os.pipe()
        event_reader, event_writer = os.pipe()
        proc = None
        waiting_for_runner = False
        output = b""

        def recv(seconds=3):
            if not select.select([event_reader], [], [], seconds)[0]:
                raise TimeoutError("Sem evento da CLI")
            return os.read(event_reader, 1)

        try:
            os.set_blocking(reader, False)  # Descritor de leitura do supervisor.
            original_flags = fcntl.fcntl(writer, fcntl.F_GETFL)
            proc = subprocess.Popen(
                [sys.executable, "-c", DRIVER, str(command_reader), str(event_writer), phase, temp],
                pass_fds=(command_reader, event_writer), start_new_session=True,
                stdin=subprocess.PIPE, stdout=writer, stderr=subprocess.PIPE,
                env={**os.environ, "PATH": temp + ":" + os.environ["PATH"]},
            )
            os.close(command_reader)
            os.close(event_writer)
            command_reader = event_writer = None
            proc.stdin.write(b"1\nlab.test\n3\n\nq\n")
            proc.stdin.close()
            ready = recv()
            if not ready:
                proc.wait(timeout=2)
                raise AssertionError(proc.stderr.read().decode("utf-8", "replace"))
            assert ready == b"A", ready
            output = drain(reader)
            if channel == "closed":
                os.close(reader)
                reader = None
            else:
                saturate(writer)
            assert fcntl.fcntl(writer, fcntl.F_GETFL) == original_flags

            if phase != "summary":
                os.write(command_writer, b"G")
                try:
                    assert recv(.6 if baseline else 2) == b"W"
                    waiting_for_runner = True
                except TimeoutError:
                    if not baseline:
                        raise

            started = time.monotonic()
            for signum in signums:
                proc.send_signal(signum)
                assert recv() == b"S"
            blocked = False
            if baseline:
                try:
                    proc.wait(timeout=.62)
                except subprocess.TimeoutExpired:
                    blocked = True
                    assert reader is not None
                    drain(reader)
                if phase != "summary" and not waiting_for_runner:
                    assert recv() == b"W"
                    waiting_for_runner = True

            if channel == "resume":
                drain(reader)
            if waiting_for_runner or phase == "summary":
                os.write(command_writer, b"G")
            proc.wait(timeout=3)
            elapsed = time.monotonic() - started
            assert fcntl.fcntl(writer, fcntl.F_GETFL) == original_flags
            if reader is not None:
                output += drain(reader)
            errors = proc.stderr.read().decode("utf-8", "replace")
            return {
                "code": proc.returncode, "blocked": blocked, "seconds": round(elapsed, 3),
                "calls": marker.read_text().splitlines() if marker.exists() else [],
                "evidence": json.loads((root / "evidence").read_text()),
                "stdout": output.decode("utf-8", "replace"), "stderr": errors,
            }
        finally:
            if proc is not None:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=2)
                for stream in (proc.stdin, proc.stderr):
                    stream.close()
            for fd in (reader, writer, command_reader, command_writer, event_reader, event_writer):
                if fd is not None:
                    os.close(fd)


class BatteryBackpressureTests(unittest.TestCase):
    def test_full_pipe_before_first_family_keeps_cancellation_responsive(self):
        for signum in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=signum.name):
                outcome = run_case("first", signums=(signum,))
                self.assertEqual(outcome["code"], 130, outcome["stderr"])
                self.assertEqual(outcome["calls"], [])
                self.assertEqual(outcome["evidence"]["not_executed"], [4, 6])

    def test_full_pipe_between_families_preserves_evidence_with_repeated_signals(self):
        for signum, repeat in ((signal.SIGINT, signal.SIGTERM), (signal.SIGTERM, signal.SIGINT)):
            with self.subTest(first_signal=signum.name):
                outcome = run_case("between", signums=(signum, repeat))
                self.assertEqual(outcome["code"], 130, outcome["stderr"])
                self.assertEqual(outcome["calls"], ["-4"])
                self.assertEqual(outcome["evidence"], {
                    "outcome": "cancelled", "executed": [4], "not_executed": [6], "first_received": 4,
                })

    def test_permanently_full_or_closed_channel_reports_summary_loss_when_cancelled(self):
        for channel in ("blocked", "closed"):
            with self.subTest(channel=channel):
                outcome = run_case("summary", signums=(signal.SIGTERM, signal.SIGINT), channel=channel)
                self.assertEqual(outcome["code"], 130, outcome["stderr"])
                self.assertEqual(outcome["evidence"]["first_received"], 4)
                self.assertEqual(outcome["evidence"]["outcome"], "success")
                self.assertIn("Não foi possível exibir o resumo completo", outcome["stderr"])
                self.assertNotIn("A saída capturada", outcome["stderr"])

    def test_reader_can_resume_and_receive_complete_summary(self):
        outcome = run_case("between", channel="resume")
        self.assertEqual(outcome["code"], 0, outcome["stderr"])
        self.assertEqual(outcome["calls"], ["-4", "-6"])
        self.assertEqual(outcome["evidence"]["outcome"], "success")
        self.assertIn("===== RESUMO PING =====", outcome["stdout"])
        self.assertIn("Resultado geral: Sucesso integral.", outcome["stdout"])
        self.assertNotIn("Não foi possível exibir o resumo completo", outcome["stderr"])

    def test_summary_partial_write_reports_presentation_without_changing_result(self):
        script = """
import contextlib
import io
import os
import suporte
from test_cli_backpressure import drain, saturate

read_fd, write_fd = os.pipe()
os.set_blocking(read_fd, False)
size = os.fpathconf(write_fd, "PC_PIPE_BUF")
saturate(write_fd)
# Espaço para um prefixo, com um resumo maior do que PIPE_BUF.
assert len(os.read(read_fd, size)) == size
result = suporte.diag.summarize_ping("x" * (size + 512), ())
errors = io.StringIO()
with os.fdopen(write_fd, "w") as out:
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(errors):
        suporte._show_battery(result, False)
data = drain(read_fd)
os.close(read_fd)
assert b"RESUMO PING" in data and b"Resultado geral" not in data
assert "Não foi possível exibir o resumo completo" in errors.getvalue()
assert "A saída capturada" not in errors.getvalue()
assert result.outcome == suporte.diag.NOT_RUN and not result.evidence
"""
        env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent)}
        result = subprocess.run([sys.executable, "-c", script],
                                capture_output=True, text=True, env=env, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
