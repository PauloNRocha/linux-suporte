"""Supervisão de comandos não interativos em Linux, sem dependência da interface."""

import codecs
from collections import deque
from dataclasses import dataclass, replace
import locale
import math
import os
import selectors
import signal
import subprocess
from threading import Condition, Lock, Thread
from time import monotonic, sleep, time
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
_PRESENTATION_LIMIT = 8
_PRESENTATION_GRACE = 0.05
_PRESENTATION_SLOT = Lock()

GROUP_ACTIVE = "active"
GROUP_ABSENT = "absent_observed"
GROUP_UNKNOWN = "unknown"
GROUP_ERROR = "inspection_error"

REAPED = "reaped"
ALREADY_REAPED = "already_reaped"
WAIT_LOST = "ownership_lost"
WAIT_DELEGATED = "delegated"
WAIT_PENDING = "pending"
WAIT_UNCONFIRMED = "unconfirmed"


@dataclass(frozen=True)
class PresentationResult:
    streams: tuple
    stdout_dropped: int
    stderr_dropped: int
    stdout_error: Optional[str]
    stderr_error: Optional[str]
    in_flight: Optional[str]

    @property
    def complete(self):
        return not (self.stdout_dropped or self.stderr_dropped or self.stdout_error
                    or self.stderr_error or self.in_flight)


class _Presentation:
    """Fila limitada e no máximo um callback em voo em todo o executor."""

    def __init__(self, callback, streams):
        self.callback = callback
        self.streams = tuple(streams)
        self._queue = deque()
        self._changed = Condition()
        self._dropped = dict.fromkeys(("stdout", "stderr"), 0)
        self._errors = dict.fromkeys(("stdout", "stderr"))
        self._started = self._closing = self._done = False
        self._in_flight = None

    def offer(self, name, text):
        with self._changed:
            if self._errors[name] or len(self._queue) >= _PRESENTATION_LIMIT:
                self._dropped[name] += 1
                return
            if not self._started:
                if not _PRESENTATION_SLOT.acquire(blocking=False):
                    self._dropped[name] += 1
                    return
                try:
                    Thread(target=self._deliver, daemon=True).start()
                except (RuntimeError, OSError) as exc:
                    _PRESENTATION_SLOT.release()
                    self._errors[name] = _detail(exc)
                    self._dropped[name] += 1
                    return
                self._started = True
            self._queue.append((name, text))
            self._changed.notify()

    def _deliver(self):
        try:
            while True:
                with self._changed:
                    self._changed.wait_for(lambda: self._queue or self._closing)
                    if not self._queue:
                        return
                    name, text = self._queue.popleft()
                    if self._errors[name]:
                        self._dropped[name] += 1
                        continue
                    self._in_flight = name
                try:
                    delivered = self.callback(name, text)
                except BaseException as exc:
                    error = _detail(exc)
                    with self._changed:
                        self._errors[name] = error
                else:
                    if delivered is False:
                        with self._changed:
                            self._dropped[name] += 1
                finally:
                    with self._changed:
                        self._in_flight = None
        finally:
            with self._changed:
                _PRESENTATION_SLOT.release()
                self._done = True
                self._changed.notify_all()

    def finish(self):
        with self._changed:
            self._closing = True
            self._changed.notify_all()
            if self._started:
                self._changed.wait_for(lambda: self._done, _PRESENTATION_GRACE)
            # Um callback já iniciado pode permanecer bloqueado. Nada novo é entregue.
            while self._queue:
                name, _ = self._queue.popleft()
                self._dropped[name] += 1
            return PresentationResult(
                self.streams, self._dropped["stdout"], self._dropped["stderr"],
                self._errors["stdout"], self._errors["stderr"], self._in_flight,
            )


def _detail(exc):
    return f"{type(exc).__name__}: {exc}"[:256]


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
class GroupObservation:
    state: str
    reason: str = ""


