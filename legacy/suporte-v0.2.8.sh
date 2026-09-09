#!/usr/bin/env bash
# ==========================================================
# SUPORTE LINUX - Ferramenta de diagnóstico (v0.2.8)
# Autor: Paulo Rocha
# Desenvolvedor: ChatGPT (OpenAI) - GPT-5.6 Sol
# Licença: MIT
# ==========================================================

VERSION="0.2.8"

# Cores (se saída é um terminal)
if [[ -t 1 ]]; then
  C_GREEN="\033[32m"; C_YELLOW="\033[33m"; C_RED="\033[31m"; C_BLUE="\033[34m"; C_RESET="\033[0m"
else
  C_GREEN=""; C_YELLOW=""; C_RED=""; C_BLUE=""; C_RESET=""
fi

ok()   { echo -e "${C_GREEN}[OK]${C_RESET} $*"; }
warn() { echo -e "${C_YELLOW}[!]${C_RESET} $*"; }
err()  { echo -e "${C_RED}[X]${C_RESET} $*" 1>&2; }
header() { echo -e "\n${C_BLUE}==>${C_RESET} $*"; }

has_cmd() { command -v "$1" >/dev/null 2>&1; }

require_cmd() {
  local missing=()
  for c in "$@"; do
    if ! has_cmd "$c"; then missing+=("$c"); fi
  done
  if ((${#missing[@]})); then
    err "Comandos ausentes: ${missing[*]}"
    err "Instale os pacotes necessários e tente novamente."
    return 127
  fi
}

detect_pkg_manager() {
  if has_cmd apt-get; then echo "apt-get"; return 0; fi
  if has_cmd apt; then echo "apt"; return 0; fi
  if has_cmd dnf; then echo "dnf"; return 0; fi
  if has_cmd yum; then echo "yum"; return 0; fi
  if has_cmd pacman; then echo "pacman"; return 0; fi
  echo ""
}

package_for_cmd() {
  local cmd_name="$1" pm="$2"

  case "$cmd_name:$pm" in
    ping:apt|ping:apt-get)       echo "iputils-ping" ;;
    ping:dnf|ping:yum)           echo "iputils" ;;
    ping:pacman)                 echo "iputils" ;;
    ip:apt|ip:apt-get)           echo "iproute2" ;;
    ip:dnf|ip:yum)               echo "iproute" ;;
    ip:pacman)                   echo "iproute2" ;;
    traceroute:apt|traceroute:apt-get|traceroute:dnf|traceroute:yum|traceroute:pacman)
                                  echo "traceroute" ;;
    *)                           echo "" ;;
  esac
}

install_pkg() {
  local pkg="$1"
  local pm
  pm=$(detect_pkg_manager)

  if [[ -z "$pm" ]]; then
    err "Nenhum gerenciador de pacotes suportado encontrado (apt, dnf, yum ou pacman)."
    err "Instale manualmente o pacote '$pkg' e tente novamente."
    return 1
  fi

  local cmd=()
  case "$pm" in
    apt|apt-get) cmd=("$pm" install -y "$pkg") ;;
    dnf|yum)     cmd=("$pm" install -y "$pkg") ;;
    pacman)      cmd=("pacman" -S --noconfirm "$pkg") ;;
    *) err "Gerenciador $pm não suportado para instalação automática."; return 1 ;;
  esac

  if ((EUID != 0)); then
    if has_cmd sudo; then
      cmd=(sudo "${cmd[@]}")
    else
      err "Permissão negada: execute como root ou tenha 'sudo' configurado para instalar '$pkg'."
      return 1
    fi
  fi

  echo ">>> Instalando pacote '$pkg' via $pm..."
  if ! "${cmd[@]}"; then
    err "Falha ao instalar '$pkg'."
    return 1
  fi

  ok "Pacote '$pkg' instalado."
  return 0
}

