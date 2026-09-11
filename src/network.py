import ipaddress
import re


class NetworkDiagnostician:
    def __init__(self, pkg_mgr, ui_handler=None):
        self.pkg_mgr = pkg_mgr
        self.ui = ui_handler

    def decimal_ipv4(self, address: str) -> str:
        if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,3}){3}", address):
            raise ValueError("IPv4 inválido")
        return str(ipaddress.IPv4Address(".".join(str(int(x)) for x in address.split("."))))

    def is_ipv4_literal(self, address: str) -> bool:
        try:
            self.decimal_ipv4(address)
            return True
        except ValueError:
            return False

    def is_ipv6_literal(self, address: str) -> bool:
        address, separator, zone = address.partition("%")
        if separator and (not zone or not all(c.isalnum() or c in "_.-" for c in zone)):
            return False
        try:
            if "." in address:
                prefix, colon, tail = address.rpartition(":")
                address = prefix + colon + self.decimal_ipv4(tail)
            ipaddress.IPv6Address(address)
            return True
        except ValueError:
            return False

    def extrair_host(self, entrada: str) -> str:
        host = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", entrada)
        host = "".join(c for c in host if c.isprintable()).strip()
        if "://" in host:
            host = host.split("://", 1)[1]
        host = re.split(r"[/?#]", host, maxsplit=1)[0]
        host = host.rsplit("@", 1)[-1]
        bracketed = re.fullmatch(r"\[([^]]+)\](?::[0-9]+)?", host)
        if bracketed:
            host = bracketed[1]
        elif host.count(":") == 1 and re.fullmatch(r"[0-9]+", host.rsplit(":", 1)[1]):
            host = host.rsplit(":", 1)[0]
        host = host.strip()
        if host.startswith("-"):
            return ""
        return host if any(c.isalnum() for c in host) or self.is_ipv6_literal(host) else ""

    def choose_protocol(self, host: str) -> str:
        for valid, choice, family in ((self.is_ipv4_literal, "1", 4), (self.is_ipv6_literal, "2", 6)):
            if valid(host):
                print(f">>> Endereço IPv{family} detectado; usando IPv{family} automaticamente.")
                return choice
        while True:
            print("Escolha o protocolo:\n1) IPv4\n2) IPv6\n3) Ambos (padrão)")
            choice = (self.ui.ask("Protocolo (1-3) [3]: ") if self.ui else input("Protocolo (1-3) [3]: ")) or "3"
            if choice in ("1", "2", "3"):
                return choice
            if self.ui:
                self.ui.warn("Opção inválida!")

    def run_trace(self, ipver: str, host: str) -> bool:
        for command in ("traceroute", "tracepath"):
            if self.pkg_mgr.has_cmd(command):
                return self.pkg_mgr.run_command([command, ipver, host]).returncode == 0
        if self.ui:
            self.ui.err("Nem 'traceroute' nem 'tracepath' estão instalados.")
        return False

    def network_test(self, trace: bool = False):
        if self.ui:
            self.ui.header("Teste de Traceroute" if trace else "Teste de Ping")
        if trace:
            if not self.pkg_mgr.has_cmd("traceroute") and not self.pkg_mgr.has_cmd("tracepath"):
                if self.ui:
                    self.ui.warn("Nenhuma ferramenta de traceroute encontrada (traceroute/tracepath).")
                if not self.pkg_mgr.ensure_cmd("traceroute", "executar o teste de traceroute"):
                    if self.ui:
                        self.ui.warn("Sem instalar uma ferramenta de traceroute não é possível executar o teste.")
                    return
        elif not self.pkg_mgr.ensure_cmd("ping", "executar o teste de ping"):
            if self.ui:
                self.ui.warn("Sem 'ping' não é possível realizar o teste.")
            return

        prompt = "Digite o host para traceroute: " if trace else "Digite o host para testar: "
        raw_input = self.ui.ask(prompt) if self.ui else input(prompt)
        host = self.extrair_host(raw_input)
        if not host:
            if self.ui:
                self.ui.err("Entrada inválida. Digite apenas domínio ou IP.")
            return

        families = {"1": (4,), "2": (6,), "3": (4, 6)}[self.choose_protocol(host)]
        success = False
        for family in families:
            if trace:
                print(f">>> Rastreando rota IPv{family} até {host}...", flush=True)
                result = self.run_trace(f"-{family}", host)
            else:
                print(f">>> Testando conectividade IPv{family} com {host}...", flush=True)
                result = self.pkg_mgr.run_command(["ping", f"-{family}", "-c", "4", host]).returncode == 0
            if not result and self.ui:
                action = "ao executar traceroute" if trace else "no ping"
                self.ui.warn(f"Falha {action} IPv{family} para {host}")
            success = success or result

        if self.ui:
            if success:
                self.ui.ok("Traceroute concluído." if trace else "Teste de ping concluído com sucesso.")
            else:
                self.ui.warn(
                    "Nenhum traceroute foi bem-sucedido. Verifique o host ou a conectividade."
                    if trace
                    else "Nenhum ping obteve resposta. Verifique o host ou a conectividade."
                )

    def info_rede(self):
        if self.ui:
            self.ui.header("Informações de Rede")
        if not self.pkg_mgr.ensure_cmd("ip", "exibir informações de rede"):
            if self.ui:
                self.ui.warn("Sem o comando 'ip' não é possível listar endereços e rotas.")
            return

        print(">>> Endereços e Gateways")
        for family in (4, 6):
            print(f"Endereços IPv{family}:")
            result = self.pkg_mgr.run_command(["ip", "-o", f"-{family}", "addr", "show"], capture=True)
            if result.returncode and self.ui:
                self.ui.warn(f"Falha ao listar endereços IPv{family}.")
            for line in result.stdout.splitlines():
                fields = line.split()
                if len(fields) >= 4:
                    print(f"{fields[1]}: {fields[3]}")

        for family in (4, 6):
            result = self.pkg_mgr.run_command(
                ["ip", f"-{family}", "route", "show", "default"], capture=True, quiet_error=True
            )
            gateway = "N/D"
            for line in result.stdout.splitlines():
                fields = line.split()
                if "via" in fields and fields.index("via") + 1 < len(fields):
                    gateway = fields[fields.index("via") + 1]
                    break
            print(f"Gateway IPv{family}: {gateway}")

        print("\nDNS:", flush=True)
        if self.pkg_mgr.has_cmd("resolvectl"):
            if self.pkg_mgr.run_command(["resolvectl", "dns"]).returncode and self.ui:
                self.ui.warn("'resolvectl dns' falhou")
        else:
            try:
                content = Path("/etc/resolv.conf").read_text(encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            if not content and self.ui:
                self.ui.warn("Não foi possível determinar DNS")
            for line in content.splitlines():
                if line.startswith("nameserver") and len(line.split()) >= 2:
                    print(line.split()[1])