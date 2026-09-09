#!/usr/bin/env bash
# SUPORTE LINUX - Launcher v0.3.0
# Autor: Paulo Rocha | Desenvolvimento: ChatGPT (OpenAI) / Codex | Licença: MIT

# Compatibilidade da biblioteca Bash v0.2.8, sem modificar opções ou traps.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
  # shellcheck source=legacy/suporte-v0.2.8.sh
  source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/legacy/suporte-v0.2.8.sh"
  return
fi

if ! command -v python3 >/dev/null 2>&1; then
  printf '[X] Python 3 não encontrado. Instale python3 pelo gerenciador da sua distribuição.\n' >&2
  exit 127
fi
exec python3 "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/suporte.py" "$@"
