#!/usr/bin/env python3
# SUPORTE LINUX - Ferramenta de diagnóstico
# Autor: Paulo Rocha
# Desenvolvimento: ChatGPT (OpenAI) / Codex
# Licença: MIT
"""Migração da v0.2.8: biblioteca padrão e comandos nativos do Linux."""

from contextlib import contextmanager
import errno
import io
import ipaddress
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
from urllib.parse import unquote

import diagnostics as diag
import executor as ex
import ping_metrics as pm

VERSION = "0.5.0"

COMMAND_TIMEOUTS = {
    "clear": 3,
    "lscpu": 10,
    "free": 10,
    "df": 15,
    "ip": 10,
    "resolvectl": 10,
    "ping": 30,
    "traceroute": 180,
    "tracepath": 180,
}
_active_cancellation = None


def message(prefix, text, color, error=False):
    stream = sys.stderr if error else sys.stdout
    label = f"\033[{color}m{prefix}\033[0m" if stream.isatty() else prefix
    print(f"{label} {text}", file=stream, flush=True)


def ok(text):
    message("[OK]", text, 32)


def warn(text):
    message("[!]", text, 33)


def err(text):
    message("[X]", text, 31, error=True)


def header(text):
    message("\n==>", text, 34)


def ask(prompt):
    """Prefere o TTY controlador; EOF encerra em vez de repetir o menu."""
    if not sys.stdin.isatty():
        try:
            # r+ exige seek em BufferedRandom; TTY precisa de streams separados.
            with open("/dev/tty", "r", encoding="utf-8", errors="replace") as reader:
                with open("/dev/tty", "w", encoding="utf-8") as writer:
                    writer.write(prompt)
                    writer.flush()
                    line = reader.readline()
                    if not line:
                        raise EOFError
                    return line.rstrip("\n")
        except OSError:
            pass
    return input(prompt)


def has_cmd(command):
    return shutil.which(command) is not None


def _write_progress(stream, text):
    """Entrega um fragmento sem mudar as flags dos descritores herdados."""
    if stream is None:
        raise OSError(errno.EBADF, "Fluxo de saída indisponível")
    if isinstance(stream, io.StringIO):
        stream.write(text)
        return True
    data = text.encode(stream.encoding or "utf-8", errors=stream.errors or "replace")
    fd = stream.fileno()
    mode = os.fstat(fd).st_mode
    try:
        if stat.S_ISSOCK(mode):
            with socket.socket(fileno=os.dup(fd)) as channel:
                return channel.send(data, socket.MSG_DONTWAIT) == len(data)
        if stat.S_ISFIFO(mode) or stat.S_ISCHR(mode):
            # Reabre com descrição própria. dup() + set_blocking mudaria
            # O_NONBLOCK também no descritor que a CLI e o shell compartilham.
            target = os.open(f"/proc/self/fd/{fd}", os.O_WRONLY | os.O_NONBLOCK | os.O_NOCTTY)
        else:
            target = os.dup(fd)
        try:
            return os.write(target, data) == len(data)
        finally:
            os.close(target)
    except BlockingIOError:
        return False


def _try_progress(stream, text):
    """Tenta apresentar texto sem propagar falhas do canal para o diagnóstico."""
    try:
        return _write_progress(stream, text)
    except (OSError, ValueError):
        return False


def _notice(text, *, error=False, prefer_stderr=False):
    prefix, color = ("[X]", 31) if error else ("[!]", 33)
    streams = (sys.stderr, sys.stdout) if error or prefer_stderr else (sys.stdout, sys.stderr)
    for stream in streams:
        try:
            label = f"\033[{color}m{prefix}\033[0m" if stream is not None and stream.isatty() else prefix
            if _write_progress(stream, f"{label} {text}\n"):
                return
        except (OSError, ValueError):
            continue


@contextmanager
def _cancellation_scope(cancellation):
    global _active_cancellation
    previous = _active_cancellation
    _active_cancellation = cancellation
    try:
        yield
    finally:
        _active_cancellation = previous


def _ping_environment():
    env = os.environ.copy()
    override = env.pop("LC_ALL", "")
    if override:
        env["LANG"] = override
        for key in env:
            if key.startswith("LC_"):
                env[key] = override
    env.update(LC_MESSAGES="C", LC_NUMERIC="C")
    env.pop("LANGUAGE", None)
    return env