@dataclass(frozen=True)
class CleanupResult:
    term_sent: bool
    kill_sent: bool
    recovery: str
    group: GroupObservation
    errors: tuple = ()

    @property
    def reaped(self):
        return self.recovery in (REAPED, ALREADY_REAPED)

    @property
    def group_alive(self):
        return {GROUP_ACTIVE: True, GROUP_ABSENT: False}.get(self.group.state)

    @property
    def complete(self):
        return self.reaped and self.group_alive is False and not self.errors

    @property
    def supervision_failed(self):
        return (not self.reaped or self.group.state in (GROUP_ACTIVE, GROUP_ERROR)
                or bool(self.errors))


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
    presentation: Optional[PresentationResult] = None

    @property
    def signal(self):
        return -self.returncode if self.returncode is not None and self.returncode < 0 else None


class _Output:
    def __init__(self, selector, limit, presentation):
        self.selector = selector
        self.limit = limit
        self.presentation = presentation
        self.failed = False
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
        if self.failed:
            sleep(timeout)
            return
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
            if self.presentation is not None and name in self.presentation.streams:
                text = self.decoders[name].decode(data, final=not data)
                if text:
                    self.presentation.offer(name, text)

    def text(self, name):
        return self.buffers[name].decode(self.encoding, errors="replace")

    @property
    def drained(self):
        return len(self.eof) == len(self.buffers)


def _exited(pid):
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def _proc_scope():
    """Valida a correspondência dos PIDs e identifica visibilidade restrita."""
    try:
        with open("/proc/self/status", encoding="ascii", errors="replace") as status:
            namespace_pids = next((line.split()[1:] for line in status
                                   if line.startswith("NSpid:")), [])
        if namespace_pids != [str(os.getpid())]:
            return False, GroupObservation(GROUP_UNKNOWN, "Namespace dos PIDs de /proc não confirmado")
        with open("/proc/self/mountinfo", encoding="ascii", errors="replace") as mounts:
            proc_mounts = []
            for line in mounts:
                left, separator, right = line.partition(" - ")
                fields, filesystem = left.split(), right.split()
                if separator and len(fields) >= 6 and fields[4] == "/proc":
                    if len(filesystem) < 3 or filesystem[0] != "proc" or fields[3] != "/":
                        return False, GroupObservation(GROUP_UNKNOWN, "Montagem de /proc não confirmada")
                    proc_mounts.extend((fields[5] + "," + filesystem[2]).split(","))
        if not proc_mounts:
            return False, GroupObservation(GROUP_UNKNOWN, "Montagem de /proc não encontrada")
        if any(option.startswith("hidepid=") and option not in
               ("hidepid=0", "hidepid=off", "hidepid=1", "hidepid=noaccess")
               for option in proc_mounts):
            return True, GroupObservation(GROUP_UNKNOWN, "hidepid pode ocultar PIDs")
    except (OSError, ValueError) as exc:
        return False, GroupObservation(GROUP_ERROR, _detail(exc))
    return True, GroupObservation(GROUP_ABSENT)


def _group_alive(pgid, scope):
    can_scan, absence = scope
    if not can_scan:
        return absence
    group_id = str(pgid).encode("ascii")
    try:
        with os.scandir("/proc") as entries:
            for entry in entries:
                if not entry.name.isdecimal():
                    continue
                try:
                    with open(f"{entry.path}/stat", "rb") as stat:
                        prefix, separator, suffix = stat.read().rpartition(b")")
                    fields = suffix.split()
                    if (not separator or not prefix.startswith(entry.name.encode("ascii") + b" (")
                            or len(fields) < 4 or fields[0] not in b"R S D Z T t X x K W P I".split()
                            or not all(field.isdigit() for field in fields[1:4])):
                        raise ValueError("Campos de /proc/PID/stat incompletos ou inesperados")
                except (OSError, ValueError) as exc:
                    # Identidade numérica validada em _proc_scope. Uma entrada alheia
                    # pode ser excluída sem ler seu estado nem sinalizar processo algum.
                    try:
                        if os.getpgid(int(entry.name)) != pgid:
                            continue
                    except ProcessLookupError:
                        continue
                    except OSError:
                        pass
                    state = GROUP_UNKNOWN if isinstance(exc, (PermissionError, FileNotFoundError,
                                                              ProcessLookupError)) else GROUP_ERROR
                    if absence.state != GROUP_ERROR:
                        absence = GroupObservation(state, _detail(exc))
                    continue
                if fields[0] not in (b"Z", b"X", b"x") and fields[2] == fields[3] == group_id:
                    return GroupObservation(GROUP_ACTIVE)
    except OSError as exc:
        return GroupObservation(GROUP_ERROR, _detail(exc))
    return absence


