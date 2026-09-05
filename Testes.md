# Checklist de Testes - Suporte Linux v0.2.8

## 1. Testes automatizados

Execute:

```bash
bash tests/test_suporte.sh
```

O teste automatizado deve validar:

- versão interna do script;
- extração de host em IPv4, domínio, URL e `host:porta`;
- extração correta de IPv6 puro e `[IPv6]:porta`;
- detecção estrutural de IPv4 e IPv6 literais;
- IPv6 comprimido (`::`), IPv4 embutido e zone-id (`%interface`);
- rejeição de IPv6 malformado, incluindo compressão duplicada, hexteto com mais de 4 dígitos e MAC address;
- rejeição de IPv4 fora da faixa válida;
- preservação de `errexit`, `nounset`, `pipefail` e traps ao usar `source suporte.sh`;
- mapeamento de pacotes para `apt`/`apt-get`, `dnf`/`yum` e `pacman`.

## 2. Usabilidade

- Menu principal está claro e intuitivo.
- `0`, `q` e `Q` encerram o programa corretamente.
- Opção inválida no menu mostra erro e permite tentar novamente.
- Entrada inválida dentro de Ping/Traceroute retorna ao menu em vez de encerrar o script.
- Mensagens de erro são compreensíveis.
- Saída permanece legível em terminal com e sem cores.

## 3. Testes de Ping

- IPv4 literal (ex.: `8.8.8.8`) seleciona IPv4 automaticamente e não tenta IPv6.
- IPv6 literal válido seleciona IPv6 automaticamente e não tenta IPv4.
- Entrada parecida com IPv6, mas estruturalmente inválida, não é classificada automaticamente como IPv6.
- Domínio exibe seletor IPv4 / IPv6 / Ambos.
- Enter no seletor de domínio usa `Ambos` como padrão.
- Opção inválida no seletor de protocolo repete a pergunta.
- Host válido e alcançável retorna sucesso.
- Host válido sem resposta mostra aviso de falha sem encerrar o script.
- URL com esquema/caminho é reduzida corretamente ao host.

## 4. Testes de Traceroute

- IPv4 literal seleciona IPv4 automaticamente.
- IPv6 literal válido seleciona IPv6 automaticamente.
- Domínio permite escolher IPv4, IPv6 ou ambos.
- `traceroute` mostra os saltos corretamente quando instalado.
- Na ausência de `traceroute`, `tracepath` é usado quando disponível.
- Na ausência de ambos, o script oferece instalação de `traceroute` e retorna ao menu se o usuário recusar.

## 5. Informações do Sistema

- CPU é exibida via `lscpu` quando disponível.
- Fallback para `/proc/cpuinfo` funciona quando `lscpu` não está disponível.
- `free -h` exibe memória RAM corretamente.
- `df -h --total` apresenta o uso de disco.
- Fallback para `df -h` funciona em implementações que não suportam `--total`.

## 6. Informações de Rede

- Interfaces e endereços IPv4 são exibidos.
- Interfaces e endereços IPv6 são exibidos.
- Gateway IPv4 é mostrado quando existente.
- Gateway IPv6 é mostrado quando existente.
- DNS é obtido via `resolvectl` quando disponível.
- `/etc/resolv.conf` é usado como fallback.

## 7. Dependências e Compatibilidade

Validar instalação automática em ambiente descartável ou VM, nunca em equipamento de produção apenas para teste.

- Debian/Ubuntu: `ping` -> `iputils-ping`, `ip` -> `iproute2`, `traceroute` -> `traceroute`.
- Fedora/RHEL: `ping` -> `iputils`, `ip` -> `iproute`, `traceroute` -> `traceroute`.
- Arch Linux: `ping` -> `iputils`, `ip` -> `iproute2`, `traceroute` -> `traceroute`.
- Usuário sem root e com `sudo` consegue autorizar instalação.
- Usuário sem root e sem `sudo` recebe erro orientativo.
- Recusar a instalação não encerra o programa.

## 8. Resiliência

- Ctrl+C encerra de forma controlada com código 130 durante a execução normal.
- Entrada contendo sequências de escape/setas não derruba o programa.
- Execução com STDIN redirecionado funciona mesmo sem `/dev/tty` utilizável.
- Funções podem retornar erro sem que o menu principal seja encerrado por `set -e`.
- O arquivo pode ser carregado com `source suporte.sh` sem iniciar o menu automaticamente.
- Ao ser carregado com `source`, o script não altera strict mode nem traps do shell chamador.

## Casos de regressão IPv6 obrigatórios

Devem ser aceitos:

- `2001:db8::1`
- `::1`
- `::`
- `fe80::1%eth0`
- `::ffff:192.168.1.1`
- `2001:db8:0:1:1:1:1:1`

Devem ser rejeitados como IPv6 literal:

- `1::2::3`
- `12345::1`
- `de:ad:be:ef:00:01`
- `2001:db8:::1`
- `gggg::1`
- `::ffff:999.1.1.1`
- `fe80::1%`
- `fe80::1%eth0%bad`
- `1:2:3:4:5:6:7:8:9`

## Cenário de validação recomendado

- VM Debian/Ubuntu com snapshot.
- VM Fedora/RHEL ou compatível.
- VM Arch Linux, se houver interesse em manter suporte oficial a `pacman`.
- Executar como usuário comum e como root.
- Testar com IPv4, IPv6 e dual stack.
- Remover temporariamente dependências apenas em VM descartável para validar o fluxo de instalação.
- Cortar a conectividade da VM e repetir os testes para validar mensagens de falha.

## Funcionalidades planejadas — ainda não cobertas

Os itens abaixo continuam no roadmap e não devem ser considerados implementados nesta versão:

- testes DNS com `dig`;
- testes HTTP/HTTPS;
- verificação de portas e serviços;
- análise de `ss`/`netstat`;
- consulta de logs com `journalctl`/`dmesg`;
- exportação de relatório e arquivo de log próprio.