def run_command(args, capture=False, quiet_error=False, *, cancellation=None):
    """Aplica a política da CLI aos comandos de diagnóstico e coleta."""
    standalone = cancellation is None
    if standalone:
        cancellation = ex.Cancellation()
    streams = {}
    if not capture:
        streams["stdout"] = sys.stdout
    if not quiet_error:
        streams["stderr"] = sys.stderr

    with _cancellation_scope(cancellation):
        result = ex.execute(args, timeout=COMMAND_TIMEOUTS[args[0]],
                            cancellation=cancellation,
                            on_output=lambda name, text: _write_progress(streams[name], text),
                            output_streams=streams,
                            env=_ping_environment() if args[0] == "ping" else None)

    if result.cleanup is not None and not result.cleanup.complete:
        _notice(f"Não foi possível confirmar a limpeza do grupo de '{args[0]}'.")
    if result.output_partial or result.stdout_truncated or result.stderr_truncated:
        _notice(f"A saída capturada de '{args[0]}' está parcial ou foi truncada.")
    if result.presentation is not None and not result.presentation.complete:
        _notice(f"A apresentação de '{args[0]}' perdeu fragmentos ou não pôde ser confirmada.")
    problem = diag.execution_problem(result)
    if problem and result.state != ex.CANCELLED:
        _notice(f"Não foi possível executar ou concluir '{args[0]}'. {problem}", error=True)
    if standalone and (cancellation.reason is not None or result.state == ex.CANCELLED):
        raise KeyboardInterrupt
    return result


def _command_ok(result):
    return diag.execution_problem(result) is None and result.returncode == 0


def _complete_stdout(result):
    if _command_ok(result) and not getattr(result, "stdout_truncated", False):
        return result.stdout or ""
    return ""


def _run_install_command(args):
    """Preserva descritores, grupo e política de espera do instalador consentido."""
    try:
        return subprocess.run(args, check=False).returncode == 0
    except OSError as exc:
        err(f"Não foi possível executar '{args[0]}'. {exc}")
        return False


def detect_pkg_manager():
    return next((pm for pm in ("apt-get", "apt", "dnf", "yum", "pacman")
                 if has_cmd(pm)), "")


def package_for_cmd(command, pm):
    if pm not in ("apt-get", "apt", "dnf", "yum", "pacman"):
        return ""
    return {
        "ping": "iputils-ping" if pm in ("apt-get", "apt") else "iputils",
        "ip": "iproute" if pm in ("dnf", "yum") else "iproute2",
        "traceroute": "traceroute",
    }.get(command, "")


def install_pkg(package):
    pm = detect_pkg_manager()
    if not pm:
        err("Nenhum gerenciador de pacotes suportado encontrado (apt, dnf, yum ou pacman).")
        return False
    args = ([pm, "-S", "--noconfirm", package] if pm == "pacman"
            else [pm, "install", "-y", package])
    if os.geteuid() != 0:
        if not has_cmd("sudo"):
            err(f"Permissão negada: execute como root ou tenha 'sudo' configurado para instalar '{package}'.")
            return False
        args.insert(0, "sudo")
    print(f">>> Instalando pacote '{package}' via {pm}...", flush=True)
    if not _run_install_command(args):
        err(f"Falha ao instalar '{package}'.")
        return False
    ok(f"Pacote '{package}' instalado.")
    return True


def ensure_cmd(command, purpose):
    if has_cmd(command):
        return True
    warn(f"Comando '{command}' não encontrado.")
    pm = detect_pkg_manager()
    if not pm:
        err("Nenhum gerenciador de pacotes suportado encontrado (apt, dnf, yum ou pacman).")
        return False
    package = package_for_cmd(command, pm)
    if not package:
        err(f"Não foi possível determinar automaticamente o pacote de '{command}' para '{pm}'.")
        warn("Instale o comando manualmente e tente novamente.")
        return False
    if ask(f"Instalar o pacote '{package}' agora? [s/N]: ").lower() in ("s", "sim"):
        if not install_pkg(package):
            return False
        if has_cmd(command):
            return True
        err(f"Mesmo após instalar '{package}', '{command}' não foi encontrado.")
        return False
    warn(f"Não é possível continuar: {purpose} sem '{command}'.")
    return False


def is_ipv4_literal(address):
    try:
        # Python 3.9.0–3.9.4 ainda aceitava zeros, mas não os inclui ao formatar.
        return str(ipaddress.IPv4Address(address)) == address
    except ValueError:
        return False