def _note(errors, detail):
    if detail not in errors:
        errors.append(detail)


def _observe(process, scope, errors):
    if process.returncode is not None:
        raise ChildProcessError("O líder já foi recuperado")
    try:
        group = _group_alive(process.pid, scope) if _exited(process.pid) else GroupObservation(GROUP_ACTIVE)
    except ChildProcessError:
        raise
    except Exception as exc:
        group = GroupObservation(GROUP_ERROR, _detail(exc))
    if group.state == GROUP_ERROR:
        _note(errors, group.reason)
    return group


def _send(process, sig, errors):
    try:
        if process.returncode is not None:
            raise ChildProcessError("O líder já foi recuperado")
        _exited(process.pid)
        if process.pid == os.getpgrp():
            raise RuntimeError("O grupo supervisionado coincide com o grupo do executor")
        os.killpg(process.pid, sig)
        return True
    except ProcessLookupError:
        return False
    except ChildProcessError:
        raise
    except (OSError, RuntimeError) as exc:
        _note(errors, _detail(exc))
        return False


def _settle(process, output, deadline, scope, errors):
    while True:
        group = _observe(process, scope, errors)
        remaining = deadline - monotonic()
        if (group.state == GROUP_ABSENT and output.drained) or remaining <= 0:
            return group
        try:
            output.read(min(_POLL, remaining))
        except (Exception, KeyboardInterrupt) as exc:
            _note(errors, _detail(exc))
            output.failed = True


def _wait_once(process):
    if process.returncode is not None:
        return ALREADY_REAPED
    # Popen.wait() normaliza ECHILD como sucesso em CPython. Aqui é perda da
    # posse de wait, sem código conhecido. O PID é exclusivamente o do filho.
    pid, status = os.waitpid(process.pid, os.WNOHANG)
    if pid == 0:
        return WAIT_PENDING
    process.returncode = os.waitstatus_to_exitcode(status)
    return REAPED


_RECOVERY_LOCK = Lock()
_RECOVERY_PENDING = {}
_RECOVERY_LIMIT = 64
_recovery_running = False


def _reap_pending():
    global _recovery_running
    while True:
        with _RECOVERY_LOCK:
            if not _RECOVERY_PENDING:
                _recovery_running = False
                return
            processes = tuple(_RECOVERY_PENDING.values())
        for process in processes:
            try:
                if _wait_once(process) == WAIT_PENDING:
                    continue
            except ChildProcessError:
                pass
            except OSError:
                continue
            with _RECOVERY_LOCK:
                if _RECOVERY_PENDING.get(process.pid) is process:
                    del _RECOVERY_PENDING[process.pid]
        sleep(_POLL)


def _defer(process):
    global _recovery_running
    with _RECOVERY_LOCK:
        if len(_RECOVERY_PENDING) >= _RECOVERY_LIMIT:
            return False
        _RECOVERY_PENDING[process.pid] = process
        if not _recovery_running:
            try:
                Thread(target=_reap_pending, daemon=True).start()
            except (OSError, RuntimeError):
                del _RECOVERY_PENDING[process.pid]
                raise
            _recovery_running = True
    return True


def _recover(process, errors):
    try:
        state = _wait_once(process)
        if state != WAIT_PENDING:
            return state
    except ChildProcessError as exc:
        _note(errors, _detail(exc))
        return WAIT_LOST
    except (Exception, KeyboardInterrupt) as exc:
        _note(errors, _detail(exc))
    try:
        if _defer(process):
            return WAIT_DELEGATED
        _note(errors, "Limite de recuperações delegadas atingido")
    except (Exception, KeyboardInterrupt) as exc:
        _note(errors, _detail(exc))
    # Uma última sondagem sem bloqueio se a delegação não pôde ser iniciada.
    try:
        return _wait_once(process)
    except ChildProcessError as exc:
        _note(errors, _detail(exc))
        return WAIT_LOST
    except (Exception, KeyboardInterrupt) as exc:
        _note(errors, _detail(exc))
        return WAIT_UNCONFIRMED


