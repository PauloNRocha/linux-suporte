"""Núcleo reutilizável de diagnósticos, independente da interface."""

from dataclasses import dataclass, field
from typing import Optional

import executor as ex
from ping_metrics import INVALID, parse_ping

STATUS_OK = "ok"
STATUS_WARNING = "warning"
STATUS_FAIL = "fail"
STATUS_ERROR = "error"
STATUS_SKIPPED = "skipped"

REPLIED = "replied"
REPLIED_WITH_LOSS = "replied_with_loss"
NO_RESPONSE = "no_response"
INCONCLUSIVE = "inconclusive"
TIMEOUT = "timeout"
CANCELLED = "cancelled"
START_ERROR = "start_error"
EXECUTION_ERROR = "execution_error"
NOT_RUN = "not_run"
SUCCESS = "success"
PARTIAL_SUCCESS = "partial_success"
COMPLETED = "completed"
PARTIAL_COMPLETION = "partial_completion"

PING_CONDITIONS = {
    REPLIED: "Destino respondeu.",
    REPLIED_WITH_LOSS: "Destino respondeu com perda nesta amostra.",
    NO_RESPONSE: "Nenhuma resposta ao Ping recebida durante o teste.",
    INCONCLUSIVE: "Resultado inconclusivo.",
    TIMEOUT: "Tempo limite atingido. Resposta inconclusiva.",
    CANCELLED: "Execução cancelada.",
    START_ERROR: "Falha ao iniciar o Ping.",
    EXECUTION_ERROR: "Erro de execução do Ping.",
}

TRACE_CONDITIONS = {
    COMPLETED: "Execução concluída.",
    TIMEOUT: "Tempo limite atingido.",
    CANCELLED: "Execução cancelada.",
    START_ERROR: "Falha ao iniciar o rastreamento.",
    EXECUTION_ERROR: "Erro de execução do rastreamento.",
}


@dataclass
class DiagnosticEvidence:
    """Evidência produzida por uma verificação individual."""

    name: str
    status: str
    details: dict = field(default_factory=dict)
    condition: Optional[str] = None


@dataclass
class DiagnosticResult:
    """Resultado estruturado consumível por CLI e interfaces futuras."""

    status: str
    summary: str
    evidence: tuple = ()
    details: dict = field(default_factory=dict)
    outcome: Optional[str] = None


def execution_problem(result):
    """Descreve falhas de supervisão sem interpretar códigos do diagnóstico."""
    if not isinstance(result, ex.ExecutionResult) or result.state == ex.COMPLETED:
        return None
    if result.state == ex.TIMEOUT:
        return f"Tempo limite de {result.timeout:g} s excedido."
    if result.state == ex.CANCELLED:
        return "Execução cancelada."
    if result.state == ex.SIGNALED:
        return f"Processo encerrado por sinal {result.signal}."
    if result.exception is not None:
        return f"{type(result.exception).__name__}: {result.exception}"
    return "Não foi possível concluir a supervisão do processo ou de suas saídas."


def _record_execution(details, result, tool):
    details.update(returncode=result.returncode, executed=result.returncode is not None)
    if isinstance(result, ex.ExecutionResult):
        details.update(execution=result, execution_state=result.state, duration=result.duration,
                       cancellation_reason=result.cancellation_reason,
                       executed=details["executed"] or result.cleanup is not None)
    else:
        code = result.returncode
        details.update(stdout=getattr(result, "stdout", None), stderr=getattr(result, "stderr", None),
                       execution_state=NOT_RUN if code is None else ex.SIGNALED if code < 0 else ex.COMPLETED,
                       duration=None, cancellation_reason=None)
    problem = execution_problem(result)
    if problem or result.returncode not in (0, 1) or (tool != "ping" and result.returncode != 0):
        stderr = getattr(result, "stderr", None)
        details["error_message"] = problem or (stderr or "").strip() or (
            f"{tool} encerrou com código {result.returncode} sem mensagem adicional."
        )


def _execution_condition(details):
    return {
        ex.CANCELLED: CANCELLED,
        ex.TIMEOUT: TIMEOUT,
        ex.START_ERROR: START_ERROR,
        ex.ERROR: EXECUTION_ERROR,
        ex.SIGNALED: EXECUTION_ERROR,
        NOT_RUN: EXECUTION_ERROR,
    }.get(details["execution_state"])


def ping_check(host, family, runner):
    """Interpreta o resultado de `ping -c 4` em um host já validado."""
    args = ["ping", f"-{family}", "-c", "4", host]
    result = runner(args)
    details = {"host": host, "family": family, "command": tuple(args)}
    _record_execution(details, result, "ping")
    incomplete = bool(getattr(result, "output_partial", False)
                      or getattr(result, "stdout_truncated", False)
                      or details["execution_state"] in (ex.TIMEOUT, ex.CANCELLED, ex.SIGNALED, ex.ERROR))
    stdout = getattr(result, "stdout", None)
    metrics = parse_ping(stdout if isinstance(stdout, str) else "", family, incomplete=incomplete)
    details["metrics"] = metrics

    condition = _execution_condition(details)
    if condition is None:
        packets = metrics.packets
        if result.returncode not in (0, 1):
            condition = EXECUTION_ERROR
        elif (incomplete or metrics.availability == INVALID or metrics.address_conflict
              or not packets or not packets.transmitted):
            condition = INCONCLUSIVE
        elif result.returncode == 0 and packets.received:
            condition = REPLIED if packets.received == packets.transmitted else REPLIED_WITH_LOSS
        elif result.returncode == 1 and not packets.received:
            condition = NO_RESPONSE
        else:
            condition = INCONCLUSIVE

    status = {REPLIED: STATUS_OK, REPLIED_WITH_LOSS: STATUS_OK, NO_RESPONSE: STATUS_FAIL,
              INCONCLUSIVE: STATUS_WARNING, CANCELLED: STATUS_SKIPPED}.get(condition, STATUS_ERROR)
    return DiagnosticEvidence(f"ping_ipv{family}", status, details, condition)