def is_ipv6_literal(address):
    address, separator, zone = address.partition("%")
    if separator and (not zone or not all(c.isalnum() or c in "_.-" for c in zone)):
        return False
    if "." in address and not is_ipv4_literal(address.rsplit(":", 1)[-1]):
        return False
    try:
        ipaddress.IPv6Address(address)
        return True
    except ValueError:
        return False


def _looks_like_ipv4(host):
    # Detecta também grafias que uma URL ou IDNA pode converter em números.
    host = unquote(host)
    if not host.isascii():
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError:
            return False
    parts = [part for part in host.split(".") if part]
    return bool(parts) and all(re.fullmatch(r"[+-]?(?:[0-9]+|0[xX][0-9A-Fa-f]*)", part) for part in parts)


def _parse_host(entrada):
    invalid = "", "Entrada inválida. Digite apenas domínio ou IP."
    invalid_ipv4 = "", (
        "Endereço numérico inválido ou ambíguo. A entrada foi recusada e nenhum diagnóstico foi executado. "
        "Use IPv4 em formato decimal com quatro octetos de 0 a 255 e sem zeros à esquerda, como 127.0.0.1."
    )
    # Aceita sequências de tecla antes do endereço, sem juntar partes do host.
    entrada = re.sub(r"^(?:\x1b\[[0-9;]*[A-Za-z])+", "", entrada.strip()).strip()
    if not entrada.isprintable():
        return invalid

    endereco = re.sub(r"^[A-Za-z][A-Za-z0-9+.-]*://", "", entrada, count=1)
    authority = re.split(r"[/?#]", endereco, maxsplit=1)[0]
    if any(c.isspace() for c in authority):
        return invalid

    host = authority.rsplit("@", 1)[-1]
    port = None
    if host.startswith("["):
        bracketed = re.fullmatch(r"\[([^]]+)\](?::([0-9]+))?", host)
        if not bracketed or ":" not in bracketed[1]:
            return invalid
        host, port = bracketed.groups()
    elif host.count(":") == 1:
        host, port = host.split(":", 1)

    if port is not None:
        if not re.fullmatch(r"[0-9]+", port):
            return invalid
        # Limita a conversão para qualquer quantidade de zeros à esquerda.
        digits = port.lstrip("0") or "0"
        if len(digits) > 5 or int(digits) > 65535:
            return invalid

    if "[" in host or "]" in host:
        return invalid
    if ":" in host:
        if is_ipv6_literal(host):
            return host, ""
        tail = host.partition("%")[0].rsplit(":", 1)[-1]
        if "." in tail and not is_ipv4_literal(tail):
            return invalid_ipv4
        return invalid
    if _looks_like_ipv4(host) and not is_ipv4_literal(host):
        return invalid_ipv4
    # Mesmo com shell=False, um host começando com '-' seria uma opção.
    if host.startswith("-"):
        return invalid
    return (host, "") if any(c.isalnum() for c in host) else invalid


def extrair_host(entrada):
    """Retorna o host validado ou uma string vazia."""
    return _parse_host(entrada)[0]


def choose_protocol(host):
    for valid, choice, family in ((is_ipv4_literal, "1", 4), (is_ipv6_literal, "2", 6)):
        if valid(host):
            _try_progress(sys.stdout, f">>> Endereço IPv{family} detectado; usando IPv{family} automaticamente.\n")
            return choice
    while True:
        print("Escolha o protocolo:\n1) IPv4\n2) IPv6\n3) Ambos (padrão)")
        choice = ask("Protocolo (1-3) [3]: ") or "3"
        if choice in ("1", "2", "3"):
            return choice
        warn("Opção inválida!")


def _run_trace(ipver, host):
    """Mantém o retorno booleano do helper antigo, usando o núcleo estruturado."""
    evidence = diag.trace_check(host, int(ipver[1:]), run_command, has_cmd)
    if evidence.details["tool"] is None:
        err(evidence.details["error_message"])
    return evidence.status == diag.STATUS_OK


_METRIC_LABELS = {
    pm.PARTIAL: "Parciais.",
    pm.UNAVAILABLE: "Indisponíveis.",
    pm.UNRECOGNIZED: "Formato não reconhecido.",
    pm.INVALID: "Valores inválidos ou inconsistentes.",
}


def _format_number(value):
    return format(value, "f").replace(".", ",") if value is not None else "Indisponível"


