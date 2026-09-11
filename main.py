#!/usr/bin/env python3
import sys
import io
import threading
import subprocess
import customtkinter as ctk

from src import NetworkDiagnostician, PackageManager, SystemInfo

VERSION = "0.3.0"

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class TextRedirector(io.TextIOBase):
    """Redireciona qualquer saída de stdout/stderr para o widget de texto do CustomTkinter."""
    def __init__(self, textbox):
        super().__init__()
        self.textbox = textbox

    def write(self, string):
        if string:
            self.textbox.after(0, self._append, string)
        return len(string)

    def _append(self, string):
        self.textbox.insert("end", string)
        self.textbox.see("end")

    def flush(self):
        pass


class GUIHandler:
    """Implementa a interface de saída para as classes do backend."""
    def __init__(self, textbox):
        self.textbox = textbox

    def ok(self, text: str):
        print(f"[OK] {text}")

    def warn(self, text: str):
        print(f"[!] {text}")

    def err(self, text: str):
        print(f"[X] {text}")

    def header(self, text: str):
        print(f"\n========================================\n  {text}\n========================================")

    def ask(self, prompt: str) -> str:
        return "s"


class DiagnosticApp(ctk.CTk):
    def __init__(self, version: str):
        super().__init__()

        self.version = version
        self.title(f"Suporte Linux - Diagnóstico v{self.version}")
        self.geometry("850x600")
        self.minsize(780, 520)

        self._build_ui()
        self._setup_redirector()
        self._init_backend()

    def _setup_redirector(self):
        # Captura automaticamente tudo que for impresso no stdout/stderr do Python
        self.redirector = TextRedirector(self.log_textbox)
        sys.stdout = self.redirector
        sys.stderr = self.redirector

    def _init_backend(self):
        self.gui_handler = GUIHandler(self.log_textbox)
        self.pkg_mgr = PackageManager(ui_handler=self.gui_handler)
        self.sys_info = SystemInfo(pkg_mgr=self.pkg_mgr, ui_handler=self.gui_handler)
        self.net_diag = NetworkDiagnostician(pkg_mgr=self.pkg_mgr, ui_handler=self.gui_handler)

    def _build_ui(self):
        # Grid Principal
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header Superior
        header_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="#1E1E2E")
        header_frame.grid(row=0, column=0, columnspan=2, padx=15, pady=(15, 10), sticky="ew")

        lbl_title = ctk.CTkLabel(
            header_frame,
            text="SUPORTE LINUX",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#89B4FA"
        )
        lbl_title.pack(side="left", padx=20, pady=12)

        lbl_subtitle = ctk.CTkLabel(
            header_frame,
            text="Central de Diagnóstico de Redes e Sistema",
            font=ctk.CTkFont(size=12, slant="italic"),
            text_color="#A6ADC8"
        )
        lbl_subtitle.pack(side="left", padx=5, pady=12)

        btn_about = ctk.CTkButton(
            header_frame,
            text="Sobre",
            width=90,
            fg_color="#313244",
            hover_color="#45475A",
            text_color="#CDD6F4",
            command=self.show_about_dialog
        )
        btn_about.pack(side="right", padx=15, pady=12)

        # Painel Lateral de Ferramentas
        sidebar_frame = ctk.CTkFrame(self, corner_radius=10)
        sidebar_frame.grid(row=1, column=0, padx=(15, 5), pady=(0, 15), sticky="nsew")

        lbl_tools = ctk.CTkLabel(
            sidebar_frame,
            text="Ferramentas",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        lbl_tools.pack(padx=15, pady=(15, 10))

        # Campo Host/IP
        lbl_host = ctk.CTkLabel(sidebar_frame, text="Host / IP de Destino:", font=ctk.CTkFont(size=11))
        lbl_host.pack(anchor="w", padx=15, pady=(5, 2))

        self.entry_host = ctk.CTkEntry(
            sidebar_frame,
            placeholder_text="ex: google.com ou 1.1.1.1",
            width=190
        )
        self.entry_host.pack(padx=15, pady=(0, 15))

        # Botões do Painel Lateral
        btn_ping = ctk.CTkButton(
            sidebar_frame,
            text="Teste de Ping",
            fg_color="#89B4FA",
            text_color="#11111B",
            hover_color="#B4BEFE",
            command=self.run_ping
        )
        btn_ping.pack(padx=15, pady=6, fill="x")

        btn_trace = ctk.CTkButton(
            sidebar_frame,
            text="Teste de Traceroute",
            fg_color="#89B4FA",
            text_color="#11111B",
            hover_color="#B4BEFE",
            command=self.run_traceroute
        )
        btn_trace.pack(padx=15, pady=6, fill="x")

        # Divisor
        divider = ctk.CTkFrame(sidebar_frame, height=2, fg_color="#313244")
        divider.pack(fill="x", padx=15, pady=10)

        btn_sys = ctk.CTkButton(
            sidebar_frame,
            text="Info do Sistema",
            fg_color="#313244",
            hover_color="#45475A",
            command=self.run_sys_info
        )
        btn_sys.pack(padx=15, pady=6, fill="x")

        btn_net = ctk.CTkButton(
            sidebar_frame,
            text="Info de Rede",
            fg_color="#313244",
            hover_color="#45475A",
            command=self.run_net_info
        )
        btn_net.pack(padx=15, pady=6, fill="x")

        btn_clear = ctk.CTkButton(
            sidebar_frame,
            text="Limpar Terminal",
            fg_color="transparent",
            border_width=1,
            border_color="#F38BA8",
            text_color="#F38BA8",
            hover_color="#313244",
            command=self.clear_log
        )
        btn_clear.pack(padx=15, pady=(15, 10), fill="x", side="bottom")

        # Console de Saída / Terminal
        console_frame = ctk.CTkFrame(self, corner_radius=10)
        console_frame.grid(row=1, column=1, padx=(5, 15), pady=(0, 15), sticky="nsew")

        console_frame.grid_rowconfigure(1, weight=1)
        console_frame.grid_columnconfigure(0, weight=1)

        lbl_console = ctk.CTkLabel(
            console_frame,
            text="Terminal de Saída",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#A6ADC8"
        )
        lbl_console.grid(row=0, column=0, padx=15, pady=(10, 5), sticky="w")

        self.log_textbox = ctk.CTkTextbox(
            console_frame,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="#11111B",
            text_color="#CDD6F4"
        )
        self.log_textbox.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")

    def clear_log(self):
        self.log_textbox.delete("1.0", "end")

    def _run_cmd(self, cmd: list):
        """Executa comandos externos do sistema no terminal enviando a saída para o stdout."""
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            for line in iter(process.stdout.readline, ''):
                sys.stdout.write(line)
            process.stdout.close()
            process.wait()
            return process.returncode
        except Exception as e:
            print(f"Erro ao executar o comando: {e}")
            return 1

    def _get_host_input(self) -> str:
        return self.entry_host.get().strip()

    def run_ping(self):
        host_raw = self._get_host_input()
        if not host_raw:
            self.gui_handler.err("Informe um IP ou Domínio no campo Host.")
            return

        host = self.net_diag.extrair_host(host_raw)
        if not host:
            self.gui_handler.err("Entrada inválida. Digite apenas domínio ou IP.")
            return

        def task():
            if not self.pkg_mgr.ensure_cmd("ping", "executar o teste de ping"):
                return

            self.gui_handler.header(f"Teste de Ping -> {host}")
            protocol_choice = self.net_diag.choose_protocol(host)
            families = (4, 6) if protocol_choice == "3" else ((4,) if protocol_choice == "1" else (6,))

            for family in families:
                print(f"\n>>> Testando conectividade IPv{family} com {host}...\n")
                code = self._run_cmd(["ping", f"-{family}", "-c", "4", host])
                if code != 0:
                    self.gui_handler.warn(f"Falha no ping IPv{family} para {host}")

        threading.Thread(target=task, daemon=True).start()

    def run_traceroute(self):
        host_raw = self._get_host_input()
        if not host_raw:
            self.gui_handler.err("Informe um IP ou Domínio no campo Host.")
            return

        host = self.net_diag.extrair_host(host_raw)
        if not host:
            self.gui_handler.err("Entrada inválida. Digite apenas domínio ou IP.")
            return

        def task():
            cmd_name = "traceroute" if self.pkg_mgr.has_cmd("traceroute") else ("tracepath" if self.pkg_mgr.has_cmd("tracepath") else None)
            if not cmd_name:
                if not self.pkg_mgr.ensure_cmd("traceroute", "executar o teste de traceroute"):
                    return
                cmd_name = "traceroute"

            self.gui_handler.header(f"Teste de Traceroute -> {host}")
            protocol_choice = self.net_diag.choose_protocol(host)
            families = (4, 6) if protocol_choice == "3" else ((4,) if protocol_choice == "1" else (6,))

            for family in families:
                print(f"\n>>> Rastreando rota IPv{family} até {host}...\n")
                flag = f"-{family}" if cmd_name == "traceroute" else (f"-{family}" if family == 4 else "-6")
                code = self._run_cmd([cmd_name, flag, host])
                if code != 0:
                    self.gui_handler.warn(f"Falha ao executar traceroute IPv{family} para {host}")

        threading.Thread(target=task, daemon=True).start()


    def run_sys_info(self):
        threading.Thread(target=self.sys_info.info_sistema, daemon=True).start()

    def run_net_info(self):
        threading.Thread(target=self.net_diag.info_rede, daemon=True).start()

    def show_about_dialog(self):
        about_window = ctk.CTkToplevel(self)
        about_window.title("Sobre o Software")
        about_window.geometry("400x290")
        about_window.resizable(False, False)
        about_window.grab_set()

        lbl_title = ctk.CTkLabel(
            about_window,
            text="SUPORTE LINUX",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#89B4FA"
        )
        lbl_title.pack(pady=(20, 2))

        lbl_version = ctk.CTkLabel(
            about_window,
            text=f"Versão {self.version}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#A6ADC8"
        )
        lbl_version.pack(pady=(0, 10))

        info_text = (
            "Ferramenta de Diagnóstico de Sistema e Rede\n\n"
            "Autores: Paulo Rocha, Juan Bindez\n"
            "Licença: MIT"
        )

        lbl_info = ctk.CTkLabel(
            about_window,
            text=info_text,
            justify="center",
            font=ctk.CTkFont(size=12)
        )
        lbl_info.pack(pady=10)

        lbl_copyright = ctk.CTkLabel(
            about_window,
            text="© 2026 - SUPORTE LINUX",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#A6ADC8"
        )
        lbl_copyright.pack(pady=(5, 10))

        btn_close = ctk.CTkButton(
            about_window,
            text="Fechar",
            width=100,
            fg_color="#313244",
            hover_color="#45475A",
            command=about_window.destroy
        )
        btn_close.pack(pady=(0, 15))


def main():
    app = DiagnosticApp(version=VERSION)
    app.mainloop()


if __name__ == "__main__":
    sys.exit(main())