"""Núcleo reutilizável de diagnósticos, independente da interface."""

from dataclasses import dataclass, field

STATUS_OK = "ok"
STATUS_WARNING = "warning"
STATUS_FAIL = "fail"
STATUS_ERROR = "error"
STATUS_SKIPPED = "skipped"


@dataclass
class DiagnosticEvidence:
    """Evidência produzida por uma verificação individual."""

    name: str
    status: str
    details: dict = field(default_factory=dict)


@dataclass
class DiagnosticResult:
    """Resultado estruturado consumível por CLI, relatórios e futuras interfaces."""

    status: str
    summary: str
    evidence: tuple = ()
    details: dict = field(default_factory=dict)


def ping_check(host, family, runner):
    """Executa Ping para host já validado e family 4 ou 6.

    runner(args) recebe uma lista de argumentos e devolve CompletedProcess com
    returncode inteiro e stderr textual (ou None quando não há mensagem).
    O executor usa check=False, sem shell, e preserva stderr. Falhas locais
    OSError devem ser convertidas pelo executor em retorno 127, com tipo e
    mensagem da exceção em stderr. Não há captura de exceções neste núcleo;
    interrupções e erros de programação continuam propagando ao chamador.
    """
    args = ["ping", f"-{family}", "-c", "4", host]
    completed = runner(args)
    if completed.returncode == 0:
        status = STATUS_OK
    elif completed.returncode == 1:
        status = STATUS_FAIL
    else:
        status = STATUS_ERROR

    details = {
        "host": host,
        "family": family,
        "command": tuple(args),
        "returncode": completed.returncode,
    }
    if status == STATUS_ERROR:
        error_message = (getattr(completed, "stderr", None) or "").strip()
        details["error_message"] = error_message or (
            f"ping encerrou com código {completed.returncode} sem mensagem adicional."
        )

    return DiagnosticEvidence(
        name=f"ping_ipv{family}",
        status=status,
        details=details,
    )


def summarize_ping(host, evidence):
    """Consolida evidências de ping_check; coleção vazia significa skipped."""
    evidence = tuple(evidence)
    success = any(item.status == STATUS_OK for item in evidence)
    execution_error = any(item.status == STATUS_ERROR for item in evidence)
    if not evidence:
        status = STATUS_SKIPPED
        summary = "Nenhum teste de ping foi executado."
    elif success:
        status = STATUS_OK
        summary = "Teste de ping concluído com sucesso."
    elif execution_error:
        status = STATUS_ERROR
        summary = "Não foi possível concluir o teste de ping devido a erro de execução."
    else:
        status = STATUS_FAIL
        summary = "Nenhum ping obteve resposta. Verifique o host ou a conectividade."
    return DiagnosticResult(
        status=status,
        summary=summary,
        evidence=evidence,
        details={
            "host": host,
            "families": tuple(item.details.get("family") for item in evidence),
        },
    )


def run_ping(host, families, runner):
    """Executa Ping com o contrato de ping_check, sem interface.

    families é um iterável de famílias 4/6; vazio retorna skipped sem executar
    runner. Validação de host e seleção de famílias pertencem ao chamador.
    """
    return summarize_ping(host, (ping_check(host, family, runner) for family in families))


def trace_check(host, family, runner, command_exists):
    """Executa Traceroute/tracepath sem inferir chegada ao destino.

    host e family seguem as precondições de ping_check. runner segue o mesmo
    contrato de CompletedProcess e erros locais. command_exists(name) informa
    disponibilidade: traceroute tem prioridade; tracepath é usado só na ausência
    dele, nunca como repetição de uma execução que falhou. Não instala pacotes.
    """
    tool = next((name for name in ("traceroute", "tracepath") if command_exists(name)), None)
    details = {
        "host": host,
        "family": family,
        "tool": tool,
        "command": (),
        "returncode": None,
        # Sem analisar os saltos, retorno zero não comprova destino alcançado.
        "destination_reached": None,
    }
    if tool is None:
        status = STATUS_ERROR
        details["error_message"] = "Nem 'traceroute' nem 'tracepath' estão instalados."
    else:
        args = [tool, f"-{family}", host]
        completed = runner(args)
        details["command"] = tuple(args)
        details["returncode"] = completed.returncode
        status = STATUS_OK if completed.returncode == 0 else STATUS_ERROR
        if status == STATUS_ERROR:
            error_message = (getattr(completed, "stderr", None) or "").strip()
            details["error_message"] = error_message or (
                f"{tool} encerrou com código {completed.returncode} sem mensagem adicional."
            )
    return DiagnosticEvidence(f"traceroute_ipv{family}", status, details)


def summarize_trace(host, evidence):
    """Consolida execução por família; ok não significa rota ou destino saudável."""
    evidence = tuple(evidence)
    if not evidence:
        status = STATUS_SKIPPED
        summary = "Nenhum traceroute foi executado."
    elif any(item.status == STATUS_OK for item in evidence):
        status = STATUS_OK
        summary = "Execução do traceroute concluída."
    else:
        status = STATUS_ERROR
        summary = "Não foi possível concluir o traceroute devido a erro de execução."
    return DiagnosticResult(
        status=status,
        summary=summary,
        evidence=evidence,
        details={
            "host": host,
            "families": tuple(item.details.get("family") for item in evidence),
        },
    )


def run_trace(host, families, runner, command_exists):
    """Executa as famílias solicitadas; vazio retorna skipped sem consultar ferramentas."""
    return summarize_trace(
        host, (trace_check(host, family, runner, command_exists) for family in families),
    )
