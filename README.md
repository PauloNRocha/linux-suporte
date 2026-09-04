# Suporte Linux

Ferramenta simples em Bash para auxiliar técnicos de suporte no diagnóstico de sistemas Linux, com foco em Debian/Ubuntu e compatibilidade progressiva com distribuições baseadas em Fedora/RHEL e Arch Linux.

- Versão atual: `v0.2.8`

## Funcionalidades
- Teste de conectividade com ping IPv4/IPv6 e host customizado.
- Detecção automática do protocolo quando o usuário informa um IPv4 ou IPv6 literal.
- Validação estrutural de IPv6, incluindo endereços comprimidos, IPv4 embutido e zone-id (`%interface`).
- Traceroute até um host, com fallback para `tracepath` quando disponível.
- Informações de hardware: CPU, memória RAM e disco.
- Informações de rede: endereços IPv4/IPv6, gateways e DNS.
- Tratamento de entradas como domínio, URL, `host:porta` e `[IPv6]:porta`.
- Checagem automática de dependências por função, com opção de instalação via `apt`/`apt-get`, `dnf`, `yum` ou `pacman`.
- Retorno seguro ao menu quando uma função encontra uma entrada inválida ou falha recuperável.

## Requisitos
- Bash 4+.
- Ferramentas básicas de sistema (`sed`, `awk`, `grep`, `df`, `free`).
- Rede: `ip`, `ping` e, para rastreamento de rota, `traceroute` ou `tracepath`.

A instalação automática usa o nome de pacote apropriado para as famílias atualmente suportadas, por exemplo:

| Comando | Debian/Ubuntu | Fedora/RHEL | Arch Linux |
| --- | --- | --- | --- |
| `ping` | `iputils-ping` | `iputils` | `iputils` |
| `ip` | `iproute2` | `iproute` | `iproute2` |
| `traceroute` | `traceroute` | `traceroute` | `traceroute` |

## Instalação
Clone o repositório e torne o script executável:

```bash
git clone https://github.com/PauloNRocha/linux-suporte.git
cd linux-suporte
chmod +x suporte.sh
```

## Uso
Execute o script:

```bash
./suporte.sh
```

## Testes automatizados
Os testes cobrem parser de hosts, detecção de IPv4/IPv6, casos inválidos de IPv6, mapeamento de pacotes e segurança ao carregar o arquivo com `source`:

```bash
bash tests/test_suporte.sh
```

Os testes não substituem a validação manual de conectividade real, traceroute e particularidades de cada distribuição.

## Uso como biblioteca Bash
O arquivo pode ser carregado com:

```bash
source suporte.sh
```

Nesse modo o menu não é iniciado e a v0.2.8 preserva as opções de shell (`errexit`, `nounset`, `pipefail`) e os traps `INT`/`TERM` do processo chamador.

## Licença

Este projeto está licenciado sob a licença MIT. Veja o arquivo [LICENSE](LICENSE) para mais detalhes.
