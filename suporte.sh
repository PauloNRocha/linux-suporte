#!/usr/bin/env bash
# ==========================================================
# SUPORTE LINUX - Ferramenta de diagnóstico (v0.2.6)
# Autor: Paulo Rocha
# Desenvolvedor: ChatGPT (OpenAI) - GPT-5.6 Sol
# Licença: MIT
# ==========================================================

set -Eeuo pipefail
VERSION="0.2.6"

trap 'echo; echo "[!] Interrompido"; exit 130' INT TERM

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
  # Detecta gerenciador de pacotes comum
  if has_cmd apt-get; then echo "apt-get"; return 0; fi
  if has_cmd apt; then echo "apt"; return 0; fi
  if has_cmd dnf; then echo "dnf"; return 0; fi
  if has_cmd yum; then echo "yum"; return 0; fi
  if has_cmd pacman; then echo "pacman"; return 0; fi
  echo ""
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
    pacman)      cmd=("pacman" -Sy --noconfirm "$pkg") ;;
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
  local cmd_name="$1" pkg="$2" purpose="$3"
  if has_cmd "$cmd_name"; then return 0; fi

  warn "Comando '$cmd_name' não encontrado."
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

# Leitura robusta de entrada, preferindo o TTY quando disponível
ask() {
  local prompt="$1"
  local __var="$2"
  local __input=""
  if [[ -t 0 ]]; then
    printf "%s" "$prompt"
    IFS= read -r __input || true
  elif [[ -r /dev/tty ]]; then
    printf "%s" "$prompt" > /dev/tty
    IFS= read -r __input < /dev/tty || true
  else
    printf "%s" "$prompt"
    IFS= read -r __input || true
  fi
  printf -v "$__var" "%s" "$__input"
}

extrair_host() {
  # Extrai host de entradas como: url, domínio, IPv4, [IPv6], host:porta, url/caminho
  local entrada="$1"
  # Remove sequências ANSI (ex.: setas ↑↓) e caracteres não imprimíveis
  local host
  host=$(printf '%s' "$entrada" | sed $'s/\x1B\\[[0-9;]*[A-Za-z]//g' | tr -cd '[:print:]')
  local tinha_colchete=false

  [[ "$entrada" == *"["* ]] && tinha_colchete=true

  # Remove esquema (ex.: http://, https://, tcp://)
  if [[ "$host" == *"://"* ]]; then
    host="${host#*://}"
  fi

  # Remove caminho, query e fragmento
  host="${host%%/*}"
  host="${host%%\?*}"
  host="${host%%#*}"

  # Remove usuário@ (caso URL de credenciais)
  if [[ "$host" == *"@"* ]]; then
    host="${host##*@}"
  fi

  # Remove colchetes de IPv6
  host="${host#[}"
  host="${host%]}"

  # Se veio em formato [ipv6]:porta, remova a porta
  if [[ "$tinha_colchete" == true && "$entrada" == *"]:"* ]]; then
    host="${host%:*}"
  fi

  # Remover :porta quando não for IPv6 puro
  if [[ "$host" == *:* ]]; then
    # Conta o número de ':'
    local colons="${host//[^:]}"
    if ((${#colons} == 1)); then
      host="${host%%:*}"
    fi
  else
    host="${host%%:*}"
  fi

  # Sanitiza espaços
  host="${host## }"; host="${host%% }"

  # Validação mínima: precisa ter algum caractere alfanumérico
  if [[ -n "$host" && "$host" =~ [[:alnum:]] ]]; then
    echo "$host"
  else
    echo ""
  fi
}

teste_ping() {
  local entrada
  header "Teste de Ping"

  if ! ensure_cmd ping iputils-ping "executar o teste de ping"; then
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
  while true; do
    echo "Escolha o protocolo:"
    echo "1) IPv4"
    echo "2) IPv6"
    echo "3) Ambos (padrão)"
    ask "Protocolo (1-3) [3]: " proto
    [[ -z "$proto" ]] && proto=3
    case "$proto" in
      1|2|3) break ;;
      *) warn "Opção inválida!" ;;
    esac
  done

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
    *)
      err "Opção inválida!"; return 1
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
    # tracepath aceita -4/-6
    tracepath "$ipver" "$host"
  else
    err "Nem 'traceroute' nem 'tracepath' estão instalados."
    return 1
  fi
}

teste_traceroute() {
  local entrada
  header "Teste de Traceroute"

   # Garante ao menos uma ferramenta de traceroute disponível
  if ! has_cmd traceroute && ! has_cmd tracepath; then
    warn "Nenhuma ferramenta de traceroute encontrada (traceroute/tracepath)."
    if ! ensure_cmd traceroute traceroute "executar o teste de traceroute"; then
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
  while true; do
    echo "Escolha o protocolo:"
    echo "1) IPv4"
    echo "2) IPv6"
    echo "3) Ambos (padrão)"
    ask "Protocolo (1-3) [3]: " proto
    [[ -z "$proto" ]] && proto=3
    case "$proto" in
      1|2|3) break ;;
      *) warn "Opção inválida!" ;;
    esac
  done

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
    *)
      err "Opção inválida!"; return 1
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

  if ! ensure_cmd ip iproute2 "exibir informações de rede"; then
    warn "Sem o comando 'ip' não é possível listar endereços e rotas."
    return 0
  fi

  echo ">>> Endereços e Gateways"
  if has_cmd ip; then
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
  else
    warn "'ip' não encontrado"
  fi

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

opt=""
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
    1) teste_ping ;;
    2) teste_traceroute ;;
    3) info_sistema ;;
    4) info_rede ;;
    0|q|Q) echo "Saindo..."; exit 0 ;;
    *) err "Opção inválida!" ;;
  esac

  echo
  read -r -p "Pressione ENTER para voltar ao menu..." _pause || true
done