# shellcheck shell=bash
# Verificação do interpretador e instalação consentida usadas pelo launcher.

bootstrap_system_path=/usr/bin:/bin:/usr/sbin:/sbin

bootstrap_system_command() {
  local directory
  for directory in /usr/bin /bin /usr/sbin /sbin; do
    if [[ -f "$directory/$1" && -x "$directory/$1" ]]; then
      printf '%s\n' "$directory/$1"
      return 0
    fi
  done
  return 1
}

bootstrap_find_python() {
  local uid=$1 name candidate version status limiter
  local -a probe=()
  bootstrap_status=missing
  bootstrap_python='' bootstrap_name='' bootstrap_version=''
  if limiter=$(bootstrap_system_command timeout); then
    probe=("$limiter" --foreground --kill-after=1s 5s)
  fi
  for name in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9; do
    if (( uid == 0 )); then
      candidate=$(bootstrap_system_command "$name") || continue
    else
      candidate=$(type -P -- "$name") || continue
    fi
    if version=$("${probe[@]}" "$candidate" -E -s -S -c \
      'import sys; print("%d.%d.%d" % tuple(sys.version_info[:3]))' </dev/null 2>/dev/null); then
      status=0
    else
      status=$?
    fi
    case $status in 130|143) return 130 ;; esac
    if (( status == 0 )) && [[ $version =~ ^([1-9][0-9]?)\.([0-9]{1,3})\.[0-9]{1,4}$ ]]; then
      if [[ ${BASH_REMATCH[1]} == 3 ]] && (( 10#${BASH_REMATCH[2]} >= 9 )); then
        bootstrap_status=compatible
        bootstrap_python=$candidate
        return 0
      fi
      status=incompatible
    else
      status=broken
    fi
    if [[ $bootstrap_status == missing ]]; then
      bootstrap_status=$status
      bootstrap_name=$name
      bootstrap_version=$version
    fi
  done
  return 1
}

bootstrap_os_release() {
  local file=${1:-/etc/os-release}
  if [[ ! -e $file && ! -L $file ]]; then
    file=${2:-/usr/lib/os-release}
  fi
  [[ -f $file && -r $file ]] && printf '%s\n' "$file"
}

bootstrap_read_release() {
  local key value
  while IFS='=' read -r key value || [[ -n $key ]]; do
    case $value in
      \"*\"|\'*\') value=${value:1:${#value}-2} ;;
    esac
    case $key in
      ID)
        bootstrap_distro=
        [[ $value =~ ^[a-z0-9._-]+$ ]] && bootstrap_distro=$value
        ;;
      VERSION_ID)
        bootstrap_release=
        [[ $value =~ ^[0-9]{1,3}(\.[0-9]{1,3}){0,2}$ ]] && bootstrap_release=$value
        ;;
    esac
  done < "$1"
  return 0
}

bootstrap_environment() {
  local system_call release_file name
  local -a managers
  bootstrap_os='' bootstrap_distro='' bootstrap_release='' bootstrap_manager='' bootstrap_sudo=''
  bootstrap_install_args=()
  if system_call=$(bootstrap_system_command uname); then
    bootstrap_os=$("$system_call" -s 2>/dev/null) || bootstrap_os=
    [[ $bootstrap_os =~ ^[a-zA-Z0-9._-]+$ ]] || bootstrap_os=
  fi
  if [[ $bootstrap_os == Linux ]] && release_file=$(bootstrap_os_release); then
    bootstrap_read_release "$release_file"
  fi
  case $bootstrap_distro in
    debian|ubuntu) managers=(apt-get apt) ;;
    fedora|rhel) managers=(dnf yum) ;;
    arch) managers=(pacman) ;;
    *) managers=(apt-get apt dnf yum pacman) ;;
  esac
  for name in "${managers[@]}"; do
    if bootstrap_manager=$(bootstrap_system_command "$name"); then
      break
    fi
  done
  bootstrap_sudo=$(bootstrap_system_command sudo) || bootstrap_sudo=

  [[ $bootstrap_os == Linux && -n $bootstrap_manager ]] || return 0
  case $bootstrap_distro:$bootstrap_release in
    debian:11|debian:12|debian:13|ubuntu:22.04|ubuntu:24.04|ubuntu:26.04)
      bootstrap_install_args=("$bootstrap_manager" -o APT::Get::Assume-Yes=false --no-remove install python3)
      ;;
    fedora:43|fedora:44|fedora:45|rhel:9|rhel:9.*|rhel:10|rhel:10.*)
      bootstrap_install_args=("$bootstrap_manager" --setopt=assumeyes=False --setopt=obsoletes=False install python3)
      ;;
  esac
}

bootstrap_problem() {
  case $bootstrap_status in
    missing) printf '[!] Python 3 não encontrado. O Suporte Linux precisa de Python 3.9 ou superior da série 3.\n' ;;
    incompatible) printf '[!] Python %s encontrado (%s), mas é necessário Python 3.9 ou superior da série 3.\n' "$bootstrap_version" "$bootstrap_name" ;;
    broken) printf '[!] Python encontrado (%s), mas houve falha ao executar a verificação.\n' "$bootstrap_name" ;;
  esac >&2
}

