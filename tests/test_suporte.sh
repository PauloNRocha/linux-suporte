#!/usr/bin/env bash
# Testes automatizados básicos do Suporte Linux.

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$SCRIPT_DIR/../suporte.sh"
# shellcheck source=../suporte.sh
source "$SCRIPT"

failures=0

pass() { printf '[PASS] %s\n' "$1"; }
fail() { printf '[FAIL] %s\n' "$1" >&2; failures=$((failures + 1)); }

assert_eq() {
  local name="$1" got="$2" expected="$3"
  if [[ "$got" == "$expected" ]]; then
    pass "$name"
  else
    fail "$name (obtido='$got', esperado='$expected')"
  fi
}

assert_true() {
  local name="$1"
  shift
  if "$@"; then pass "$name"; else fail "$name"; fi
}

assert_false() {
  local name="$1"
  shift
  if "$@"; then fail "$name"; else pass "$name"; fi
}

assert_eq "versão interna" "$VERSION" "0.2.8"

assert_eq "IPv4 simples" "$(extrair_host '8.8.8.8')" "8.8.8.8"
assert_eq "IPv4 com porta" "$(extrair_host '8.8.8.8:53')" "8.8.8.8"
assert_eq "URL com caminho" "$(extrair_host 'https://uol.com.br/games?a=1#x')" "uol.com.br"
assert_eq "IPv6 entre colchetes" "$(extrair_host '[2001:db8::1]')" "2001:db8::1"
assert_eq "IPv6 entre colchetes e porta" "$(extrair_host '[2001:db8::1]:443')" "2001:db8::1"
assert_eq "URL com IPv6 e porta" "$(extrair_host 'https://[2001:db8::1]:443/test')" "2001:db8::1"
assert_eq "IPv6 puro" "$(extrair_host '2001:db8::1')" "2001:db8::1"
assert_eq "espaços nas extremidades" "$(extrair_host '   example.com   ')" "example.com"

assert_true "detecta IPv4 válido" is_ipv4_literal "192.168.1.1"
assert_false "rejeita IPv4 fora da faixa" is_ipv4_literal "999.1.1.1"
assert_false "hostname não é IPv4 literal" is_ipv4_literal "example.com"

assert_true "detecta IPv6 comprimido" is_ipv6_literal "2001:db8::1"
assert_true "detecta loopback IPv6" is_ipv6_literal "::1"
assert_true "detecta IPv6 não especificado" is_ipv6_literal "::"
assert_true "detecta IPv6 com zone-id" is_ipv6_literal "fe80::1%eth0"
assert_true "detecta IPv4 embutido em IPv6" is_ipv6_literal "::ffff:192.168.1.1"
assert_true "detecta IPv6 completo" is_ipv6_literal "2001:db8:0:1:1:1:1:1"
assert_false "IPv4 não é IPv6 literal" is_ipv6_literal "8.8.8.8"

# Regressões apontadas pelo review do Codex no PR #1 e revisão da v0.2.8.
assert_false "rejeita compressão IPv6 duplicada" is_ipv6_literal "1::2::3"
assert_false "rejeita hexteto IPv6 com mais de 4 dígitos" is_ipv6_literal "12345::1"
assert_false "não classifica MAC como IPv6" is_ipv6_literal "de:ad:be:ef:00:01"
assert_false "rejeita três dois-pontos" is_ipv6_literal "2001:db8:::1"
assert_false "rejeita hexadecimal inválido" is_ipv6_literal "gggg::1"
assert_false "rejeita IPv4 embutido fora da posição final válida" is_ipv6_literal "2001:db8:192.0.2.1"
assert_false "rejeita IPv4 embutido inválido" is_ipv6_literal "::ffff:999.1.1.1"
assert_false "rejeita zone-id vazio" is_ipv6_literal "fe80::1%"
assert_false "rejeita zone-id duplicado" is_ipv6_literal "fe80::1%eth0%bad"
assert_false "rejeita IPv6 com grupos demais" is_ipv6_literal "1:2:3:4:5:6:7:8:9"
assert_false "rejeita dois-pontos terminal isolado" is_ipv6_literal "1:2:3:4:5:6:7:8:"

assert_eq "pacote ping no apt" "$(package_for_cmd ping apt-get)" "iputils-ping"
assert_eq "pacote ping no dnf" "$(package_for_cmd ping dnf)" "iputils"
assert_eq "pacote ip no yum" "$(package_for_cmd ip yum)" "iproute"
assert_eq "pacote ip no pacman" "$(package_for_cmd ip pacman)" "iproute2"
assert_eq "pacote traceroute no dnf" "$(package_for_cmd traceroute dnf)" "traceroute"

# `source suporte.sh` não deve alterar strict mode nem traps do shell chamador.
if bash -c '
  set +e +u
  set +o pipefail
  trap ":" INT
  trap ":" TERM
  before_int=$(trap -p INT)
  before_term=$(trap -p TERM)
  source "$1" &&
  [[ $- != *e* ]] &&
  [[ $- != *u* ]] &&
  [[ "$(set -o | awk '\''$1 == "pipefail" {print $2}'\'')" == "off" ]] &&
  [[ "$(trap -p INT)" == "$before_int" ]] &&
  [[ "$(trap -p TERM)" == "$before_term" ]]
' _ "$SCRIPT"; then
  pass "source preserva opções e traps do shell chamador"
else
  fail "source preserva opções e traps do shell chamador"
fi

if ((failures > 0)); then
  printf '\n%d teste(s) falharam.\n' "$failures" >&2
  exit 1
fi

printf '\nTodos os testes automatizados passaram.\n'
