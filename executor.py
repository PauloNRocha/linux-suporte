"""Supervisão de comandos não interativos em Linux, sem dependência da interface."""

import codecs
from dataclasses import dataclass
import locale
import math
import os
import selectors
import signal
import subprocess
from threading import Thread
from time import monotonic, time
from typing import Optional


COMPLETED = "completed"
TIMEOUT = "timeout"
CANCELLED = "cancelled"
START_ERROR = "start_error"
SIGNALED = "signaled"
ERROR = "error"

CAPTURE_LIMIT = 256 * 1024
_READ_SIZE = 64 * 1024
_POLL = 0.05


class Cancellation:
    """Pedido cooperativo. O handler da CLI só registra o primeiro sinal."""

    def __init__(self):
        # setdefault preserva a primeira causa inclusive se um handler reentrar.
        self._request = {}

    def cancel(self, reason="requested"):
        self._request.setdefault("reason", reason)

    @property
    def reason(self):
        return self._request.get("reason")


@dataclass(frozen=True)
class CleanupResult:
    term_sent: bool
    kill_sent: bool
    reaped: bool
    group_alive: Optional[bool]
    errors: tuple = ()

    @property
    def complete(self):
        return self.reaped and self.group_alive is False and not self.errors


@dataclass(frozen=True)
class ExecutionResult:
    args: tuple
    state: str
    started_at: float
    duration: float
    timeout: float
    returncode: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    output_partial: bool = False
    cancellation_reason: Optional[str] = None
    exception: Optional[Exception] = None
    cleanup: Optional[CleanupResult] = None

    @property
    def signal(self):
        return -self.returncode if self.returncode is not None and self.returncode < 0 else None


class _Output:
    def __init__(self, selector, limit, callback):
        self.selector = selector
        self.limit = limit
        self.callback = callback
        self.encoding = locale.getpreferredencoding(False)
        self.buffers = {name: bytearray() for name in ("stdout", "stderr")}
        self.truncated = {name: False for name in self.buffers}
        self.decoders = {
            name: codecs.getincrementaldecoder(self.encoding)(errors="replace")
            for name in self.buffers
        }
        self.eof = set()

    def register(self, process):
        for name in self.buffers:
            pipe = getattr(process, name)
            os.set_blocking(pipe.fileno(), False)
            self.selector.register(pipe, selectors.EVENT_READ, name)

    def read(self, timeout):
        for key, _ in self.selector.select(timeout):
            try:
                data = os.read(key.fd, _READ_SIZE)
            except BlockingIOError:
                continue
            name = key.data
            if data:
                buffer = self.buffers[name]
                room = self.limit - len(buffer)
                buffer.extend(data[:room])
                self.truncated[name] |= len(data) > room
            else:
                self.selector.unregister(key.fileobj)
                self.eof.add(name)
            if self.callback is not None:
                text = self.decoders[name].decode(data, final=not data)
                if text:
                    self.callback(name, text)

    def text(self, name):
        return self.buffers[name].decode(self.encoding, errors="replace")

    @property
    def drained(self):
        return len(self.eof) == len(self.buffers)


def _exited(pid):
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def _group_alive(pgid):
    """Observa membros visíveis e ignora zumbis. None indica /proc indisponível."""
    group_id = str(pgid).encode("ascii")
    try:
        with os.scandir("/proc") as entries:
            for entry in entries:
                if not entry.name.isdecimal():
                    continue
                try:
                    with open(f"{entry.path}/stat", "rb") as stat:
                        fields = stat.read().rsplit(b")", 1)[-1].split()
                except (FileNotFoundError, ProcessLookupError, PermissionError):
                    continue
                # Após comm: estado, PPID, PGID e SID. O líder criou a sessão.
                if len(fields) >= 4 and fields[0] not in (b"Z", b"X"):
                    if fields[2] == fields[3] == group_id:
                        return True
    except OSError:
        return None
    return False


def _send(pgid, sig, errors):
    try:
        # Nunca sinalizar um PGID cujo líder já foi recuperado por outro código.
        _exited(pgid)
        if pgid == os.getpgrp():
            raise RuntimeError("O grupo supervisionado coincide com o grupo do executor")
        os.killpg(pgid, sig)
        return True
    except ProcessLookupError:
        return False
    except (OSError, RuntimeError) as exc:
        errors.append(str(exc))
        return False


