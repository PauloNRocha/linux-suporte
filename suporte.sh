#!/usr/bin/env bash
# SUPORTE LINUX - Launcher da aplicação Python
# Autor: Paulo Rocha | Desenvolvimento: ChatGPT (OpenAI) / Codex | Licença: MIT

# Compatibilidade da biblioteca Bash v0.2.8, sem modificar opções ou traps.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
  # shellcheck source=legacy/suporte-v0.2.8.sh
  # A substituição isola a variável e resolve também links relativos/encadeados.
  source "$(
    suporte_path=$(readlink -e -- "${BASH_SOURCE[0]}") &&
      printf '%s/legacy/suporte-v0.2.8.sh' "${suporte_path%/*}"
  )"
  return
fi

if ! command -v python3 >/dev/null 2>&1; then
  printf '[X] Python 3 não encontrado. Instale python3 pelo gerenciador da sua distribuição.\n' >&2
  exit 127
fi
exec python3 "$(
  suporte_path=$(readlink -e -- "${BASH_SOURCE[0]}") &&
    printf '%s/suporte.py' "${suporte_path%/*}"
)" "$@"
