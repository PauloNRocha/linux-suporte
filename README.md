# Suporte Linux

O Suporte Linux é uma ferramenta de diagnóstico para usar no terminal. Ajuda a investigar se um destino responde, por onde passa o tráfego e como estão configurados a rede e o sistema.

Na mesma ferramenta, quem está começando pode executar verificações e entender os resultados, equipes de suporte podem repetir testes e reunir evidências para chamados, e especialistas podem consultar a saída técnica para aprofundar a investigação. A interface deve evoluir para explicar o que está sendo testado, por que importa, qual foi o resultado, o que ele significa e quais próximos passos as evidências sustentam.

A versão estável é a **v0.5.0**. Este ramo prepara a v0.6.0. A ferramenta funciona localmente, sem telemetria e sem depender de serviços remotos ou de inteligência artificial para interpretar os resultados. Os testes de rede solicitados enviam tráfego ao destino ou pela rota. Quando você informa um nome, os comandos do sistema podem consultar o serviço de resolução configurado. [Notas da versão estável](https://github.com/PauloNRocha/linux-suporte/releases/tag/v0.5.0)

## Início rápido

Você precisa de Linux e Git para clonar o projeto. Abra um terminal e execute como usuário comum. O launcher verifica o Python automaticamente.

```bash
git clone https://github.com/PauloNRocha/linux-suporte.git
cd linux-suporte
bash suporte.sh
```

O clone usa a branch padrão `main`, que pode conter melhorias ainda fora de uma versão publicada. Para usar uma versão estável, baixe seu código-fonte na [página de releases](https://github.com/PauloNRocha/linux-suporte/releases).

Para experimentar o Ping sem enviar pacotes para fora da máquina, escolha `1`, digite `127.0.0.1` e pressione Enter. Esse endereço aponta para a própria máquina (loopback). A ferramenta escolhe IPv4 automaticamente. Se o resultado disser **Destino respondeu**, você confirmou a resposta ao teste local. Para voltar ao menu, pressione Enter. Use `0` ou `q` para sair.

Se faltar o Python, consulte as opções que o launcher apresenta. [Preparar o Python](#preparar-o-python)

## Preparar o Python

O launcher precisa de **Python 3.9 ou superior da série 3**. Verifica primeiro `python3` e procura alternativas de `python3.15` a `python3.9` nos caminhos de comandos do ambiente. Se encontrar uma versão compatível que consegue executar, abre o programa diretamente. Uma versão incompatível ou um interpretador com falha gera orientações manuais, sem tentar substituí-lo.

Se o Python estiver ausente, o menu de instalação só é oferecido quando há entrada e saída de terminal, uma distribuição reconhecida na tabela e o gerenciador correspondente. Confira o pacote e o comando mostrado. Enter recusa e `s` ou `sim` autoriza, inclusive ao executar como root. Como usuário comum, o launcher usa `sudo` apenas para consultar a autorização e executar a instalação. Se o `sudo` estiver indisponível ou recusar a operação, peça ajuda ao administrador. O gerenciador conserva suas próprias perguntas e pode instalar dependências. Depois da instalação, o launcher verifica o interpretador novamente.

| Sistema | Gerenciador | Pacote e modo |
| --- | --- | --- |
| Debian 11–13 e Ubuntu 22.04, 24.04 e 26.04 | `apt-get` ou `apt` | `python3`, instalação assistida |
| Fedora 43–45 e RHEL 9–10 | `dnf` ou `yum` | `python3`, instalação assistida |
| Arch Linux | `pacman` | `python`, orientação manual para evitar atualizações parciais |
| Outros sistemas, versões ou comandos de pacote indisponíveis | Conforme a distribuição | Orientação manual |

A tabela indica cenários contemplados pela política e pelos testes simulados, com base nos pacotes padrão das distribuições. Repositórios locais ou alterados podem oferecer outra versão. Quando precisar instalar manualmente, use os repositórios da sua distribuição e obtenha um Python compatível que receba correções de segurança. No Arch, siga o procedimento usual de manutenção do sistema antes de instalar o pacote `python`. Execute `bash suporte.sh` novamente depois de disponibilizar o interpretador. Se houver uma falha, confira a mensagem e o estado da transação com o administrador. O launcher não repete a instalação e não remove pacotes para desfazer a operação.

A inicialização sem terminal informa como continuar manualmente. Ao iniciar o Python, o launcher repassa os argumentos e o código de saída da aplicação.

| Código | Significado na inicialização |
| --- | --- |
| `127` | Nenhum Python localizado, inclusive ao sair do menu, recusar ou terminar a entrada antes da instalação. |
| `126` | Python incompatível, verificação com falha ou arquivos necessários ausentes. |
| `1` | Autorização administrativa não confirmada ou instalação não concluída pelo gerenciador. |
| `130` | Interrupção por Ctrl+C ou SIGTERM no launcher, ou interrupção equivalente reportada durante a instalação. |

## Funcionalidades

| Opção | O que ajuda a investigar |
| --- | --- |
| `1` · Ping | Se o destino respondeu às mensagens de teste (ICMP) e quanto tempo a resposta levou. São até quatro tentativas por família de IP. |
| `2` · Traceroute | Quais etapas do caminho (saltos) responderam enquanto o comando investigava a rota. |
| `3` · Informações do Sistema | Qual processador está em uso e quanto de memória e espaço em disco o sistema informa. |
| `4` · Informações de Rede | Quais endereços, saídas para outras redes (gateways) e servidores do serviço de resolução de nomes (DNS) estão configurados. |

IPv4 e IPv6 são duas famílias de endereços de rede. Ao informar um endereço IP literal, a ferramenta seleciona sua família. Para nomes como `example.test`, escolha IPv4, IPv6 ou Ambos. Enter usa Ambos.

### O que está planejado

O menu atual oferece os quatro diagnósticos acima. Testes de resolução DNS, HTTP/HTTPS e portas, diagnósticos guiados, relatórios, modernização visual do terminal e interface gráfica estão no planejamento. [Roadmap](ROADMAP.md)

## Resumos dos diagnósticos

O Ping mostra a saída do comando à medida que ela é recebida e apresenta um resumo em português. A saída técnica do Ping pode aparecer em inglês para manter o formato das métricas previsível. Os valores abaixo são sintéticos.

```text
IPv4
  Transmitidos: 4
  Recebidos: 4
  Perda: 0%
  RTT mínimo: 12,000 ms
  RTT médio: 13,000 ms
  RTT máximo: 14,000 ms
  mdev (desvio padrão populacional): 0,707 ms
  Resultado: Destino respondeu.

IPv6
  Transmitidos: 4
  Recebidos: 0
  Perda: 100%
  RTT: Indisponível
  Resultado: Nenhuma resposta ao Ping recebida durante o teste.
Resultado geral: Sucesso parcial.
```

- **Perda de pacotes** é a proporção de mensagens enviadas que não receberam resposta naquela amostra. Quatro mensagens enviadas e três respostas correspondem a 25% de perda.
- **RTT** é o tempo de ida e volta de uma mensagem até o destino, medido pelo Ping em milissegundos. O resumo pode mostrar o menor, o médio e o maior tempo observado. Compare medições do mesmo cenário, pois distância, rota e tipo de conexão influenciam o resultado.
- **mdev** mede o quanto os tempos de resposta variaram em torno da média. É o desvio padrão populacional reportado pelo `iputils` para aquela amostra. Outras ferramentas e contextos usam definições diferentes de variação de atraso.
- **Sucesso parcial** indica que uma família respondeu e a outra ficou sem resposta ou sem confirmação. No exemplo, o IPv4 respondeu e o IPv6 não respondeu à amostra.
- **Resultado inconclusivo** aparece quando as evidências são insuficientes ou inconsistentes. Valores ausentes aparecem como indisponíveis. Prazo excedido (timeout), cancelamento e erro de execução têm indicações próprias.

No Traceroute, **execução concluída** indica que o comando terminou. A chegada ao destino permanece indeterminada no resumo. Um salto sem resposta pode deixar de responder à consulta e ainda encaminhar o tráfego. [Contrato das evidências](docs/ARQUITETURA.md#contrato-de-evidências-do-ping)

## Requisitos

- Linux e Python 3.9 ou superior, com biblioteca padrão. Prefira um interpretador que receba atualizações de segurança do projeto Python ou da sua distribuição. [Compatibilidade com Python](docs/TESTES.md#compatibilidade-com-python)
- Bash e `readlink -e` (Coreutils) para o launcher. A execução direta com Python dispensa o launcher.
- Rede: `ip`, `ping` e `traceroute` ou `tracepath`. `resolvectl` é opcional. Se estiver ausente, a ferramenta lê `/etc/resolv.conf`.
- Sistema: `free` e `df`. Quando `lscpu` está ausente ou não informa o modelo, a ferramenta consulta `/proc/cpuinfo`.

| Comando | Debian/Ubuntu | Fedora/RHEL | Arch Linux |
| --- | --- | --- | --- |
| `ping` | `iputils-ping` | `iputils` | `iputils` |
| `ip` | `iproute2` | `iproute` | `iproute2` |
| `traceroute` | `traceroute` | `traceroute` | `traceroute` |

Para instalar **ferramentas de diagnóstico** durante o uso da aplicação, o Suporte Linux procura `apt-get`, `apt`, `dnf`, `yum` ou `pacman`, nessa ordem. Se identificar o pacote, pede confirmação antes de instalar, inclusive ao rodar como root. A confirmação aceita `s` ou `sim`, sem distinção de maiúsculas. Fora de root, a instalação autorizada requer `sudo`. O aplicativo usa `install -y` com APT, DNF e YUM, ou `-S --noconfirm` com Pacman. Se a instalação informar sucesso, o aplicativo verifica novamente a disponibilidade do comando e avisa se ele ainda estiver ausente.

O Suporte Linux solicita a instalação do pacote identificado. Ele não pede diretamente a atualização dos índices, a remoção de pacotes ou uma atualização geral do sistema. O gerenciador pode realizar operações adicionais conforme as dependências, configurações e políticas do ambiente.

### Compatibilidade validada

- **Validação funcional local:** Ubuntu, Ping e Traceroute em loopback IPv4 e IPv6, informações do sistema e da rede, redirecionamento e pseudoterminal.
- **Compatibilidade esperada:** Debian, Fedora/RHEL e Arch Linux, conforme disponibilidade dos comandos e pacotes. SSH real e as demais distribuições aguardam homologação funcional.
- **CI:** Python 3.9, 3.11 e 3.14 em runners Ubuntu, com testes Python, 36 verificações Bash e ShellCheck. Os testes usam processos locais controlados e simulam a instalação de pacotes. [Escopo dos testes](docs/TESTES.md)

## Instalação

Siga o [início rápido](#início-rápido) para clonar e executar. Se baixou o código-fonte de uma release, extraia o arquivo e execute `bash suporte.sh` na pasta extraída.

### Atualização e remoção

Em um clone, confira e guarde suas edições antes de trocar de versão. Substitua `TAG_DA_RELEASE` pela tag da versão estável escolhida na [página de releases](https://github.com/PauloNRocha/linux-suporte/releases).

```bash
git status --short
git fetch --tags origin
git switch --detach TAG_DA_RELEASE
bash suporte.sh
```

Se você baixou um arquivo da release, extraia a versão nova em outra pasta. Para remover a ferramenta, guarde suas edições e mova para a lixeira a pasta clonada ou extraída. Pacotes do sistema instalados com sua autorização ficam sob controle do gerenciador da distribuição e podem ser usados por outros programas.

## Uso

O launcher resolve links simbólicos e executa a aplicação Python. Se preferir, execute `python3 suporte.py` na pasta do projeto. `0`, `q` ou `Q` saem do menu. Ctrl+C ou SIGTERM encerram com código 130. Se a entrada terminar (EOF), o programa fecha normalmente.

Você pode informar um domínio, IP ou URL, inclusive `host:porta` e `[IPv6]:porta`. A ferramenta testa apenas o host. Caminho, consulta, fragmento e porta são descartados. Use IPv4 decimal convencional com quatro octetos sem zeros à esquerda. IPv6 comprimido, IPv4 embutido e identificador de interface (`%interface`) são aceitos conforme a validação. Nomes internos e internacionalizados dependem do resolvedor do sistema. [Regras e diferenças de paridade](docs/TESTES.md#matriz-de-paridade-v028-bash-versus-v050-python)

## Limites preservados e ajustes pontuais

- Um Ping sem resposta na amostra não prova que o destino está desligado. Um gateway ou servidor DNS listado não prova que o serviço está funcional.
- Os prazos são de 30 segundos por família para Ping e 180 para Traceroute ou tracepath. O resumo sinaliza uma interrupção e a saída parcial. A captura tem limite de 256 KiB por fluxo. Sob congestionamento, a apresentação pode perder fragmentos enquanto a supervisão e a limpeza continuam.
- `tracepath` é o substituto quando `traceroute` está ausente. A ferramenta mantém a indicação do erro ou do prazo excedido se `traceroute` chegou a ser executado.
- Para dados de rede e sistema, trate saídas como potencialmente privadas. Antes de compartilhar, substitua endereços internos, nomes de máquinas, usuários e caminhos locais por exemplos. Envie apenas o trecho necessário, sem credenciais, dados de clientes ou mapas da rede. [Orientações de contribuição](CONTRIBUTING.md#pedir-ajuda-e-relatar-problemas)

## Compatibilidade com Bash

A referência original v0.2.8 pode ser executada com `bash legacy/suporte-v0.2.8.sh`. Quem usa `source suporte.sh` continua recebendo a biblioteca Bash antiga, com `VERSION=0.2.8`, sem iniciar o menu ou alterar opções ou traps. Executar `bash suporte.sh` inicia a versão Python. Importar `suporte` ou `executor` preserva os handlers de sinais. O Bash histórico e sua suíte usam utilitários como `sed`, `awk` e `grep`.

## Fluxo de contribuição

Para pedir ajuda ou relatar um erro, use [Issues](https://github.com/PauloNRocha/linux-suporte/issues) com uma descrição do que aconteceu e um exemplo anonimizado. Se suspeitar de uma vulnerabilidade, siga a [política de segurança](SECURITY.md) para tratar o relato privadamente.

Para contribuir, consulte o [guia de contribuição](CONTRIBUTING.md), o [roteiro de testes](docs/TESTES.md) e a [arquitetura](docs/ARQUITETURA.md). O [changelog](CHANGELOG.md) registra mudanças e o [roadmap](ROADMAP.md) indica as próximas prioridades. As orientações para agentes estão em [AGENTS.md](AGENTS.md).

## Créditos

- Autor: Paulo Rocha.
- Desenvolvimento e migração para Python: ChatGPT (OpenAI) / Codex.
- Os créditos originais da v0.2.8 permanecem no arquivo Bash preservado.

## Licença

O projeto está licenciado sob a licença MIT. [LICENSE](LICENSE)
