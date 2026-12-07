# Arquitetura do Suporte Linux

Este documento registra a arquitetura atual e a direção técnica do projeto. Ele não descreve funcionalidades como concluídas antes de sua implementação.

## Objetivo arquitetural

Separar progressivamente a lógica de diagnóstico das interfaces de uso, mantendo a ferramenta simples e adequada tanto a execução local quanto a terminal remoto.

## Estrutura atual

### `executor.py`

Supervisiona comandos não interativos em uma sessão isolada, com prazos, cancelamento e captura limitada e entrega progressiva desacoplada. Não instala pacotes nem decide o significado diagnóstico dos códigos.

### `diagnostics.py`

Primeiro módulo do núcleo de diagnóstico independente de interface. Atualmente contém:

- modelo mínimo de resultado estruturado (`DiagnosticResult`);
- evidências estruturadas (`DiagnosticEvidence`);
- estados padronizados (`ok`, `warning`, `fail`, `error` e `skipped`);
- execução de Ping e de Traceroute/tracepath por família IP;
- consolidação dos resultados, preservando sucesso parcial e distinguindo execução de chegada ao destino.

O módulo não imprime mensagens, não solicita entrada do usuário e não decide detalhes de apresentação da CLI.

### `suporte.py`

Implementação principal da interface CLI e das partes ainda não extraídas para o núcleo. Atualmente concentra:

- extração e validação de destinos;
- detecção e instalação opcional de dependências;
- apresentação e condução de Ping e Traceroute usando os resultados estruturados do núcleo;
- coleta de informações de sistema e rede;
- menu interativo da CLI;
- tratamento de sinais e fluxo principal.

A CLI valida o destino extraído antes da seleção do protocolo. Para IPv4, exige quatro octetos decimais de 0 a 255, sem zeros à esquerda, inclusive na parte IPv4 de um IPv6. Grafias numéricas ambíguas são recusadas antes de chegar ao núcleo ou ao resolvedor. O núcleo recebe o host validado, com a grafia original, e continua independente da CLI.

### `suporte.sh`

Launcher Bash que resolve o caminho real, inclusive por links simbólicos, e verifica a presença dos arquivos da aplicação antes de carregar `python-bootstrap.sh`. Quando carregado com `source`, resolve e carrega somente a biblioteca Bash v0.2.8, preservando opções, traps e diretório do chamador.

### `python-bootstrap.sh`

Implementa a inicialização antes de depender do Python. Verifica `python3` e nomes versionados conhecidos com uma consulta a `sys.version_info`, com opções para ignorar configurações de inicialização do Python durante a consulta. Quando o Coreutils disponibiliza `timeout`, o limite da verificação é de cinco segundos, com mais um segundo para encerrar o processo. O launcher usa `exec` para repassar os argumentos ao interpretador validado e manter o comportamento de sinais da aplicação.

Em caso de falha, o auxiliar lê somente `ID` e `VERSION_ID`, priorizando `/etc/os-release`. Usa `/usr/lib/os-release` quando o primeiro estiver ausente. Os valores são lidos como dados. A instalação assistida exige Python ausente, distribuição e versão contempladas, gerenciador em diretório do sistema, entrada e saída em terminal e consentimento explícito. Gerenciadores, `sudo` e a consulta ao interpretador quando executada como root usam executáveis de diretórios do sistema. O checkout e o ambiente de uma sessão privilegiada devem ser confiáveis.

