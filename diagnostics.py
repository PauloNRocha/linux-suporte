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
    """Executa um Ping para uma família IP e retorna evidência estruturada."""
    args = ["ping", f"-{family}", "-c", "4", host]
    completed = runner(args)
    status = STATUS_OK if completed.returncode == 0 else STATUS_FAIL
    return DiagnosticEvidence(
        name=f"ping_ipv{family}",
        status=status,
        details={
            "host": host,
            "family": family,
            "command": tuple(args),
            "returncode": completed.returncode,
        },
    )


def summarize_ping(host, evidence):
    """Consolida evidências de Ping preservando a regra de sucesso parcial."""
    evidence = tuple(evidence)
    success = any(item.status == STATUS_OK for item in evidence)
    return DiagnosticResult(
        status=STATUS_OK if success else STATUS_FAIL,
        summary=(
            "Teste de ping concluído com sucesso."
            if success
            else "Nenhum ping obteve resposta. Verifique o host ou a conectividade."
        ),
        evidence=evidence,
        details={
            "host": host,
            "families": tuple(item.details.get("family") for item in evidence),
        },
    )


def run_ping(host, families, runner):
    """Executa uma bateria de Ping sem depender de uma interface específica."""
    return summarize_ping(host, (ping_check(host, family, runner) for family in families))
