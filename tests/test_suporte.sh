#!/usr/bin/env bash
# Testes automatizados básicos do Suporte Linux.

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../suporte.sh
source "$SCRIPT_DIR/../suporte.sh"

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

assert_eq "versão interna" "$VERSION" "0.2.7"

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
assert_true "detecta IPv6 literal" is_ipv6_literal "2001:db8::1"
assert_false "IPv4 não é IPv6 literal" is_ipv6_literal "8.8.8.8"

assert_eq "pacote ping no apt" "$(package_for_cmd ping apt-get)" "iputils-ping"
assert_eq "pacote ping no dnf" "$(package_for_cmd ping dnf)" "iputils"
assert_eq "pacote ip no yum" "$(package_for_cmd ip yum)" "iproute"
assert_eq "pacote ip no pacman" "$(package_for_cmd ip pacman)" "iproute2"
assert_eq "pacote traceroute no dnf" "$(package_for_cmd traceroute dnf)" "traceroute"

if ((failures > 0)); then
  printf '\n%d teste(s) falharam.\n' "$failures" >&2
  exit 1
fi

printf '\nTodos os testes automatizados passaram.\n'