def trace_check(host, family, runner, command_exists):
    """Registra execução do rastreador disponível, com fallback por ausência."""
    tool = next((name for name in ("traceroute", "tracepath") if command_exists(name)), None)
    details = {
        "host": host, "family": family, "tool": tool, "command": (),
        "returncode": None, "destination_reached": None, "duration": None,
        "executed": False, "execution_state": NOT_RUN, "cancellation_reason": None,
    }
    if tool is None:
        condition = EXECUTION_ERROR
        details["error_message"] = "Nem 'traceroute' nem 'tracepath' estão instalados."
    else:
        args = [tool, f"-{family}", host]
        details["command"] = tuple(args)
        result = runner(args)
        _record_execution(details, result, tool)
        condition = _execution_condition(details) or (COMPLETED if result.returncode == 0 else EXECUTION_ERROR)

    status = {COMPLETED: STATUS_OK, CANCELLED: STATUS_SKIPPED}.get(condition, STATUS_ERROR)
    return DiagnosticEvidence(f"traceroute_ipv{family}", status, details, condition)


def _interruption(item):
    return item.details.get("cancellation_reason") or (
        CANCELLED if item.condition == CANCELLED or item.status == STATUS_SKIPPED else None
    )


def _battery_details(host, evidence, requested, interruption):
    families = tuple(item.details["family"] for item in evidence)
    executed = tuple(item.details["family"] for item in evidence if item.details.get("executed", True))
    requested = families if requested is None else tuple(requested)
    missing = tuple(family for family in requested if family not in executed)
    interruption = interruption or next((reason for item in evidence if (reason := _interruption(item))), None)
    return {
        "host": host, "families": families, "families_requested": requested,
        "families_executed": executed, "families_not_executed": missing,
        "interruption_reason": interruption,
        "complete": bool(requested) and not missing and interruption is None,
    }


def summarize_ping(host, evidence, *, requested=None, interruption=None):
    evidence = tuple(evidence)
    details = _battery_details(host, evidence, requested, interruption)
    count = len(details["families_requested"])
    positives = sum(item.status == STATUS_OK for item in evidence)
    negatives = sum(item.status == STATUS_FAIL for item in evidence)
    if not count:
        outcome, status, summary = NOT_RUN, STATUS_SKIPPED, "Nenhum teste de ping foi executado."
    elif details["interruption_reason"]:
        outcome, status, summary = CANCELLED, STATUS_SKIPPED, "Ping cancelado."
    elif positives == count and details["complete"]:
        outcome, status, summary = SUCCESS, STATUS_OK, "Sucesso integral."
    elif positives:
        outcome, status, summary = PARTIAL_SUCCESS, STATUS_WARNING, "Sucesso parcial."
    elif negatives == count and details["complete"]:
        outcome, status, summary = NO_RESPONSE, STATUS_FAIL, "Nenhuma resposta nas famílias testadas."
    else:
        status = STATUS_ERROR if any(item.status == STATUS_ERROR for item in evidence) else STATUS_WARNING
        outcome, summary = INCONCLUSIVE, "Resultado inconclusivo."
    return DiagnosticResult(status, summary, evidence, details, outcome)


def summarize_trace(host, evidence, *, requested=None, interruption=None):
    evidence = tuple(evidence)
    details = _battery_details(host, evidence, requested, interruption)
    count = len(details["families_requested"])
    completed = sum(item.status == STATUS_OK for item in evidence)
    if not count:
        outcome, status, summary = NOT_RUN, STATUS_SKIPPED, "Nenhum traceroute foi executado."
    elif details["interruption_reason"]:
        outcome, status, summary = CANCELLED, STATUS_SKIPPED, "Traceroute cancelado."
    elif completed == count and details["complete"]:
        outcome, status, summary = COMPLETED, STATUS_OK, "Execução concluída."
    elif completed:
        outcome, status, summary = PARTIAL_COMPLETION, STATUS_WARNING, "Execução parcialmente concluída."
    elif len(evidence) == count and all(item.condition == TIMEOUT for item in evidence):
        outcome, status, summary = TIMEOUT, STATUS_ERROR, "Tempo limite atingido."
    else:
        outcome, status, summary = EXECUTION_ERROR, STATUS_ERROR, "Erro de execução do Traceroute."
    return DiagnosticResult(status, summary, evidence, details, outcome)


def _run_battery(host, families, check, summarize, cancellation):
    requested = tuple(families)
    evidence = []
    for family in requested:
        if cancellation is not None and cancellation.reason is not None:
            break
        item = check(family)
        evidence.append(item)
        if _interruption(item):
            break
    return summarize(host, evidence, requested=requested,
                     interruption=cancellation.reason if cancellation is not None else None)


def run_ping(host, families, runner, *, cancellation=None):
    """Executa as famílias em ordem e preserva a evidência já coletada ao cancelar."""
    return _run_battery(host, families, lambda family: ping_check(host, family, runner),
                        summarize_ping, cancellation)


def run_trace(host, families, runner, command_exists, *, cancellation=None):
    """Executa as famílias em ordem, mantendo chegada ao destino indeterminada."""
    return _run_battery(host, families, lambda family: trace_check(host, family, runner, command_exists),
                        summarize_trace, cancellation)