bootstrap_manual() {
  if [[ $bootstrap_distro == arch ]]; then
    printf 'No Arch Linux, solicite o pacote python pelo Pacman seguindo a manutenção oficial do sistema. Evite atualizações parciais.\n' >&2
  elif [[ $bootstrap_status == missing && ${#bootstrap_install_args[@]} != 0 ]]; then
    printf 'Peça a um administrador para instalar o pacote python3. Com privilégio administrativo, o comando é:' >&2
    printf ' %q' "${bootstrap_install_args[@]}" >&2
    printf '\n' >&2
  else
    printf 'Consulte a documentação da distribuição para obter Python 3.9 ou superior. Em caso de dúvida, peça ajuda ao administrador.\n' >&2
  fi
  printf 'Com o Python compatível disponível no PATH, execute bash suporte.sh novamente.\n' >&2
}

bootstrap_cancelled() {
  printf '\n[!] Inicialização interrompida.\n' >&2
  return 130
}

bootstrap_install() {
  local uid=$1 answer status
  local -a install=("${bootstrap_install_args[@]}")
  if (( uid != 0 )); then
    install=("$bootstrap_sudo" -- "${install[@]}")
  fi
  printf '\nDistribuição: %s %s\nPacote necessário: python3\n' "$bootstrap_distro" "$bootstrap_release"
  printf 'O Python é necessário para executar o Suporte Linux.\nComando:'
  printf ' %q' "${install[@]}"
  printf '\nA instalação exige privilégios administrativos e pode instalar dependências adicionais.\n'
  if ! IFS= read -r -p 'Deseja continuar? [s/N]: ' answer || [[ ${answer,,} != s && ${answer,,} != sim ]]; then
    printf 'Instalação cancelada.\n' >&2
    return 127
  fi

  if (( uid != 0 )); then
    PATH=$bootstrap_system_path "$bootstrap_sudo" -l -- "${bootstrap_install_args[@]}" >/dev/null
    status=$?
    case $status in
      130|143) bootstrap_cancelled; return 130 ;;
      0) ;;
      *) printf '[!] O sudo não confirmou permissão para instalar este pacote.\n' >&2; return 1 ;;
    esac
  fi
  PATH=$bootstrap_system_path "${install[@]}"
  status=$?
  case $status in
    0) return 0 ;;
    130|143) bootstrap_cancelled; return 130 ;;
    *) printf '[!] A instalação não foi concluída (código %s). Consulte a mensagem do gerenciador ou do sudo.\n' "$status" >&2; return 1 ;;
  esac
}

bootstrap_launch() {
  local uid=$1 app=$2 status option privilege terminal manager_name
  shift 2
  trap 'bootstrap_cancelled; exit 130' INT TERM
  if bootstrap_find_python "$uid"; then
    exec "$bootstrap_python" "$app" "$@"
  else
    status=$?
  fi
  if (( status == 130 )); then bootstrap_cancelled; return 130; fi

  bootstrap_problem
  bootstrap_environment
  privilege='usuário comum'
  (( uid != 0 )) || privilege=root
  terminal=indisponível
  [[ ! -t 0 || ! -t 1 ]] || terminal=interativo
  manager_name=${bootstrap_manager##*/}
  printf 'Sistema: %s. Distribuição: %s %s. Gerenciador: %s.\n' \
    "${bootstrap_os:-desconhecido}" "${bootstrap_distro:-desconhecida}" "${bootstrap_release:-}" "${manager_name:-indisponível}" >&2
  printf 'Privilégio: %s. Sudo: %s. Terminal: %s.\n' "$privilege" "${bootstrap_sudo:-indisponível}" "$terminal" >&2
  if [[ $bootstrap_status != missing ]]; then
    bootstrap_manual
    return 126
  fi
  if [[ $terminal != interativo || ${#bootstrap_install_args[@]} == 0 ]] ||
    { (( uid != 0 )) && [[ -z $bootstrap_sudo ]]; }; then
    printf 'Instalação assistida indisponível neste ambiente.\n' >&2
    bootstrap_manual
    return 127
  fi

  printf '\nSUPORTE LINUX\nO Python é necessário para executar o Suporte Linux.\n\n'
  printf '1) Instalar Python 3\n2) Mostrar instruções de instalação\n0) Sair\n\n'
  IFS= read -r -p 'Escolha uma opção: ' option || return 127
  case $option in
    1)
      if bootstrap_install "$uid"; then
        hash -r
        if bootstrap_find_python "$uid"; then
          exec "$bootstrap_python" "$app" "$@"
        else
          status=$?
        fi
        if (( status == 130 )); then bootstrap_cancelled; return 130; fi
        printf '[!] A instalação terminou, mas nenhum Python compatível ficou disponível.\n' >&2
        bootstrap_problem
        bootstrap_manual
        [[ $bootstrap_status != missing ]] || return 127
        return 126
      else
        status=$?
      fi
      (( status != 1 )) || bootstrap_manual
      return "$status"
      ;;
    2) bootstrap_manual ;;
    0) ;;
    *) printf 'Opção inválida. Nenhuma instalação foi iniciada.\n' >&2; bootstrap_manual ;;
  esac
  return 127
}