ensure_cmd() {
  local cmd_name="$1" purpose="$2"
  if has_cmd "$cmd_name"; then return 0; fi

  warn "Comando '$cmd_name' não encontrado."

  local pm pkg
  pm=$(detect_pkg_manager)
  if [[ -z "$pm" ]]; then
    err "Nenhum gerenciador de pacotes suportado encontrado (apt, dnf, yum ou pacman)."
    warn "Não é possível continuar${purpose:+: $purpose} sem '$cmd_name'."
    return 1
  fi

  pkg=$(package_for_cmd "$cmd_name" "$pm")
  if [[ -z "$pkg" ]]; then
    err "Não foi possível determinar automaticamente o pacote de '$cmd_name' para '$pm'."
    warn "Instale o comando manualmente e tente novamente."
    return 1
  fi

  local resp=""
  ask "Instalar o pacote '$pkg' agora? [s/N]: " resp
  resp="${resp,,}"

  if [[ "$resp" == "s" || "$resp" == "sim" ]]; then
    install_pkg "$pkg" || return 1
    has_cmd "$cmd_name" || { err "Mesmo após instalar '$pkg', '$cmd_name' não foi encontrado."; return 1; }
    return 0
  fi

  warn "Não é possível continuar${purpose:+: $purpose} sem '$cmd_name'."
  return 1
}

# ---------------------------------------------------------
# Funções utilitárias
# ---------------------------------------------------------

ask() {
  local prompt="$1"
  local __var="$2"
  local __input=""
  if [[ -t 0 ]]; then
    printf "%s" "$prompt"
    IFS= read -r __input || true
  elif { : </dev/tty; } 2>/dev/null; then
    printf "%s" "$prompt" > /dev/tty
    IFS= read -r __input < /dev/tty || true
  else
    printf "%s" "$prompt"
    IFS= read -r __input || true
  fi
  printf -v "$__var" "%s" "$__input"
}