def _cleanup(process, output, term_grace, kill_grace):
    errors = []
    term_sent = kill_sent = False
    term_deadline = None
    kill_attempted = False
    group = GroupObservation(GROUP_UNKNOWN, "Inspeção não concluída")
    try:
        scope = _proc_scope()
        group = _observe(process, scope, errors)
        if group.state != GROUP_ABSENT:
            term_deadline = monotonic() + term_grace
            term_sent = _send(process, signal.SIGTERM, errors)
        group = _settle(process, output, term_deadline or monotonic() + term_grace, scope, errors)
        if group.state != GROUP_ABSENT:
            kill_attempted = True
            kill_sent = _send(process, signal.SIGKILL, errors)
        if group.state != GROUP_ABSENT or not output.drained:
            group = _settle(process, output, monotonic() + kill_grace, scope, errors)
    except ChildProcessError as exc:
        _note(errors, _detail(exc))
        group = GroupObservation(GROUP_UNKNOWN, "Posse da espera não confirmada")
    except (Exception, KeyboardInterrupt) as exc:
        _note(errors, _detail(exc))
        group = GroupObservation(GROUP_ERROR, "Limpeza interrompida por erro de supervisão")
        # Ainda antes do wait que libera o identificador, e só com líder verificável.
        try:
            if term_deadline is None and not kill_attempted:
                term_sent = _send(process, signal.SIGTERM, errors)
                term_deadline = monotonic() + term_grace
            if not kill_attempted:
                sleep(max(0, term_deadline - monotonic()))
                kill_sent = _send(process, signal.SIGKILL, errors)
        except (Exception, KeyboardInterrupt) as emergency:
            _note(errors, _detail(emergency))
    finally:
        recovery = _recover(process, errors)
    return CleanupResult(term_sent, kill_sent, recovery, group, tuple(errors))


def execute(args, *, timeout, cancellation=None, on_output=None,
            output_streams=("stdout", "stderr"),
            capture_limit=CAPTURE_LIMIT, term_grace=0.3, kill_grace=0.5, env=None):
    """Executa argv em sessão isolada e captura os dois streams com limite.

    O executor tem a posse exclusiva do wait do filho. Use Cancellation em
    handlers. Callbacks são opcionais, serializados e entregues em melhor
    esforço. Retornar False informa descarte total ou parcial do fragmento.
    Um callback já em voo pode acabar após a devolução do resultado.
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
    presentation = _Presentation(on_output, output_streams) if on_output is not None else None
    started_at, started = time(), monotonic()
    state, error, process, cleanup = COMPLETED, None, None, None
    try:
        selector = selectors.DefaultSelector()
    except OSError as exc:
        return ExecutionResult(args, ERROR, started_at, monotonic() - started, timeout,
                               cancellation_reason=cancellation.reason, exception=exc)
    output = _Output(selector, capture_limit, presentation)
    close_errors = []
    try:
        if cancellation.reason is not None:
            state = CANCELLED
        else:
            try:
                process = subprocess.Popen(args, shell=False, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           start_new_session=True, env=env)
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
            finally:
                cleanup = _cleanup(process, output, term_grace, kill_grace)
    finally:
        resources = (selector,) if process is None else (process.stdout, process.stderr, selector)
        for resource in resources:
            try:
                resource.close()
            except (Exception, KeyboardInterrupt) as exc:
                _note(close_errors, _detail(exc))
                if state == COMPLETED:
                    state, error = ERROR, exc

    if cleanup is not None and close_errors:
        cleanup = replace(cleanup, errors=cleanup.errors + tuple(close_errors))
    delivery = presentation.finish() if presentation is not None else None
    returncode = process.returncode if cleanup is not None and cleanup.reaped else None
    if state == COMPLETED:
        if cancellation.reason is not None:
            state = CANCELLED
        elif cleanup is not None and (cleanup.supervision_failed or not output.drained):
            state = ERROR
        elif returncode is not None and returncode < 0:
            state = SIGNALED
    return ExecutionResult(
        args=args, state=state, started_at=started_at, duration=monotonic() - started,
        timeout=timeout, returncode=returncode,
        stdout=output.text("stdout"), stderr=output.text("stderr"),
        stdout_truncated=output.truncated["stdout"], stderr_truncated=output.truncated["stderr"],
        output_partial=process is not None and (state != COMPLETED or not output.drained),
        cancellation_reason=cancellation.reason, exception=error, cleanup=cleanup,
        presentation=delivery,
    )