def _ping_summary_lines(metrics):
    lines = []
    reported = metrics.reported_address or metrics.address
    if reported is not None:
        lines.append(f"  Endereço informado pelo comando: {reported}")
    if metrics.address_conflict:
        lines.append("  Inconsistência de endereço. Origem das respostas indeterminada.")
    if metrics.availability != pm.KNOWN:
        lines.append(f"  Métricas: {_METRIC_LABELS[metrics.availability]}")
    if metrics.packets is not None:
        packets = metrics.packets
        lines.extend((f"  Transmitidos: {packets.transmitted}", f"  Recebidos: {packets.received}"))
        lines.append("  Perda: Indisponível" if packets.loss_percent is None
                     else f"  Perda: {_format_number(packets.loss_percent)}%")
        if packets.duplicates is not None:
            lines.append(f"  Duplicados: {packets.duplicates}")
        if packets.errors is not None:
            lines.append(f"  Erros reportados: {packets.errors}")
    else:
        lines.extend(("  Transmitidos: Indisponível", "  Recebidos: Indisponível", "  Perda: Indisponível"))
    if metrics.rtt is None:
        lines.append("  RTT: Indisponível")
    else:
        rtt = metrics.rtt
        for label, value in (("mínimo", rtt.minimum), ("médio", rtt.average), ("máximo", rtt.maximum)):
            lines.append(f"  RTT {label}: {_format_number(value)} {rtt.unit}")
        if rtt.mdev is not None:
            lines.append(f"  mdev (desvio padrão populacional): {_format_number(rtt.mdev)} {rtt.unit}")
    return lines


def _show_battery(result, trace):
    title = "TRACEROUTE" if trace else "PING"
    labels = diag.TRACE_CONDITIONS if trace else diag.PING_CONDITIONS
    lines = [f"\n===== RESUMO {title} =====", f"Destino: {result.details['host']}"]
    by_family = {item.details["family"]: item for item in result.evidence}
    for family in result.details["families_requested"]:
        lines.append(f"\nIPv{family}")
        item = by_family.get(family)
        if item is None:
            lines.append("  Resultado: Teste não executado.")
            continue
        if not trace:
            lines.extend(_ping_summary_lines(item.details["metrics"]))
        elif item.details["tool"] is not None:
            lines.append(f"  Ferramenta: {item.details['tool']}")
        lines.append(f"  Resultado: {labels[item.condition]}")
        if item.details.get("error_message"):
            lines.append(f"  Detalhe: {item.details['error_message']}")
    if trace:
        lines.append("\nChegada ao destino: Não determinada.")
    summary = result.summary
    color = {diag.STATUS_OK: 32, diag.STATUS_WARNING: 33, diag.STATUS_ERROR: 31}.get(result.status)
    if trace and result.status == diag.STATUS_OK:
        color = None
    try:
        if color and sys.stdout is not None and sys.stdout.isatty():
            summary = f"\033[{color}m{summary}\033[0m"
        lines.extend((f"Resultado geral: {summary}", ""))
        if _write_progress(sys.stdout, "\n".join(lines)):
            return
    except (OSError, ValueError):
        pass
    _notice("Não foi possível exibir o resumo completo do diagnóstico.", prefer_stderr=True)


def _network_test(trace=False):
    header("Teste de Traceroute" if trace else "Teste de Ping")
    if trace:
        if not has_cmd("traceroute") and not has_cmd("tracepath"):
            warn("Nenhuma ferramenta de traceroute encontrada (traceroute/tracepath).")
            if not ensure_cmd("traceroute", "executar o teste de traceroute"):
                warn("Sem instalar uma ferramenta de traceroute não é possível executar o teste.")
                return
    elif not ensure_cmd("ping", "executar o teste de ping"):
        warn("Sem 'ping' não é possível realizar o teste.")
        return
    host, input_error = _parse_host(ask("Digite o host para traceroute: " if trace else "Digite o host para testar: "))
    if input_error:
        err(input_error)
        return
    families = {"1": (4,), "2": (6,), "3": (4, 6)}[choose_protocol(host)]
    cancellation = ex.Cancellation()

    def runner(args):
        family = args[1][1:]
        if trace:
            text = f">>> Rastreando rota IPv{family} até {host}..."
        else:
            text = f">>> Testando conectividade IPv{family} com {host}..."
        # O handler cooperativo registra o sinal sem interromper escritas bloqueantes.
        _try_progress(sys.stdout, text + "\n")
        return run_command(args, cancellation=cancellation)

    with _cancellation_scope(cancellation):
        if trace:
            result = diag.run_trace(host, families, runner, has_cmd, cancellation=cancellation)
        else:
            result = diag.run_ping(host, families, runner, cancellation=cancellation)
        _show_battery(result, trace)
        if cancellation.reason is not None or result.outcome == diag.CANCELLED:
            raise KeyboardInterrupt