extrair_host() {
  local entrada="$1"
  local host
  host=$(printf '%s' "$entrada" | sed $'s/\x1B\\[[0-9;]*[A-Za-z]//g' | tr -cd '[:print:]')

  # Remove espaços nas extremidades.
  host=$(printf '%s' "$host" | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//')

  # Remove esquema (http://, https://, tcp:// etc.).
  if [[ "$host" == *"://"* ]]; then
    host="${host#*://}"
  fi

  # Remove caminho, query e fragmento.
  host="${host%%/*}"
  host="${host%%\?*}"
  host="${host%%#*}"

  # Remove usuário@, caso exista.
  if [[ "$host" == *"@"* ]]; then
    host="${host##*@}"
  fi

  # IPv6 entre colchetes, com ou sem porta: [2001:db8::1]:443
  if [[ "$host" =~ ^\[([^]]+)\](:[0-9]+)?$ ]]; then
    host="${BASH_REMATCH[1]}"
  else
    # host:porta para hostname/IPv4. Não remove porta de IPv6 puro.
    local colons="${host//[^:]}"
    if ((${#colons} == 1)) && [[ "${host##*:}" =~ ^[0-9]+$ ]]; then
      host="${host%:*}"
    fi
  fi

  host=$(printf '%s' "$host" | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//')

  if [[ -n "$host" && "$host" =~ [[:alnum:]] ]]; then
    echo "$host"
  else
    echo ""
  fi
}

is_ipv4_literal() {
  local ip="$1" a b c d extra
  IFS=. read -r a b c d extra <<< "$ip"
  [[ -z "${extra:-}" && -n "${a:-}" && -n "${b:-}" && -n "${c:-}" && -n "${d:-}" ]] || return 1
  local octet
  for octet in "$a" "$b" "$c" "$d"; do
    [[ "$octet" =~ ^[0-9]{1,3}$ ]] || return 1
    ((10#$octet >= 0 && 10#$octet <= 255)) || return 1
  done
}

is_ipv6_literal() {
  local ip="$1" addr="$1" zone="" ipv4_tail=""
  local compressed=0 left="" right="" side token
  local -a parts=()
  local count=0

  [[ "$addr" == *:* ]] || return 1

  # Scope/zone id: permitido uma única vez e somente no final.
  if [[ "$addr" == *%* ]]; then
    zone="${addr#*%}"
    addr="${addr%%\%*}"
    [[ -n "$zone" && "$zone" != *%* && "$zone" =~ ^[[:alnum:]_.-]+$ ]] || return 1
  fi

  # IPv4 embutido é permitido apenas no final e conta como dois hextetos.
  if [[ "$addr" == *.* ]]; then
    ipv4_tail="${addr##*:}"
    is_ipv4_literal "$ipv4_tail" || return 1
    addr="${addr%$ipv4_tail}0:0"
  fi

  # IPv6 admite no máximo uma ocorrência de compressão '::'.
  if [[ "$addr" == *::* ]]; then
    compressed=1
    left="${addr%%::*}"
    right="${addr#*::}"
    [[ "$right" != *::* ]] || return 1
  else
    # Sem '::', dois-pontos isolados no início/fim representam grupo vazio inválido.
    [[ "$addr" != :* && "$addr" != *: ]] || return 1
    left="$addr"
  fi

  for side in "$left" "$right"; do
    [[ -z "$side" ]] && continue
    IFS=: read -r -a parts <<< "$side"
    for token in "${parts[@]}"; do
      [[ -n "$token" && "$token" =~ ^[0-9A-Fa-f]{1,4}$ ]] || return 1
      ((++count))
    done
  done

  if ((compressed)); then
    # '::' precisa representar pelo menos um grupo de 16 bits omitido.
    ((count < 8)) || return 1
  else
    ((count == 8)) || return 1
  fi
}

choose_protocol() {
  local host="$1" __var="$2"
  local selected_proto=""

  if is_ipv4_literal "$host"; then
    echo ">>> Endereço IPv4 detectado; usando IPv4 automaticamente."
    selected_proto=1
  elif is_ipv6_literal "$host"; then
    echo ">>> Endereço IPv6 detectado; usando IPv6 automaticamente."
    selected_proto=2
  else
    while true; do
      echo "Escolha o protocolo:"
      echo "1) IPv4"
      echo "2) IPv6"
      echo "3) Ambos (padrão)"
      ask "Protocolo (1-3) [3]: " selected_proto
      [[ -z "$selected_proto" ]] && selected_proto=3
      case "$selected_proto" in
        1|2|3) break ;;
        *) warn "Opção inválida!" ;;
      esac
    done
  fi

  printf -v "$__var" '%s' "$selected_proto"
}

teste_ping() {
  local entrada
  header "Teste de Ping"

  if ! ensure_cmd ping "executar o teste de ping"; then
    warn "Sem 'ping' não é possível realizar o teste."
    return 0
  fi

  ask "Digite o host para testar: " entrada
  local host
  host=$(extrair_host "$entrada")

  if [[ -z "$host" ]]; then
    err "Entrada inválida. Digite apenas domínio ou IP."
    return 1
  fi

  local proto
  choose_protocol "$host" proto

  local success=0
  case "$proto" in
    1)
      echo ">>> Testando conectividade IPv4 com $host..."
      if ping -4 -c 4 "$host"; then success=1; else warn "Falha no ping IPv4 para $host"; fi
      ;;
    2)
      echo ">>> Testando conectividade IPv6 com $host..."
      if ping -6 -c 4 "$host"; then success=1; else warn "Falha no ping IPv6 para $host"; fi
      ;;
    3)
      echo ">>> Testando conectividade IPv4 com $host..."; if ping -4 -c 4 "$host"; then success=1; else warn "Falha no ping IPv4 para $host"; fi
      echo
      echo ">>> Testando conectividade IPv6 com $host..."; if ping -6 -c 4 "$host"; then success=1; else warn "Falha no ping IPv6 para $host"; fi
      ;;
  esac

  if ((success)); then
    ok "Teste de ping concluído com sucesso."
  else
    warn "Nenhum ping obteve resposta. Verifique o host ou a conectividade."
  fi
}

_run_trace() {
  local ipver="$1" host="$2"
  if has_cmd traceroute; then
    traceroute "$ipver" "$host"
  elif has_cmd tracepath; then
    tracepath "$ipver" "$host"
  else
    err "Nem 'traceroute' nem 'tracepath' estão instalados."
    return 1
  fi
}

teste_traceroute() {
  local entrada
  header "Teste de Traceroute"

  if ! has_cmd traceroute && ! has_cmd tracepath; then
    warn "Nenhuma ferramenta de traceroute encontrada (traceroute/tracepath)."
    if ! ensure_cmd traceroute "executar o teste de traceroute"; then
      warn "Sem instalar uma ferramenta de traceroute não é possível executar o teste."
      return 0
    fi
  fi

  ask "Digite o host para traceroute: " entrada
  local host
  host=$(extrair_host "$entrada")

  if [[ -z "$host" ]]; then
    err "Entrada inválida. Digite apenas domínio ou IP."
    return 1
  fi

  local proto
  choose_protocol "$host" proto

  local success=0
  case "$proto" in
    1)
      echo ">>> Rastreando rota IPv4 até $host..."
      if _run_trace -4 "$host"; then success=1; else warn "Falha ao executar traceroute IPv4 para $host"; fi
      ;;
    2)
      echo ">>> Rastreando rota IPv6 até $host..."
      if _run_trace -6 "$host"; then success=1; else warn "Falha ao executar traceroute IPv6 para $host"; fi
      ;;
    3)
      echo ">>> Rastreando rota IPv4 até $host..."; if _run_trace -4 "$host"; then success=1; else warn "Falha ao executar traceroute IPv4 para $host"; fi
      echo
      echo ">>> Rastreando rota IPv6 até $host..."; if _run_trace -6 "$host"; then success=1; else warn "Falha ao executar traceroute IPv6 para $host"; fi
      ;;
  esac

  if ((success)); then
    ok "Traceroute concluído."
  else
    warn "Nenhum traceroute foi bem-sucedido. Verifique o host ou a conectividade."
  fi
}

