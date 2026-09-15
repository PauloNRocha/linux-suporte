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