O auxiliar constrói a chamada por array. Fora de root, usa `sudo -l` para validar a autorização para o comando exato antes de executar o gerenciador. O Python é iniciado com a identidade original do launcher. O APT aborta se a transação propuser remoção. DNF e YUM são chamados com o processamento de obsoletos desabilitado. A configuração da máquina e dos repositórios continua sob controle do administrador. A saída original informa falhas ou recusas que o gerenciador reporte com o mesmo código. Depois do retorno bem-sucedido, o launcher verifica o interpretador outra vez. [Comportamento e códigos de saída](../README.md#preparar-o-python)

### `legacy/`

Contém a implementação Bash preservada como referência estável de compatibilidade.

### `tests/`

Contém testes Python e Bash, incluindo regressão, paridade com a implementação preservada, núcleo estruturado, launcher, sinais e TTY.

### `.github/workflows/`

Contém o CI executado pelo GitHub Actions.

## Princípios de arquitetura

### 1. Núcleo independente de interface

A lógica de diagnóstico não deve depender de menus, widgets ou detalhes de uma interface específica. A evolução do projeto deve facilitar reutilização por diferentes interfaces sem duplicar regras de negócio.

### 2. CLI como interface de primeira classe

A linha de comando deve continuar plenamente funcional para:

- SSH;
- servidores sem ambiente gráfico;
- automação e troubleshooting remoto;
- ambientes mínimos.

Uma interface gráfica futura será opcional e não substituirá a CLI.

### 3. Dependências mínimas

O núcleo deve priorizar a biblioteca padrão do Python. Dependências externas só devem ser adicionadas quando houver benefício claro que justifique custo de instalação, empacotamento e manutenção.

### 4. Execução segura de comandos

- Preferir `subprocess` com lista de argumentos.
- Evitar `shell=True`.
- Validar entradas antes de repassá-las a ferramentas externas.
- Nunca executar instalação ou ação privilegiada sem consentimento explícito.

### 5. Compatibilidade entre distribuições

A abstração de dependências e comandos deve considerar diferenças entre Debian/Ubuntu, Fedora/RHEL e Arch Linux sem espalhar condicionais desnecessárias pela interface.

### 6. Testabilidade

A lógica deve permitir mocks e testes isolados. Diagnósticos de rede, instalações e alterações do sistema não devem ser executados durante testes unitários.

## Resultados estruturados

Diagnósticos extraídos para o núcleo devem retornar dados estruturados em vez de depender de texto impresso pela interface.

O modelo inicial usa cinco estados:

- `ok`: a verificação atingiu o resultado esperado;
- `warning`: resultado utilizável que merece atenção;
- `fail`: a verificação foi executada, mas a condição testada falhou;
- `error`: a própria execução do diagnóstico não pôde ser concluída corretamente;
- `skipped`: a verificação não foi executada.

Nem todo diagnóstico precisa usar todos os estados desde o início. A distinção entre falha observada e erro de execução deve ser preservada para evitar conclusões incorretas em relatórios e fluxos guiados.

### Contrato de evidências do Ping

`ping_check(host, family, runner)` recebe um host já validado e família 4 ou 6. O runner recebe argv e devolve `ExecutionResult` ou um `CompletedProcess` com texto capturado. `DiagnosticEvidence.details` preserva host solicitado, família, argv, código real, estado da execução, duração em segundos quando fornecida pelo executor e causa técnica. O resultado original do executor continua em `execution`. Para um adaptador legado, os fluxos textuais ficam em `stdout` e `stderr`. A propriedade `condition` descreve a observação diagnóstica da família.

`ping_metrics.py` interpreta o rodapé da saída padrão. A CLI só formata a evidência. As contagens são inteiras. Perda e RTT são `Decimal` e preservam a precisão publicada pela ferramenta. RTT é medido em milissegundos. O campo `mdev` representa o desvio padrão populacional informado pelo iputils. Duplicatas e erros são contagens distintas quando aparecem explicitamente. Duplicatas não integram o cálculo de perda, embora suas medições possam integrar o RTT do iputils. `None` representa um valor indisponível, e zero é uma medição válida.

O endereço da família só é preenchido quando há literal correspondente no cabeçalho. `reported_address` conserva o literal do cabeçalho mesmo se ele divergir da família solicitada. Aviso de origem diferente ou divergência da família ativa `address_conflict`. O resumo distingue o endereço informado pelo comando da origem indeterminada. Mensagens ICMP de erro são preservadas na saída e nos totais reportados. A ausência de resposta refere-se a Echo Reply. O total recebido vem do rodapé, sem contar linhas de erro ou deduzir quatro transmissões de `-c 4`. O parser reconhece os rótulos do iputils em C e português do Brasil e os campos comuns de rodapés exemplificados de BusyBox e GNU inetutils. A quarta medida GNU `stddev` não é publicada como mdev. A cobertura de formatos alternativos não certifica seus binários ou opções. JSON opcional de versões recentes não é requisito.

`packet_state`, `rtt_state` e `availability` distinguem valor conhecido, indisponível, parcial, formato não reconhecido e valor inválido. O parser verifica faixas, ordem de RTT e igualdade aproximada da perda com as contagens, considerando precisão publicada, arredondamento e truncamento inteiro nos formatos alternativos. Em captura incompleta, conserva somente linhas terminadas e marca os dados parciais. Estatísticas ausentes, valores contraditórios e aviso explícito de endereço diferente permanecem na evidência. Perda de apresentação não altera a validade da captura. [Manual do iputils](https://man7.org/linux/man-pages/man8/ping.8.html) · [Fonte das estatísticas do iputils 20250605](https://sources.debian.org/src/iputils/3:20250605-1/ping/ping_common.c) · [Tradução pt_BR](https://raw.githubusercontent.com/iputils/iputils/20250605/po/pt_BR.po).

Na CLI, apenas o subprocesso Ping recebe uma cópia do ambiente com `LC_MESSAGES=C` e `LC_NUMERIC=C`. O valor efetivo das demais categorias é mantido quando há `LC_ALL`. A categoria de caracteres e os argumentos do destino são preservados para não alterar o tratamento de nomes internacionalizados. A saída técnica do Ping pode aparecer em inglês, com o resumo em português. Os demais diagnósticos e a instalação interativa conservam o ambiente herdado. [Precedência de localidade no Linux](https://man7.org/linux/man-pages/man7/locale.7.html).

### Condições e consolidação

Retorno normal 0, com recepção comprovada por evidências válidas e consistentes, indica resposta e pode coexistir com perda. Retorno normal 1, com transmissão comprovada, zero respostas e evidências consistentes, indica ausência de resposta naquela amostra. Na execução normal, `availability=invalid` produz condição inconclusiva e preserva os campos válidos. RTT indisponível é esperado quando nenhuma resposta chega e pode coexistir com uma classificação sustentada por contagens válidas. Timeout, cancelamento, falha de inicialização e erro de execução têm precedência e conservam suas causas. O código real fica disponível para consumidores técnicos.

O agregado expõe `outcome`, famílias solicitadas, executadas e não executadas, evidência de cada família, motivo de interrupção e `complete`. Este último indica que todas as famílias solicitadas tiveram um processo executado e que a bateria não foi cancelada. A qualidade dos dados permanece nos estados individuais. `details["families"]` conserva as famílias que têm evidência. Um cancelamento impede novas execuções, tem precedência sobre o agregado e preserva as respostas anteriores. A CLI mostra o resumo disponível e mantém código 130 ao sair por SIGINT ou SIGTERM.

| IPv4 | IPv6 | Ping agregado |
| --- | --- | --- |
| Respondeu | Respondeu | Sucesso integral |
| Respondeu | Sem resposta, timeout ou erro | Sucesso parcial |
| Sem resposta | Sem resposta | Nenhuma resposta |
| Sem resposta | Erro | Inconclusivo |
| Timeout ou erro | Timeout ou erro | Inconclusivo |
| Cancelado | Não executado | Cancelado |
| Respondeu | Cancelado | Cancelado, com a resposta anterior preservada |

O status amplo agora é `warning` para sucesso parcial e `skipped` para cancelamento, inclusive após uma resposta. Consumidores devem preferir `outcome` para a classificação da bateria e `condition` por família. Um processo inexistente não ganha código sintético de retorno. Uma bateria sem famílias retorna `not_run`.

### Contrato de Traceroute e tracepath

`trace_check(host, family, runner, command_exists)` mantém prioridade de Traceroute. Usa tracepath somente quando Traceroute está ausente. Erro, timeout e cancelamento mantêm a evidência de execução sem novas tentativas automáticas. A consolidação distingue conclusão, conclusão parcial, timeout, erro, cancelamento e ausência de execução. `destination_reached` permanece `None`. O resumo informa que a chegada é indeterminada. A interpretação de saltos e a saúde de roteadores ficam fora deste contrato. [Traceroute](https://man7.org/linux/man-pages/man8/traceroute.8.html) · [tracepath](https://man7.org/linux/man-pages/man8/tracepath.8.html).

As coletas de sistema e rede apresentam valores e configurações encontrados. Gateways e servidores DNS configurados não constituem testes de acessibilidade ou resolução.

## Executor de comandos

### Contrato e prazos

`execute(argv, timeout=..., cancellation=..., on_output=..., env=...)` executa argv sem shell e com stdin fechado para o diagnóstico. `ExecutionResult` contém argumentos, estado, código real ou `None`, sinal derivado de código negativo, início em segundos Unix, duração monotônica, prazo configurado, exceção, causa de cancelamento, stdout, stderr, truncamento por fluxo, indicador de saída parcial, estado da apresentação e evidência da limpeza.

| Estado | Significado |
| --- | --- |
| `completed` | Processo concluiu com código real, inclusive não zero |
| `timeout` | O processo excedeu seu prazo |
| `cancelled` | Houve pedido cooperativo de cancelamento |
| `start_error` | A inicialização falhou. Nenhum código do processo é inventado |
| `signaled` | O processo terminou por sinal antes de timeout ou cancelamento |
| `error` | Falha de supervisão, dos fluxos ou limpeza incompleta após conclusão aparente |

`cleanup` é independente do motivo da execução. Registra SIGTERM/SIGKILL enviados, recuperação do filho direto, presença observada de membros vivos no grupo e erros de limpeza. Falhas de inicialização e cancelamentos prévios ao spawn não têm limpeza. Se o cancelamento chegar durante a limpeza de um timeout, o resultado conserva `timeout` e registra a causa do pedido. A CLI sai com código 130.

| Operação | Prazo |
| --- | ---: |
| Limpeza de terminal | 3 s |
| CPU, memória, IP e DNS configurado | 10 s cada |
| Disco | 15 s por invocação |
| Ping | 30 s por família |
| Traceroute e tracepath | 180 s por família |

A aplicação centraliza os valores em `COMMAND_TIMEOUTS`. Ping usa as quatro tentativas existentes, com margem para resolução e espera por resposta. Rastreadores podem percorrer até 30 saltos por padrão e podem aguardar respostas e nomes por salto. O limite externo evita depender da combinação de opções disponível em cada distribuição. Os comandos só de coleta têm prazos menores. Em dual stack, a soma nominal é 60 s no Ping ou 360 s no Traceroute. A coleta de rede tem até cinco comandos de 10 s. O disco pode chegar a 30 s quando um retorno normal não zero aciona o fallback. Um timeout de disco não aciona nova tentativa sobre uma montagem possivelmente bloqueada. Some até 0,8 s de tolerância de drenagem e limpeza por comando, além dos limites operacionais abaixo. [Ping](https://manpages.debian.org/trixie/iputils-ping/ping.8.en.html) · [Traceroute](https://man7.org/linux/man-pages/man8/traceroute.8.html) · [tracepath](https://man7.org/linux/man-pages/man8/tracepath.8.html)

### Processos, cancelamento e captura

`Popen(start_new_session=True)` cria uma sessão cujo PGID é o PID do filho. `waitid(WNOWAIT)` observa o término sem liberar esse identificador. O executor tem a posse exclusiva do wait do filho. A limpeza sinaliza somente esse grupo, com SIGTERM e até 300 ms de tolerância. Se ainda houver membros visíveis ou o estado for desconhecido, escalona para SIGKILL e observa por até 500 ms. O wait que recupera o filho ocorre após o último sinal ao grupo. `ESRCH` indica grupo ausente. Erros de permissão ficam na evidência. Se outro código já recuperou o líder, o executor interrompe a sinalização. [Sessões](https://man7.org/linux/man-pages/man2/setsid.2.html) · [Grupos](https://man7.org/linux/man-pages/man2/setpgid.2.html) · [Sinais para grupos](https://man7.org/linux/man-pages/man2/kill.2.html) · [waitid](https://man7.org/linux/man-pages/man2/waitid.2.html)

Durante um diagnóstico, os handlers de SIGINT e SIGTERM da CLI registram o primeiro pedido em `Cancellation`. O executor conduz a limpeza com seus prazos mesmo com sinais repetidos. O resultado indica quando a limpeza fica sem confirmação. A CLI encerra com 130 após a supervisão. Fora da execução supervisionada, preserva seu tratamento anterior. Importar módulos não instala handlers. Um integrador deve cooperar pelo token e manter a posse exclusiva de espera, com SIGCHLD em modo que permita recuperar o filho. [Sinais no Python 3.9](https://docs.python.org/3.9/library/signal.html)

Seletores multiplexam os pipes não bloqueantes em blocos de até 64 KiB. A captura retém os primeiros 256 KiB de cada fluxo, em memória, e substitui bytes inválidos pela codificação da localidade. O indicador de saída parcial cobre interrupções ou drenagem incompleta. Coletas de CPU, disco, IP e rotas interpretam stdout completo e sem truncamento. [Subprocessos](https://docs.python.org/3.9/library/subprocess.html) · [Seletores](https://docs.python.org/3/library/selectors.html) · [Pipes](https://man7.org/linux/man-pages/man7/pipe.7.html)

### Apresentação progressiva

A supervisão só oferece eventos a uma fila limitada a oito fragmentos de até 64 KiB de entrada, mais um em voo. Um consumidor daemon de cada vez no processo entrega os eventos em ordem, inclusive dentro de cada fluxo. Ao saturar, a fila descarta novos fragmentos. A entrega tem até 50 ms para terminar após a supervisão. Ao fim desse prazo, eventos enfileirados são descartados. Um callback já iniciado pode permanecer em voo e terminar depois. Enquanto ele estiver bloqueado, outras execuções seguem com captura e supervisão e registram o descarte da apresentação. O supervisor continua observando timeout e cancelamento. A fila de apresentação tem limite próprio, independente da retenção das evidências.

`presentation` informa quais fluxos foram solicitados, descartes por fluxo, erros de escrita e eventual fragmento já em voo. `complete` nesse objeto se refere à entrega dos fluxos solicitados. Os indicadores de truncamento e parcialidade em `ExecutionResult` continuam ligados à captura. Um erro de apresentação pode coexistir com processo concluído e evidência completa.

A CLI usa descritores privados não bloqueantes para pipes e terminais e escrita sem bloqueio em sockets, sem mudar `O_NONBLOCK` dos descritores herdados. Ao encontrar contrapressão, contabiliza o descarte do fragmento ou do trecho restante. Um arquivo regular ou driver ainda pode ficar bloqueado no kernel, e um callback externo pode retardar sua própria escrita. O executor nunca espera indefinidamente por essa entrega. Mensagens ou o menu da CLI ainda dependem de um canal disponível.

Dentro da bateria, os anúncios por família e o resumo reutilizam a escrita de melhor esforço para manter o cancelamento responsivo. Cada resumo tem uma tentativa de escrita. Se for parcial ou recusada, a CLI tenta avisar primeiro pelo stderr. A perda de apresentação do resumo não altera a evidência acumulada nem seus indicadores de captura.

### Observação e recuperação

A inspeção confirma a correspondência dos PIDs de `/proc` e considera opções de montagem que podem ocultar processos. Estado negado ou malformado em uma entrada é verificado por grupo com `getpgid` quando os PIDs são comparáveis. Entradas confirmadas de outro grupo ou já desaparecidas não afetam a observação. A inspeção produz `active`, `absent_observed`, `unknown` ou `inspection_error`. `CleanupResult.complete` exige recuperação do filho direto, ausência observada no grupo original e ausência de erro registrado. Uma restrição de visibilidade pode deixar a limpeza sem confirmação enquanto o retorno normal do comando permanece disponível. Erro de inspeção ou de supervisão é evidência de falha. A leitura de `/proc` é uma observação pontual, sujeita a corridas. Os sinais continuam restritos ao grupo do líder reservado e não são derivados dos PIDs enumerados. [procfs](https://man7.org/linux/man-pages/man5/proc.5.html) · [Campos de stat](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html) · [Namespaces de PID](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html)

A recuperação do filho direto ocorre em todos os caminhos da limpeza com tentativa de `waitpid(pid, WNOHANG)` após o último sinal. A estrutura distingue `reaped`, `already_reaped`, `ownership_lost`, `delegated`, `pending` e `unconfirmed`. Se o filho ainda estiver ativo ou a espera falhar, um único coletor daemon pode acompanhar até 64 filhos próprios. Ao atingir o limite ou falhar a inicialização do coletor, o executor faz uma última sondagem não bloqueante e registra a pendência. `ECHILD` não gera retorno sintético. Erros originais e falhas de fechamento são preservados. [waitpid](https://man7.org/linux/man-pages/man2/waitpid.2.html)

O grupo original não abrange descendentes que mudem de grupo ou sessão. Privilégios e visibilidade podem impedir confirmação. Pipes herdados por processos fora do grupo podem levar a saída parcial. O prazo não interrompe uma criação bloqueada no kernel, e o término de um processo em estado D pode ser adiado. [Estados de processo](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html)

A instalação consentida continua pelo caminho interativo de `subprocess.run` com os descritores e grupo herdados. O executor de diagnósticos não aplica sua política de timeout, captura ou escalonamento a instaladores e sudo. A detecção de gerenciador, o consentimento, os argumentos e a verificação posterior permanecem na CLI.

## Direção planejada

A estrutura abaixo representa a direção desejada e ainda não corresponde necessariamente a diretórios existentes:

```text
núcleo de diagnóstico
├── rede
├── dns
├── http
├── portas
└── sistema
        │
        ├── CLI
        ├── fluxos guiados
        ├── relatórios
        └── GUI opcional
```

O objetivo é que cada diagnóstico possua uma única implementação reutilizável. A extração deve ser progressiva: comportamentos existentes são movidos para o núcleo sem exigir uma reescrita ampla da aplicação.

## Gerenciamento de ambiente e dependências

O planejamento prevê uma inspeção inicial rápida, local e somente de leitura. Ela deve identificar distribuição e versão por `/etc/os-release`, arquitetura, versão do Python, gerenciador e privilégios disponíveis. Para os diagnósticos implementados, deve identificar ferramentas necessárias, alternativas e capacidades verificáveis. As funções independentes devem continuar disponíveis quando outra função tiver uma dependência ausente.

A disponibilidade pode ser apresentada como **comando encontrado**, **ferramenta alternativa disponível** ou **comando ausente**. Uma verificação de capacidade deve distinguir **funcionamento validado**, **funcionamento ainda não verificado**, **permissão insuficiente** e **falha de execução**. Encontrar o executável é evidência de disponibilidade. A capacidade depende de uma verificação pertinente.

A proposta separa responsabilidades. A identificação do ambiente reúne os dados locais. O gerenciamento de dependências mapeia e verifica pré-requisitos e prepara instalações consentidas. O executor controla processos e captura seus resultados. O núcleo interpreta evidências, e as interfaces de linha de comando (CLI), visual de terminal (TUI) e gráfica (GUI) apresentam o resultado e coletam consentimento. Uma área de dependências poderá apresentar as ferramentas e a transação prevista conforme as [diretrizes de instalação](../ROADMAP.md#gerenciamento-de-ambiente-e-dependências). O instalador atual permanece na CLI.

## Diagnóstico guiado

Fluxos guiados devem ser construídos sobre os mesmos diagnósticos individuais. Eles podem coordenar múltiplos testes e apresentar próximos passos, mas não devem esconder resultados importantes nem criar uma segunda implementação das mesmas verificações.

A correlação inicial deve ser determinística e baseada em evidências observáveis. Para as mesmas entradas e resultados de testes, o motor deve produzir a mesma conclusão.

Exemplo conceitual:

```text
gateway responde + IP externo responde + DNS falha
→ conectividade IP disponível; investigar resolução de nomes
```

Essa abordagem permite testar regras de diagnóstico de forma isolada, operar offline e explicar ao usuário quais evidências levaram à indicação apresentada.

IA/LLM não deve ser requisito para o funcionamento do diagnóstico. Qualquer uso futuro desse tipo de recurso deve ser opcional e passar por decisão arquitetural explícita.

## Relatórios

A geração de relatórios deve consumir resultados estruturados dos diagnósticos em vez de capturar texto da interface. Isso permite manter saída de terminal, relatórios e futuras interfaces consistentes.

Devem ser previstos pelo menos dois níveis de apresentação:

- resumo interpretável, com estado dos testes e possíveis próximos passos;
- detalhes técnicos, preservando os dados necessários para investigação.

Quando houver exportação compartilhável, deve ser possível sanitizar dados que não sejam necessários ao diagnóstico.

## Evolução visual da CLI

Decisão de direção registrada em 15/09/2026: adotar como referência visual o protótipo de terminal apresentado pelo mantenedor, com evolução incremental. Esta seção descreve trabalho planejado. A apresentação atual utiliza um menu numerado.

O mesmo fluxo deve permitir que uma pessoa iniciante entenda a verificação, uma equipe de suporte reúna evidências e um especialista consulte detalhes. A apresentação deve começar pelo propósito e pelo resultado e explicar o significado e os próximos passos sustentados pelas evidências. A saída técnica e os conceitos, como RTT (tempo de ida e volta) e mdev (dispersão em relação à média), devem continuar acessíveis. A interface deve indicar quando um resultado é inconclusivo.

A referência organiza a tela em cabeçalho com nome e versão, menu numerado com destaque, parâmetros do teste, saída técnica, resumo e rodapé de atalhos. É uma orientação de hierarquia e legibilidade; não exige reproduzir exatamente a arte, as dimensões, os textos ou os recursos ilustrados no protótipo.

### Primeira etapa: apresentação sem mudar a interação

- Cabeçalho compacto, seções identificáveis e cores discretas.
- Preservar números e Enter para navegação, saída técnica e retorno ao menu.
- Indicar atalhos de acordo com o contexto; não transformar silenciosamente `q` em cancelamento no campo de host.
- Adaptar a organização à largura do terminal: blocos empilhados em janelas estreitas; painéis lado a lado somente quando houver espaço.
- Manter uma saída simples e legível sem cores ou caracteres de moldura quando o ambiente não os suportar, incluindo saída redirecionada.
- Validar terminal local, SSH, janelas estreitas e interrupção sem exigir ambiente gráfico.

### Segunda etapa: resumo alimentado pelo núcleo

O resumo textual da v0.5.0 consome evidências de pacotes, perda e RTT do núcleo. Um painel futuro poderá reutilizar esses campos e preservar as mesmas condições e limitações do resultado.

A apresentação deve respeitar os limites de cada evidência:

- Ping respondido permite informar que o destino respondeu naquela família, sem concluir que a conectividade funciona normalmente em todos os aspectos.
- Gateway e DNS coletados devem aparecer como configurados, sem `[OK]` que sugira funcionamento já testado.
- RTT deve ser apresentado como medição, sem um limite universal de “latência ideal”.
- Conclusão da execução de Traceroute deve ser visualmente distinguível de confirmação de chegada ao destino; avaliar apresentação neutra para evitar ambiguidade do marcador `[OK]`.
- Itens do protótipo ainda não implementados não entram no menu. Um teste individual de DNS continua distinto de um diagnóstico aprofundado de DNS.
- Cabeçalhos e rodapés devem usar a versão real da aplicação, não a versão ilustrativa do protótipo.

### Interação avançada e dependências

Navegação por setas, campos editáveis e seletores visuais de protocolo ficam para avaliação posterior, sem versão definida. Não há escolha de biblioteca de interface de terminal nesta decisão. Qualquer adoção deve justificar a necessidade, preservar o uso simples em SSH e ambientes mínimos e evitar um framework genérico sem benefício concreto.

As prioridades e dependências estão no [roadmap](../ROADMAP.md). A interface gráfica opcional continua sendo uma direção separada.

## Interface gráfica

PySide6 é a opção atualmente considerada para uma GUI futura. Sua adoção deve ocorrer somente quando o núcleo estiver suficientemente desacoplado para evitar duplicação de lógica e sem comprometer o uso headless.

## Compatibilidade legada

A referência Bash v0.2.8 permanece preservada enquanto for útil para testes de paridade e compatibilidade. Alterações futuras devem evitar modificar silenciosamente esse artefato histórico.

## Decisões que exigem revisão explícita

Antes de introduzir qualquer um dos itens abaixo, deve haver discussão técnica e registro da decisão:

- dependência obrigatória de terceiros no núcleo;
- abandono de suporte a uma versão de Python já documentada;
- remoção da CLI;
- alteração do comportamento de instalação de pacotes;
- telemetria ou comunicação remota automática;
- IA/LLM como dependência ou motor obrigatório de diagnóstico;
- execução automática de correções que modifiquem o sistema.
