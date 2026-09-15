# Suporte Linux

Ferramenta simples em Python 3 para auxiliar técnicos de suporte no diagnóstico de sistemas Linux, com foco em Debian/Ubuntu e compatibilidade com Fedora/RHEL e Arch Linux.

- Versão atual: `v0.3.1` — núcleo estruturado inicial de diagnóstico e correções na classificação de erros do Ping.
- Referência estável preservada: `v0.2.8`, em `legacy/suporte-v0.2.8.sh`.
- Esta etapa mantém o escopo existente. Não inclui testes DNS, HTTP/HTTPS, portas, análise de logs ou exportação de relatórios.

## Funcionalidades

- Menu interativo com Ping, Traceroute, Informações do Sistema e Informações de Rede.
- Ping IPv4/IPv6 com quatro tentativas para o host informado.
- Seleção automática da família para IP literal; IPv4, IPv6 ou Ambos para hostname (Enter usa Ambos).
- Validação com `ipaddress`, incluindo IPv6 comprimido, IPv4 embutido e zone-id (`%interface`).
- Tratamento de domínio, URL, `host:porta` e `[IPv6]:porta`; a porta e o caminho são descartados, sem testar serviços.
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

## Compatibilidade com Bash

A implementação original foi preservada integralmente e pode ser executada com:

```bash
bash legacy/suporte-v0.2.8.sh
```

O uso existente como biblioteca também permanece disponível:

```bash
source suporte.sh
```

Nesse caso, o launcher carrega as funções **Bash v0.2.8**, incluindo `VERSION=0.2.8`, sem iniciar o menu nem alterar opções de shell ou traps. Executar `bash suporte.sh` inicia o **Python v0.3.1**. Essa distinção é intencional para manter compatibilidade; novos consumidores Python podem importar `suporte` sem iniciar o programa ou registrar sinais.

## Testes e paridade

Na raiz do repositório:

```bash
python3 -m unittest discover -s tests -v
bash tests/test_suporte.sh
```

Os testes Python usam `unittest`/`unittest.mock`, com comandos de diagnóstico e instalações simulados. Também comparam entradas e argumentos de comandos diretamente com o Bash preservado e verificam launcher, sinais e TTY com processos locais, sem conexão de rede.

O repositório também usa GitHub Actions. Todo Pull Request direcionado à `main` e todo push na `main` executam automaticamente:

- Python 3.11 e Python 3.14: compilação com `py_compile` e suíte `unittest`;
- Bash: validação de sintaxe e suíte de regressão preservada;
- ShellCheck no launcher `suporte.sh`.

A matriz do CI é deliberadamente pequena: valida uma versão-base conservadora e a versão estável mais recente usada no fluxo do projeto. Ela complementa os testes locais e não altera, por si só, o requisito declarado de Python 3.9+.

Veja a [matriz de paridade e o roteiro de validação manual](docs/TESTES.md). Os testes passaram localmente com Python 3.12.3. O CI também valida automaticamente Python 3.11, Python 3.14, Bash e ShellCheck. O usuário relatou aprovação dos testes manuais no Ubuntu, incluindo conectividade, menu, sistema e rede. Debian, Fedora/RHEL e Arch Linux não foram homologados separadamente; os fluxos de instalação continuam validados por mocks.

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

## Evolução ainda não lançada

Após a v0.3.1, o núcleo passou a distinguir Ping sem execução (`skipped`) e a produzir evidências estruturadas de Traceroute/tracepath. A CLI mantém comandos, seleção de famílias e fallback. A mensagem “Execução do traceroute concluída” descreve o término do comando; não confirma chegada ao destino. Os saltos continuam disponíveis no terminal. Veja o [histórico não lançado](CHANGELOG.md) e os [contratos do núcleo](docs/ARQUITETURA.md).

## Limites preservados e ajustes pontuais

- No Ping, retorno zero comprova resposta daquele destino na família testada. No Traceroute, retorno zero indica somente execução concluída. Em Ambos, basta uma família ter esse resultado para o agregado positivo, e as falhas individuais continuam visíveis.
- `tracepath` substitui um `traceroute` ausente, não uma execução que retornou erro. Analogamente, `/etc/resolv.conf` é usado quando `resolvectl` está ausente, não quando ele falha.
- Zone-id é repassado ao comando e depende de uma interface válida na máquina. A validação sintática não prova conectividade ou existência da interface.
- A classificação mantém octetos IPv4 decimais com zeros à esquerda, aceitos pelo Bash. O argumento original é preservado; prefira endereços sem zeros à esquerda para evitar diferenças de interpretação pelos binários do sistema.
- O parser agora aceita `::` de ponta a ponta e rejeita hosts iniciados por `-`, evitando que virem opções de comandos. As diferenças estão detalhadas em [docs/TESTES.md](docs/TESTES.md).

## Créditos

- Autor: Paulo Rocha.
- Desenvolvimento e migração para Python: ChatGPT (OpenAI) / Codex.
- Os créditos originais da v0.2.8 permanecem no arquivo Bash preservado.

## Licença

Este projeto está licenciado sob a licença MIT. Veja [LICENSE](LICENSE).
