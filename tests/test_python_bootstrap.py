"""Exercita Bash, pseudoterminal e executáveis simulados, sem instalar pacotes reais."""

import errno
import os
from pathlib import Path
import pty
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
    source "$1"
    bootstrap_system_command() {
        [[ -x "$SIM_BIN/$1" ]] && printf '%s\n' "$SIM_BIN/$1"
    }
    bootstrap_os_release() { printf '%s\n' "$SIM_RELEASE"; }
    bootstrap_launch "$2" "$3" "${@:4}"
'''
LOG_CALL = r'''
    printf '%s\0' "$0" "$@" >> "$SIM_CALLS"
    printf '\n' >> "$SIM_CALLS"
'''
APT_ARGS = ("-o", "APT::Get::Assume-Yes=false", "--no-remove", "install", "python3")
DNF_ARGS = ("--setopt=assumeyes=False", "--setopt=obsoletes=False", "install", "python3")


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bootstrap teste ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.release = self.base / "os-release"
        self.calls = self.base / "calls"
        self.arguments = self.base / "application-args"
        self.pid = self.base / "application-pid"
        self.env = {"PATH": str(self.bin), "SIM_BIN": str(self.bin), "SIM_RELEASE": str(self.release),
                    "SIM_CALLS": str(self.calls), "SIM_ARGS": str(self.arguments), "SIM_PID": str(self.pid),
                    "SIM_PYTHON": str(self.base / "python-source"), "LANG": "C.UTF-8"}
        self.executable("uname", "[[ $1 == -s ]] || exit 2\nprintf '%s\\n' Linux\n")
        self.distro("ubuntu", "24.04")

    def distro(self, name, version):
        self.release.write_text(f'ID={name}\nVERSION_ID="{version}"\n')

    def executable(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body)
        path.chmod(0o755)
        return path

    def python(self, name="python3", version="3.9.0"):
        return self.executable(name, rf'''
            if [[ $1 == -E ]]; then
                [[ $# == 5 && $2 == -s && $3 == -S && $4 == -c && $5 == *sys.version_info* ]] || exit 9
                printf '%s\n' '{version}'
                exit 0
            fi
            printf '%s\0' "$@" > "$SIM_ARGS"
            printf '%s\n' "$BASHPID" > "$SIM_PID"
        ''')

    def manager(self, name="apt-get", version=None, code=0):
        if version:
            self.python("python-for-install", version).rename(self.env["SIM_PYTHON"])
        install = '/bin/cp -- "$SIM_PYTHON" "$SIM_BIN/python3"\n' if version else ""
        self.executable(name, LOG_CALL + install + f"exit {code}\n")

    def sudo(self, denied=False):
        status = 1 if denied else 0
        self.executable("sudo", LOG_CALL + rf'''
            if [[ $1 == -l ]]; then exit {status}; fi
            [[ $1 == -- ]] || exit 9
            shift
            exec "$@"
        ''')

    def command(self, uid, *args):
        return ["/bin/bash", "-c", HARNESS, "bootstrap-test", str(ROOT / "python-bootstrap.sh"),
                str(uid), str(ROOT / "suporte.py"), *args]

    def noninteractive(self, uid=1000, answer=""):
        return subprocess.run(self.command(uid), env=self.env, input=answer, capture_output=True,
                              text=True, timeout=10, start_new_session=True)

    def terminal(self, *answers, uid=1000):
        """Envia as respostas após a exibição dos prompts no TTY controlador."""
        master, slave = pty.openpty()
        setup = ("import fcntl, os, sys, termios; "
                 "fcntl.ioctl(0, termios.TIOCSCTTY, 0); os.execv(sys.argv[1], sys.argv[1:])")
        try:
            process = subprocess.Popen([sys.executable, "-c", setup, *self.command(uid)],
                                       stdin=slave, stdout=slave, stderr=slave,
                                       start_new_session=True, env=self.env)
        except BaseException:
            os.close(master)
            raise
        finally:
            os.close(slave)
        output = bytearray()
        sent = 0
        deadline = time.monotonic() + 10
        prompts = (b"Escolha uma", b"Deseja continuar?")
        try:
            while time.monotonic() < deadline:
                if not select.select([master], [], [], 0.1)[0]:
                    if process.poll() is not None:
                        break
                    continue
                try:
                    data = os.read(master, 4096)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        break
                    raise
                if not data:
                    break
                output.extend(data)
                if sent < len(answers) and prompts[sent] in output:
                    os.write(master, answers[sent])
                    sent += 1
            code = process.wait(timeout=1)
            return code, output.decode(errors="replace")
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            os.close(master)

    def transactions(self):
        if not self.calls.exists():
            return []
        return [tuple(part.decode() for part in line.split(b"\0")[:-1])
                for line in self.calls.read_bytes().splitlines()]

    def test_launcher_missing_python_unattended_ignores_redirected_consent(self):
        self.manager()
        self.sudo()
        result = self.noninteractive(answer="1\ns\n")
        self.assertEqual(result.returncode, 127)
        self.assertIn("Python 3 não encontrado", result.stderr)
        self.assertIn("Terminal: indisponível", result.stderr)
        self.assertNotIn("Escolha", result.stdout)
        self.assertEqual(self.transactions(), [])

    def test_controlling_tty_does_not_override_redirected_stdin(self):
        self.manager()
        self.sudo()
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        setup = ("import fcntl, os, sys, termios; "
                 "fcntl.ioctl(int(sys.argv[1]), termios.TIOCSCTTY, 0); os.execv(sys.argv[2], sys.argv[2:])")
        try:
            result = subprocess.run([sys.executable, "-c", setup, str(slave), *self.command(1000)],
                                    pass_fds=(slave,), env=self.env, input="1\ns\n", text=True,
                                    stdout=slave, stderr=slave, start_new_session=True, timeout=5)
        finally:
            os.close(slave)
        output = os.read(master, 4096).decode()
        self.assertEqual(result.returncode, 127, output)
        self.assertNotIn("Escolha uma", output)
        self.assertEqual(self.transactions(), [])

    def test_system_lookup_ignores_executables_only_in_user_path(self):
        self.executable("bootstrap-test-only-on-path", LOG_CALL)
        result = subprocess.run(["/bin/bash", "-c", 'source "$1"; bootstrap_system_command "$2"', "_",
                                 str(ROOT / "python-bootstrap.sh"), "bootstrap-test-only-on-path"],
                                env=self.env, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.transactions(), [])

    def test_python_compatible_transfers_pid_and_arguments(self):
        self.python()
        args = ("com espaços", "", "--opção", "*", "dois\nnomes")
        with subprocess.Popen(self.command(1000, *args), env=self.env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                stdout, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
                raise
            self.assertEqual(process.returncode, 0, stderr)
            self.assertEqual(int(self.pid.read_text()), process.pid)
        self.assertEqual(stdout, b"")
        self.assertEqual(stderr, b"")
        self.assertEqual(self.arguments.read_bytes().split(b"\0")[:-1],
                         [str(ROOT / "suporte.py").encode(), *(arg.encode() for arg in args)])

    def test_versioned_python_replaces_incompatible_candidate_for_this_run(self):
        self.python(version="3.8.20")
        self.python(name="python3.11", version="3.11.18")
        result = self.noninteractive()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertTrue(self.arguments.exists())

    def test_incompatible_versions_are_reported_without_install_menu(self):
        self.manager()
        self.sudo()
        for version in ("3.8.20", "2.7.18", "4.0.0"):
            with self.subTest(version=version):
                self.python(version=version)
                code, output = self.terminal()
                self.assertEqual(code, 126, output)
                self.assertIn(f"Python {version} encontrado", output)
                self.assertIn("Python 3.9", output)
                self.assertNotIn("Escolha uma", output)
        self.assertEqual(self.transactions(), [])

    def test_python_execution_failure_or_unrecognized_response(self):
        for script in ("exit 42\n", "printf 'Python 3.12\n'\n"):
            with self.subTest(script=script):
                self.executable("python3", script)
                result = self.noninteractive()
                self.assertEqual(result.returncode, 126)
                self.assertIn("falha ao executar a verificação", result.stderr)
                self.assertFalse(self.arguments.exists())

    def test_timed_out_python_probe_does_not_offer_installation(self):
        self.python()
        self.manager()
        self.sudo()
        self.executable("timeout", LOG_CALL + 'exit 124\n')
        code, output = self.terminal()
        self.assertEqual(code, 126, output)
        self.assertIn("falha ao executar a verificação", output)
        self.assertNotIn("Escolha uma", output)
        (probe,) = self.transactions()
        self.assertEqual(probe[:8], (str(self.bin / "timeout"), "--foreground", "--kill-after=1s", "5s",
                                    str(self.bin / "python3"), "-E", "-s", "-S"))
        self.assertFalse(self.arguments.exists())

    def test_authorized_installation_as_root(self):
        self.manager(version="3.12.3")
        self.sudo()
        code, output = self.terminal(b"1\n", b"SIM\n", uid=0)
        self.assertEqual(code, 0, output)
        self.assertIn("Privilégio: root", output)
        self.assertIn("dependências adicionais", output)
        self.assertEqual(self.transactions(), [(str(self.bin / "apt-get"), *APT_ARGS)])
        self.assertTrue(self.arguments.exists())

    def test_authorized_installation_validates_sudo_and_uses_same_arguments(self):
        self.manager(version="3.12.3")
        self.sudo()
        code, output = self.terminal(b"1\n", b"s\n")
        self.assertEqual(code, 0, output)
        args = (str(self.bin / "apt-get"), *APT_ARGS)
        sudo = str(self.bin / "sudo")
        self.assertEqual(self.transactions(), [(sudo, "-l", "--", *args), (sudo, "--", *args), args])

    def test_supported_manager_alternatives_use_expected_commands(self):
        self.sudo()
        for distro, version, manager, args in (("debian", "13", "apt", APT_ARGS),
                ("fedora", "45", "dnf", DNF_ARGS), ("rhel", "9.6", "yum", DNF_ARGS),
                ("rhel", "10.1", "dnf", DNF_ARGS)):
            with self.subTest(manager=manager, distro=distro, version=version):
                self.distro(distro, version)
                self.manager(manager, version="3.9.1")
                code, output = self.terminal(b"1\n", b"s\n")
                self.assertEqual(code, 0, output)
                self.assertEqual(self.transactions()[-1], (str(self.bin / manager), *args))
                (self.bin / "python3").unlink()
                (self.bin / manager).unlink()

    def test_refusal_default_and_manual_option_do_not_call_manager(self):
        self.manager()
        self.sudo()
        for answers in ((b"1\n", b"\n"), (b"1\n", b"n\n"), (b"2\n",), (b"0\n",)):
            with self.subTest(answers=answers):
                code, output = self.terminal(*answers)
                self.assertEqual(code, 127, output)
                self.assertNotIn("Execução concluída", output)
        self.assertEqual(self.transactions(), [])

    def test_non_root_without_sudo_only_gets_manual_instructions(self):
        self.manager()
        code, output = self.terminal()
        self.assertEqual(code, 127, output)
        self.assertIn("Sudo: indisponível", output)
        self.assertNotIn("Escolha uma", output)
        self.assertEqual(self.transactions(), [])

    def test_sudo_denial_does_not_execute_manager(self):
        self.manager()
        self.sudo(denied=True)
        code, output = self.terminal(b"1\n", b"s\n")
        self.assertEqual(code, 1, output)
        self.assertIn("não confirmou permissão", output)
        self.assertEqual(len(self.transactions()), 1)
        self.assertEqual(self.transactions()[0][1:3], ("-l", "--"))

    def test_manager_failure_and_interruption(self):
        for status, expected, message in ((100, 1, "código 100"), (130, 130, "interrompida")):
            with self.subTest(status=status):
                self.manager(code=status)
                code, output = self.terminal(b"1\n", b"s\n", uid=0)
                self.assertEqual(code, expected, output)
                self.assertIn(message, output)
                self.assertFalse(self.arguments.exists())

    def test_success_without_new_interpreter_does_not_repeat_install(self):
        self.manager()
        code, output = self.terminal(b"1\n", b"s\n", uid=0)
        self.assertEqual(code, 127, output)
        self.assertIn("nenhum Python compatível ficou disponível", output)
        self.assertEqual(len(self.transactions()), 1)

    def test_install_returns_success_but_python_is_incompatible(self):
        self.manager(version="3.8.20")
        code, output = self.terminal(b"1\n", b"s\n", uid=0)
        self.assertEqual(code, 126, output)
        self.assertIn("Python 3.8.20 encontrado", output)
        self.assertEqual(len(self.transactions()), 1)
        self.assertFalse(self.arguments.exists())

    def test_unknown_distribution_or_unvalidated_version_is_manual(self):
        self.manager()
        for distro, version in (("outra", "24.04"), ("ubuntu", "20.04"), ("ubuntu", "")):
            with self.subTest(distro=distro, version=version):
                self.distro(distro, version)
                code, output = self.terminal(uid=0)
                self.assertEqual(code, 127, output)
                self.assertNotIn("Escolha uma", output)
        self.assertEqual(self.transactions(), [])

    def test_unknown_manager_or_arch_is_manual(self):
        self.manager("pacman")
        code, output = self.terminal(uid=0)
        self.assertEqual(code, 127, output)
        self.assertIn("Gerenciador: indisponível", output)
        self.distro("arch", "")
        code, output = self.terminal(uid=0)
        self.assertEqual(code, 127, output)
        self.assertIn("pacote python pelo Pacman", output)
        self.assertNotIn("Escolha uma", output)
        self.assertEqual(self.transactions(), [])

    def test_os_release_is_read_as_data_without_running_shell(self):
        self.manager()
        marker = self.base / "executado"
        self.release.write_text(f'ID=ubuntu\nVERSION_ID="$(/usr/bin/touch \'{marker}\')24.04"\n')
        code, output = self.terminal(uid=0)
        self.assertEqual(code, 127, output)
        self.assertFalse(marker.exists())
        self.assertEqual(self.transactions(), [])

    def test_os_release_precedence_and_vendor_fallback(self):
        local, vendor = self.base / "etc-release", self.base / "vendor-release"
        vendor.write_text("ID=debian\n")
        command = ["/bin/bash", "-c", 'source "$1"; bootstrap_os_release "$2" "$3"', "_",
                   str(ROOT / "python-bootstrap.sh"), str(local), str(vendor)]
        self.assertEqual(subprocess.check_output(command, text=True, timeout=5).strip(), str(vendor))
        local.write_text("ID=ubuntu\n")
        self.assertEqual(subprocess.check_output(command, text=True, timeout=5).strip(), str(local))

    def test_eof_and_tty_ctrl_c_do_not_install(self):
        self.manager()
        for action, expected in ((b"\x04", 127), (b"\x03", 130)):
            with self.subTest(action=action):
                code, output = self.terminal(action, uid=0)
                self.assertEqual(code, expected, output)
                self.assertIn("Escolha uma", output)
        self.assertEqual(self.transactions(), [])

    def test_launcher_validates_companions_before_probing_python(self):
        app = self.base / "incomplete"
        app.mkdir()
        shutil.copyfile(ROOT / "suporte.sh", app / "suporte.sh")
        self.executable("python3", LOG_CALL)
        result = subprocess.run(["/bin/bash", str(app / "suporte.sh")], env=self.env,
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 126)
        self.assertIn("Arquivo necessário indisponível", result.stderr)
        self.assertEqual(self.transactions(), [])

    def test_sourcing_launcher_uses_legacy_without_bootstrap_or_python(self):
        app = self.base / "legacy-only"
        (app / "legacy").mkdir(parents=True)
        shutil.copyfile(ROOT / "suporte.sh", app / "suporte.sh")
        shutil.copyfile(ROOT / "legacy/suporte-v0.2.8.sh", app / "legacy/suporte-v0.2.8.sh")
        self.executable("python3", LOG_CALL)
        env = {**self.env, "PATH": f"{self.bin}:/usr/bin:/bin"}
        result = subprocess.run(["/bin/bash", "-c", 'source "$1" && printf "%s" "$VERSION"', "_",
                                 str(app / "suporte.sh")], env=env, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "0.2.8")
        self.assertEqual(self.transactions(), [])
