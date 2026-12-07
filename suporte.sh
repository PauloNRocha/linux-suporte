#!/bin/bash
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

if ! suporte_path=$(PATH=/usr/bin:/bin command readlink -e -- "${BASH_SOURCE[0]}"); then
  printf '[X] Não foi possível localizar os arquivos do Suporte Linux.\n' >&2
  exit 126
fi
suporte_dir=${suporte_path%/*}
for arquivo in python-bootstrap.sh suporte.py diagnostics.py executor.py ping_metrics.py; do
  if [[ ! -f "$suporte_dir/$arquivo" || ! -r "$suporte_dir/$arquivo" ]]; then
    printf '[X] Arquivo necessário indisponível: %s. Obtenha uma cópia completa do projeto.\n' "$arquivo" >&2
    exit 126
  fi
done

# shellcheck source=python-bootstrap.sh
source "$suporte_dir/python-bootstrap.sh" || exit 126
bootstrap_launch "$EUID" "$suporte_dir/suporte.py" "$@"
