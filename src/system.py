import os
import platform
import subprocess


class SystemInfo:
    def __init__(self, pkg_mgr, ui_handler=None):
        self.pkg_mgr = pkg_mgr
        self.ui = ui_handler

    def info_sistema(self):
        if self.ui:
            self.ui.header("Informações do Sistema")

        # 1. Sistema Operacional e Kernel
        print("\n>>> Sistema Operacional")
        print(f"OS: {platform.system()} {platform.release()}")
        print(f"Arquitetura: {platform.machine()}")
        print(f"Nome do Host: {platform.node()}")
        
        if os.path.exists("/etc/os-release"):
            with open("/etc/os-release") as f:
                for line in f:
                    if line.startswith("PRETTY_NAME="):
                        distro = line.split("=")[1].strip().strip('"')
                        print(f"Distribuição: {distro}")
                        break

        # 2. Tempo de Atividade (Uptime)
        res_uptime = self.pkg_mgr.run_command(["uptime", "-p"], capture=True, quiet_error=True)
        if res_uptime and res_uptime.stdout:
            print(f"Uptime: {res_uptime.stdout.strip()}")

        # 3. Processador (CPU)
        print("\n>>> Processador (CPU)")
        res_cpu = self.pkg_mgr.run_command(["lscpu"], capture=True, quiet_error=True)
        if res_cpu and res_cpu.stdout:
            for line in res_cpu.stdout.splitlines():
                if any(k in line for k in ["Model name:", "CPU(s):", "Thread(s) per core:", "Core(s) per socket:"]):
                    print(line)
        else:
            print(f"Modelo: {platform.processor() or 'Não identificado'}")

        # 4. Memória RAM
        print("\n>>> Memória RAM")
        res_mem = self.pkg_mgr.run_command(["free", "-h"], capture=True, quiet_error=True)
        if res_mem and res_mem.stdout:
            print(res_mem.stdout.strip())

        # 5. Armazenamento (Discos)
        print("\n>>> Armazenamento (Partições Principais)")
        res_df = self.pkg_mgr.run_command(["df", "-h", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs"], capture=True, quiet_error=True)
        if res_df and res_df.stdout:
            print(res_df.stdout.strip())

        # 6. Placa de Vídeo (GPU)
        print("\n>>> Placa de Vídeo (GPU)")
        res_gpu = self.pkg_mgr.run_command(["lspci"], capture=True, quiet_error=True)
        if res_gpu and res_gpu.stdout:
            gpus = [line for line in res_gpu.stdout.splitlines() if "VGA" in line or "3D" in line]
            for gpu in gpus:
                print(gpu)
        else:
            print("Não foi possível identificar a GPU.")