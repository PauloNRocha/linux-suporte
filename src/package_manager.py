import os
import shutil
import subprocess
import sys


class PackageManager:
    def __init__(self, ui_handler=None):
        self.ui = ui_handler

    def has_cmd(self, command: str) -> bool:
        return shutil.which(command) is not None

    def run_command(self, cmd: list, capture: bool = False, quiet_error: bool = False):
        """Executa comandos do sistema e redireciona a saída para o stdout do Python."""
        try:
            res = subprocess.run(cmd, capture_output=True, text=True)
            
            if not capture:
                if res.stdout:
                    print(res.stdout, end="")
                if res.stderr and not quiet_error:
                    print(res.stderr, end="")
                
            return res
        except Exception as e:
            if self.ui and not quiet_error:
                self.ui.err(f"Erro ao executar {cmd[0]}: {e}")
            return None
        
    def package_for_cmd(self, command: str, pm: str) -> str:
        if pm not in ("apt-get", "apt", "dnf", "yum", "pacman"):
            return ""
        return {
            "ping": "iputils-ping" if pm in ("apt-get", "apt") else "iputils",
            "ip": "iproute" if pm in ("dnf", "yum") else "iproute2",
            "traceroute": "traceroute",
        }.get(command, "")

    def install_pkg(self, package: str) -> bool:
        pm = self.detect_pkg_manager()
        if not pm:
            if self.ui:
                self.ui.err("Nenhum gerenciador de pacotes suportado encontrado (apt, dnf, yum ou pacman).")
            return False

        args = (
            [pm, "-S", "--noconfirm", package]
            if pm == "pacman"
            else [pm, "install", "-y", package]
        )

        if os.geteuid() != 0:
            if not self.has_cmd("sudo"):
                if self.ui:
                    self.ui.err(f"Permissão negada: execute como root ou tenha 'sudo' configurado para instalar '{package}'.")
                return False
            args.insert(0, "sudo")

        print(f">>> Instalando pacote '{package}' via {pm}...", flush=True)
        if self.run_command(args).returncode:
            if self.ui:
                self.ui.err(f"Falha ao instalar '{package}'.")
            return False
        if self.ui:
            self.ui.ok(f"Pacote '{package}' instalado.")
        return True

    def ensure_cmd(self, command: str, purpose: str) -> bool:
        if self.has_cmd(command):
            return True
        if self.ui:
            self.ui.warn(f"Comando '{command}' não encontrado.")
        pm = self.detect_pkg_manager()
        if not pm:
            if self.ui:
                self.ui.err("Nenhum gerenciador de pacotes suportado encontrado (apt, dnf, yum ou pacman).")
            return False
        package = self.package_for_cmd(command, pm)
        if not package:
            if self.ui:
                self.ui.err(f"Não foi possível determinar automaticamente o pacote de '{command}' para '{pm}'.")
                self.ui.warn("Instale o comando manualmente e tente novamente.")
            return False

        prompt_msg = f"Instalar o pacote '{package}' agora? [s/N]: "
        answer = self.ui.ask(prompt_msg) if self.ui else input(prompt_msg)
        if answer.lower() in ("s", "sim"):
            if not self.install_pkg(package):
                return False
            if self.has_cmd(command):
                return True
            if self.ui:
                self.ui.err(f"Mesmo após instalar '{package}', '{command}' não foi encontrado.")
            return False
        if self.ui:
            self.ui.warn(f"Não é possível continuar: {purpose} sem '{command}'.")
        return False