info_sistema() {
  header "Informações do Sistema"
  echo ">>> Informações de Hardware"
  local cpu=""
  if has_cmd lscpu; then
    cpu=$(lscpu | awk -F: '/Model name|Nome do modelo/ {gsub(/^ +| +$/, "", $2); print $2; exit}')
  fi
  if [[ -z "$cpu" && -r /proc/cpuinfo ]]; then
    cpu=$(awk -F: '/model name/ {gsub(/^ +| +$/, "", $2); print $2; exit}' /proc/cpuinfo || true)
  fi
  echo "CPU: ${cpu:-Não foi possível detectar}"
  echo
  echo "Memória RAM:"
  if has_cmd free; then free -h; else warn "'free' não encontrado"; fi
  echo
  echo "Disco rígido:"
  if has_cmd df; then
    if ! df -h --total | awk 'END{print}' ; then
      warn "'df --total' não disponível; mostrando visão padrão:"
      df -h || warn "'df' falhou"
    fi
  else
    warn "'df' não encontrado"
  fi
}

info_rede() {
  header "Informações de Rede"

  if ! ensure_cmd ip "exibir informações de rede"; then
    warn "Sem o comando 'ip' não é possível listar endereços e rotas."
    return 0
  fi

  echo ">>> Endereços e Gateways"
  echo "Endereços IPv4:"
  ip -o -4 addr show | awk '{print $2 ": " $4}'
  echo
  echo "Endereços IPv6:"
  ip -o -6 addr show | awk '{print $2 ": " $4}'
  echo
  local gw4 gw6
  gw4=$(ip -4 route show default 2>/dev/null | awk '{for(i=1;i<=NF;i++){if($i=="via"){print $(i+1)}}}' | head -n1)
  gw6=$(ip -6 route show default 2>/dev/null | awk '{for(i=1;i<=NF;i++){if($i=="via"){print $(i+1)}}}' | head -n1)
  echo "Gateway IPv4: ${gw4:-N/D}"
  echo "Gateway IPv6: ${gw6:-N/D}"

  echo
  echo "DNS:"
  if has_cmd resolvectl; then
    resolvectl dns || true
  elif [[ -r /etc/resolv.conf ]]; then
    grep -E '^nameserver' /etc/resolv.conf | awk '{print $2}' || true
  else
    warn "Não foi possível determinar DNS"
  fi
}

# ---------------------------------------------------------
# Menu principal
# ---------------------------------------------------------

main() {
  # Strict mode e traps só pertencem à execução do programa. Quando o arquivo
  # é carregado com `source`, o shell chamador mantém suas opções e traps.
  set -Eeuo pipefail
  trap 'echo; echo "[!] Interrompido"; exit 130' INT TERM

  local opt=""
  while true; do
    clear || true
    echo "======================================"
    echo "   SUPORTE LINUX - Ferramenta v$VERSION"
    echo "======================================"
    echo "Escolha uma opção:"
    echo "1) Teste de Ping"
    echo "2) Teste de Traceroute"
    echo "3) Informações do Sistema"
    echo "4) Informações de Rede"
    echo "0) Sair (atalho: q)"
    echo "--------------------------------------"
    ask "Opção: " opt

    case $opt in
      1) teste_ping || true ;;
      2) teste_traceroute || true ;;
      3) info_sistema || true ;;
      4) info_rede || true ;;
      0|q|Q) echo "Saindo..."; return 0 ;;
      *) err "Opção inválida!" ;;
    esac

    echo
    read -r -p "Pressione ENTER para voltar ao menu..." _pause || true
  done
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