def _settle(pid, output, seconds, errors):
    deadline = monotonic() + seconds
    while True:
        exited = _exited(pid)
        live = _group_alive(pid) if exited else True
        remaining = deadline - monotonic()
        if (exited and live is False and output.drained) or remaining <= 0:
            return exited, live
        try:
            output.read(min(_POLL, remaining))
        except (Exception, KeyboardInterrupt) as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            output.callback = None
            for key in list(output.selector.get_map().values()):
                output.selector.unregister(key.fileobj)


def _cleanup(process, output, term_grace, kill_grace):
    errors = []
    term_sent = kill_sent = reaped = False
    live = None
    try:
        exited = _exited(process.pid)
        live = _group_alive(process.pid) if exited else True
        if live is not False:
            term_sent = _send(process.pid, signal.SIGTERM, errors)
        # Mesmo sem sobreviventes, ainda pode haver bytes no pipe após a saída.
        exited, live = _settle(process.pid, output, term_grace, errors)
        if live is not False:
            kill_sent = _send(process.pid, signal.SIGKILL, errors)
        if not exited or live is not False or not output.drained:
            exited, live = _settle(process.pid, output, kill_grace, errors)
        if exited:
            # Sem novos sinais depois deste wait: o PID/PGID poderá ser reutilizado.
            process.wait(timeout=0)
            reaped = True
        else:
            # Exceção operacional, por exemplo espera ininterruptível. Sem bloquear a CLI.
            Thread(target=process.wait, daemon=True).start()
    except (OSError, RuntimeError, subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
        live = None
    return CleanupResult(term_sent, kill_sent, reaped, live, tuple(errors))


def execute(args, *, timeout, cancellation=None, on_output=None,
            capture_limit=CAPTURE_LIMIT, term_grace=0.3, kill_grace=0.5):
    """Executa argv em sessão isolada e captura os dois streams com limite.

    O executor tem a posse exclusiva do wait do filho. Use Cancellation em
    handlers e forneça um callback rápido, que não bloqueie o supervisor.
    Os prazos não tornam a criação do processo nem o kernel interrompíveis.
    """
    if isinstance(args, (str, bytes)):
        raise TypeError("Use uma sequência de argumentos")
    args = tuple(args)
    if not args or not args[0]:
        raise ValueError("Informe o executável")
    if not all(math.isfinite(n) and n > 0 for n in (timeout, term_grace, kill_grace)):
        raise ValueError("Os prazos devem ser finitos e positivos")
    if not isinstance(capture_limit, int) or capture_limit < 0:
        raise ValueError("O limite de captura deve ser um inteiro não negativo")

    cancellation = cancellation if cancellation is not None else Cancellation()
    started_at, started = time(), monotonic()
    state, error, process, cleanup = COMPLETED, None, None, None
    try:
        selector = selectors.DefaultSelector()
    except OSError as exc:
        return ExecutionResult(args, ERROR, started_at, monotonic() - started, timeout,
                               cancellation_reason=cancellation.reason, exception=exc)
    with selector:
        output = _Output(selector, capture_limit, on_output)
        if cancellation.reason is not None:
            state = CANCELLED
        else:
            try:
                process = subprocess.Popen(args, shell=False, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           start_new_session=True)
            except (OSError, ValueError) as exc:
                state, error = START_ERROR, exc
        if process is not None:
            try:
                output.register(process)
                deadline = started + timeout
                while True:
                    if cancellation.reason is not None:
                        state = CANCELLED
                        break
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        state = TIMEOUT
                        break
                    if _exited(process.pid):
                        break
                    output.read(min(_POLL, remaining))
            except KeyboardInterrupt:
                cancellation.cancel("KeyboardInterrupt")
                state = CANCELLED
            except Exception as exc:
                state, error = ERROR, exc
                output.callback = None
            finally:
                try:
                    cleanup = _cleanup(process, output, term_grace, kill_grace)
                finally:
                    process.stdout.close()
                    process.stderr.close()

    returncode = process.returncode if cleanup is not None and cleanup.reaped else None
    if state == COMPLETED:
        if cancellation.reason is not None:
            state = CANCELLED
        elif returncode is not None and returncode < 0:
            state = SIGNALED
        elif cleanup is not None and (not cleanup.complete or not output.drained):
            state = ERROR
    return ExecutionResult(
        args=args, state=state, started_at=started_at, duration=monotonic() - started,
        timeout=timeout, returncode=returncode,
        stdout=output.text("stdout"), stderr=output.text("stderr"),
        stdout_truncated=output.truncated["stdout"], stderr_truncated=output.truncated["stderr"],
        output_partial=process is not None and (state != COMPLETED or not output.drained),
        cancellation_reason=cancellation.reason, exception=error, cleanup=cleanup,
    )
