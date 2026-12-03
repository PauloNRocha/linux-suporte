# Suporte Linux

Ferramenta simples em Python 3 para auxiliar técnicos de suporte no diagnóstico de sistemas Linux, com foco em Debian/Ubuntu e compatibilidade com Fedora/RHEL e Arch Linux.

- Versão publicada `v0.4.0` — executor reutilizável com prazos, cancelamento e captura limitada. [Notas de lançamento](https://github.com/PauloNRocha/linux-suporte/releases/tag/v0.4.0).
- Candidata em revisão `v0.5.0` — evidências de execução e resumos por família.
- Referência estável preservada: `v0.2.8`, em `legacy/suporte-v0.2.8.sh`.
- Esta etapa mantém o escopo existente. Não inclui testes DNS, HTTP/HTTPS, portas, análise de logs ou exportação de relatórios.

## Funcionalidades

- Menu interativo com Ping, Traceroute, Informações do Sistema e Informações de Rede.
- Ping IPv4/IPv6 com quatro tentativas para o host informado.
- Seleção automática da família para IP literal; IPv4, IPv6 ou Ambos para hostname (Enter usa Ambos).
- Validação com `ipaddress`, incluindo IPv6 comprimido, IPv4 embutido e zone-id (`%interface`).
- Tratamento de domínio, URL, `host:porta` e `[IPv6]:porta`; portas numéricas de 0 a 65535 são aceitas e descartadas junto com caminho, consulta e fragmento. A ferramenta testa o host.
- Traceroute com fallback para `tracepath` quando `traceroute` está ausente.
- CPU, memória RAM e disco, com os fallbacks da implementação Bash.
- Endereços e gateways IPv4/IPv6 e exibição dos servidores DNS configurados. A exibição de DNS já existia; não é um novo teste de resolução.
- Detecção de dependências por função e instalação opcional via `apt`/`apt-get`, `dnf`, `yum` ou `pacman`.
- Mensagens de sucesso, aviso e erro; falhas recuperáveis retornam ao menu.

## Requisitos

- Linux e Python 3.9 ou superior, sem bibliotecas de terceiros ou instalação via `pip`.
- `readlink` com suporte a `-e` (Coreutils) para resolver links simbólicos no launcher.
- Bash para o launcher `suporte.sh` e a referência antiga. O Python também pode ser executado diretamente.
- Rede: `ip`, `ping` e, para rastreamento, `traceroute` ou `tracepath`.
- Sistema: `free` e `df`; `lscpu` é opcional, com fallback para `/proc/cpuinfo`.
- `resolvectl` é opcional; na sua ausência, a ferramenta lê `/etc/resolv.conf`.

A implementação Python dispensa `sed`, `awk` e `grep`. Esses comandos continuam necessários para executar a referência Bash e sua suíte original.

| Comando | Debian/Ubuntu | Fedora/RHEL | Arch Linux |
| --- | --- | --- | --- |
| `ping` | `iputils-ping` | `iputils` | `iputils` |
| `ip` | `iproute2` | `iproute` | `iproute2` |
| `traceroute` | `traceroute` | `traceroute` | `traceroute` |

A ferramenta prioriza `apt-get`, depois `apt`, `dnf`, `yum` e `pacman`. Antes de instalar, pergunta `Instalar ...? [s/N]`; somente `s` ou `sim` (sem distinção de maiúsculas) autoriza. Fora de root, exige `sudo`. Não atualiza índices, não remove pacotes e não executa `pacman -Sy`. Falhas e comandos ainda ausentes após a instalação são informados.

## Instalação

```bash
git clone https://github.com/PauloNRocha/linux-suporte.git
cd linux-suporte
```

## Uso

Execute sem privilégios administrativos:

```bash
bash suporte.sh
```

Ou execute o Python diretamente:

```bash
python3 suporte.py
```

O launcher localiza os arquivos acompanhantes pelo caminho real, inclusive quando chamado por links simbólicos absolutos, relativos ou encadeados. O launcher informa um erro claro se `python3` estiver ausente. Instale o Python pelo gerenciador da sua distribuição, respeitando a política de administração do equipamento. Não há instalação automática do próprio interpretador.

O menu mantém as opções `1` a `4`; `0`, `q` e `Q` encerram. Após um diagnóstico, pressione Enter para voltar. Ctrl+C ou SIGTERM encerram com código 130. O fim da entrada (EOF) encerra normalmente, sem repetir o menu indefinidamente.

Ping e Traceroute exibem a saída à medida que a ferramenta a disponibiliza. O prazo é de 30 segundos por família para Ping e 180 para Traceroute ou tracepath. Ao exceder o prazo, a CLI informa a interrupção e identifica a saída parcial. Canais de saída congestionados podem perder fragmentos da apresentação. A captura e a limpeza do diagnóstico continuam. A instalação consentida continua no terminal, com a política interativa anterior. [Política de execução](docs/ARQUITETURA.md#executor-de-comandos).

## Compatibilidade com Bash

A implementação original foi preservada integralmente e pode ser executada com:

```bash
bash legacy/suporte-v0.2.8.sh
```

O uso existente como biblioteca também permanece disponível:

```bash
source suporte.sh
```

Nesse caso, o launcher carrega as funções **Bash v0.2.8**, incluindo `VERSION=0.2.8`, sem iniciar o menu nem alterar opções de shell ou traps. Executar `bash suporte.sh` nesta árvore inicia a aplicação **Python v0.5.0**. Importar `suporte` ou `executor` não inicia o programa nem registra sinais.

## Testes e paridade

Na raiz do repositório:

```bash
python3 -m unittest discover -s tests -v
bash tests/test_suporte.sh
```

Os testes Python usam `unittest`/`unittest.mock`, com comandos de diagnóstico e instalações simulados. Também comparam entradas e argumentos de comandos diretamente com o Bash preservado e verificam launcher, sinais e TTY com processos locais, sem conexão de rede.

O repositório também usa GitHub Actions. Todo Pull Request direcionado à `main` e todo push na `main` executam automaticamente:

- Python 3.9, 3.11 e 3.14: compilação com `py_compile` e suíte `unittest`;
- Bash: validação de sintaxe e suíte de regressão preservada;
- ShellCheck no launcher `suporte.sh`.

O CI verifica a compatibilidade da aplicação com o mínimo declarado e duas versões posteriores. O suporte upstream do Python 3.9 terminou. Use um interpretador que ainda receba atualizações de segurança, seja do projeto Python ou do fornecedor da distribuição. Veja o [parecer de compatibilidade](docs/TESTES.md#compatibilidade-com-python).

Na v0.4.0, o CI executa 101 testes Python por versão da matriz e 36 verificações Bash. A validação funcional local abrange Ubuntu, loopback IPv4/IPv6, sistema e rede, redirecionamento e pseudoterminal. Instalações usam mocks. SSH real e outras distribuições ainda aguardam homologação. [Matriz de paridade e roteiro de validação](docs/TESTES.md).

## Documentação do projeto

- [ROADMAP.md](ROADMAP.md) — direção planejada e próximos marcos.
- [CONTRIBUTING.md](CONTRIBUTING.md) — fluxo de desenvolvimento, testes e Pull Requests.
- [AGENTS.md](AGENTS.md) — instruções para agentes de IA que trabalhem no repositório.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — arquitetura atual e direção técnica.
- [docs/TESTES.md](docs/TESTES.md) — matriz de paridade e roteiro de validação.
- [CHANGELOG.md](CHANGELOG.md) — histórico de mudanças por versão.

## Fluxo de contribuição

Para manter a `main` estável, alterações devem ser feitas em branches próprias e integradas por Pull Request. Antes do merge, aguarde os checks do CI, trate comentários de review e mantenha as conversas relevantes resolvidas. Evite desenvolvimento direto na `main`.

Veja [CONTRIBUTING.md](CONTRIBUTING.md) para o processo completo.

## Resumos dos diagnósticos

O Ping exibe pacotes, perda e RTT por família quando há dados verificáveis. A saída técnica pode aparecer em inglês para estabilizar o formato do Ping. O resumo permanece em português. Exemplo ilustrativo com resposta IPv4 e IPv6 sem resposta:

```text
IPv4
  Transmitidos: 4
  Recebidos: 4
  Perda: 0%
  RTT médio: 0,041 ms
  Resultado: Destino respondeu.

IPv6
  Transmitidos: 4
  Recebidos: 0
  Perda: 100%
  RTT: Indisponível
  Resultado: Nenhuma resposta ao Ping recebida durante o teste.
Resultado geral: Sucesso parcial.
```

Timeout e cancelamento permanecem separados da ausência de resposta. O Traceroute resume a conclusão da execução e mantém a chegada ao destino como indeterminada. A captura técnica é limitada a 256 KiB por fluxo, com indicação de truncamento. [Contrato do núcleo](docs/ARQUITETURA.md#contrato-de-evidências-do-ping) · [Changelog](CHANGELOG.md).

Mensagens ICMP de erro ficam registradas separadamente. Em caso de conflito de endereço, o resumo mostra o literal informado pelo comando e indica que a origem das respostas está indeterminada. Sob contrapressão, a CLI tenta sinalizar a perda do resumo por um canal disponível.

## Limites preservados e ajustes pontuais

- No Ping, retorno zero acompanhado de evidências válidas e consistentes de recepção permite confirmar resposta na família testada. No Traceroute, retorno zero indica somente execução concluída. Em Ambos, o resumo diferencia sucesso integral, sucesso parcial, inconclusão e cancelamento, preservando as evidências por família.
- `tracepath` substitui um `traceroute` ausente, não uma execução que retornou erro. Analogamente, `/etc/resolv.conf` é usado quando `resolvectl` está ausente, não quando ele falha.
- Zone-id é repassado ao comando e depende de uma interface válida na máquina. A validação sintática não prova conectividade ou existência da interface.
- Em Ping e Traceroute, use IPv4 com quatro octetos decimais de 0 a 255, sem zeros à esquerda, como `127.0.0.1`. Essa regra também vale para a parte IPv4 de um endereço como `::ffff:127.0.0.1`. A CLI Python recusa formatos abreviados, inteiros, octais, hexadecimais e mistos antes do diagnóstico. A biblioteca Bash histórica conserva suas regras originais.
- Nomes como `host-27`, `127.intra.` e `42.ação.test` continuam aceitos pelo parser. Um nome exclusivamente numérico como `127` pode ser interpretado como IP. Para esse host, use o nome completo com um sufixo inequívoco, como `127.intra`, se estiver configurado, ou informe o IP decimal convencional.
- O parser agora aceita `::` de ponta a ponta e rejeita hosts iniciados por `-`, evitando que virem opções de comandos. As diferenças estão detalhadas em [docs/TESTES.md](docs/TESTES.md).

## Créditos

- Autor: Paulo Rocha.
- Desenvolvimento e migração para Python: ChatGPT (OpenAI) / Codex.
- Os créditos originais da v0.2.8 permanecem no arquivo Bash preservado.

## Licença

Este projeto está licenciado sob a licença MIT. Veja [LICENSE](LICENSE).