def teste_ping():
    _network_test()


def teste_traceroute():
    _network_test(trace=True)


def read_file(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _cpu_model(text):
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() in ("Model name", "Nome do modelo", "model name"):
            return value.strip()
    return ""


def info_sistema():
    header("Informações do Sistema")
    print(">>> Informações de Hardware")
    cpu = _cpu_model(_complete_stdout(run_command(["lscpu"], capture=True))) if has_cmd("lscpu") else ""
    cpu = cpu or _cpu_model(read_file("/proc/cpuinfo"))
    print(f"CPU: {cpu or 'Não foi possível detectar'}\n\nMemória RAM:", flush=True)
    if has_cmd("free"):
        if not _command_ok(run_command(["free", "-h"])):
            warn("'free' falhou")
    else:
        warn("'free' não encontrado")
    print("\nDisco rígido:", flush=True)
    if has_cmd("df"):
        result = run_command(["df", "-h", "--total"], capture=True)
        if diag.execution_problem(result):
            warn("Uso de disco indisponível.")
        elif result.returncode:
            warn("'df --total' não disponível; mostrando visão padrão:")
            if not _command_ok(run_command(["df", "-h"])):
                warn("'df' falhou")
        else:
            lines = _complete_stdout(result).splitlines()
            if lines:
                print(lines[-1])
            else:
                warn("Uso de disco indisponível.")
    else:
        warn("'df' não encontrado")


def info_rede():
    header("Informações de Rede")
    if not ensure_cmd("ip", "exibir informações de rede"):
        warn("Sem o comando 'ip' não é possível listar endereços e rotas.")
        return
    print(">>> Endereços e gateways configurados")
    for family in (4, 6):
        print(f"Endereços IPv{family}:")
        result = run_command(["ip", "-o", f"-{family}", "addr", "show"], capture=True)
        if not _command_ok(result) or getattr(result, "stdout_truncated", False):
            warn(f"Falha ao listar endereços IPv{family}.")
        for line in _complete_stdout(result).splitlines():
            fields = line.split()
            if len(fields) >= 4:
                print(f"{fields[1]}: {fields[3]}")
    for family in (4, 6):
        result = run_command(["ip", f"-{family}", "route", "show", "default"], capture=True, quiet_error=True)
        gateway = "N/D"
        for line in _complete_stdout(result).splitlines():
            fields = line.split()
            if "via" in fields and fields.index("via") + 1 < len(fields):
                gateway = fields[fields.index("via") + 1]
                break
        print(f"Gateway IPv{family}: {gateway}")
    print("\nDNS configurado:", flush=True)
    if has_cmd("resolvectl"):
        if not _command_ok(run_command(["resolvectl", "dns"])):
            warn("'resolvectl dns' falhou")
    else:
        content = read_file("/etc/resolv.conf")
        if not content:
            warn("Não foi possível determinar DNS")
        for line in content.splitlines():
            if line.startswith("nameserver") and len(line.split()) >= 2:
                print(line.split()[1])


def main():
    actions = {"1": teste_ping, "2": teste_traceroute, "3": info_sistema, "4": info_rede}
    while True:
        if sys.stdout.isatty() and has_cmd("clear"):
            run_command(["clear"])
        print(f"======================================\n   SUPORTE LINUX - Ferramenta v{VERSION}\n"
              "======================================\nEscolha uma opção:\n1) Teste de Ping\n"
              "2) Teste de Traceroute\n3) Informações do Sistema\n4) Informações de Rede\n"
              "0) Sair (atalho: q)\n--------------------------------------")
        option = ask("Opção: ")
        if option in ("0", "q", "Q"):
            print("Saindo...")
            return 0
        if option in actions:
            actions[option]()
        else:
            err("Opção inválida!")
        ask("\nPressione ENTER para voltar ao menu...")


def _interrupt(signum, frame):
    if _active_cancellation is None:
        raise KeyboardInterrupt
    _active_cancellation.cancel(signal.Signals(signum).name)


def cli():
    # Instalar/restaurar sinais só na execução; importar não muda o chamador.
    previous = {sig: signal.signal(sig, _interrupt) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        return main()
    except EOFError:
        print("\nSaindo: fim da entrada.")
        return 0
    except KeyboardInterrupt:
        _notice("Interrompido")
        return 130
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(cli())
