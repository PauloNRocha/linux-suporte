# Arquitetura do Suporte Linux

Este documento registra a arquitetura atual e a direção técnica do projeto. Ele não descreve funcionalidades como concluídas antes de sua implementação.

## Objetivo arquitetural

Separar progressivamente a lógica de diagnóstico das interfaces de uso, mantendo a ferramenta simples e adequada tanto a execução local quanto a terminal remoto.

## Estrutura atual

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

Launcher Bash responsável por localizar a implementação Python e iniciá-la. Quando carregado com `source`, preserva a compatibilidade com a biblioteca Bash v0.2.8.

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

### Contrato do Ping e do executor

`ping_check(host, family, runner)` recebe um host já validado e família `4` ou `6`. O chamador mantém a responsabilidade pela validação, pela seleção de famílias e pelo consentimento para instalar dependências. O núcleo não instala pacotes nem solicita entrada.

O contrato de `runner(args)` é pequeno e usa a biblioteca padrão:

- recebe uma lista de argumentos, executada sem shell;
- devolve `subprocess.CompletedProcess`, com `returncode` inteiro e `stderr` como texto ou `None` quando não houver mensagem;
- preserva o código e a mensagem do processo, sem `check=True` transformar retornos não zero em exceção;
- converte falhas locais `OSError`, como `FileNotFoundError` e `PermissionError`, em resultado com código `127` e `stderr` contendo o tipo e a mensagem original da exceção;
- deixa interrupções e erros de programação propagarem. O núcleo não captura exceções do executor e não transforma falhas de contrato em conclusões de conectividade.

O código `127` nas falhas locais é uma convenção do adaptador do projeto, não um retorno inventado do `iputils ping`. Na CLI, `_run_ping_command` e `run_command` já cumprem esse contrato. Um novo consumidor deve fornecer um adaptador equivalente; passar `subprocess.run` diretamente não garante captura de `stderr` nem conversão das exceções locais.

A evidência de Ping interpreta retorno `0` como `ok`, `1` como `fail` e os demais como `error`. No erro, conserva a causa disponível em `details["error_message"]`. O agregado mantém sucesso parcial quando alguma família responde, sem descartar as evidências individuais.

`summarize_ping` consolida evidências produzidas por `ping_check`. Sem evidências, retorna `skipped`, resumo “Nenhum teste de ping foi executado”, evidências vazias e nenhuma família. Da mesma forma, `run_ping` com iterável vazio de famílias retorna `skipped` e não chama o executor. Ausência de execução não é ausência de resposta. A CLI atual seleciona ao menos uma família e mantém seu fluxo.

Referências: [Python — subprocess e CompletedProcess](https://docs.python.org/3/library/subprocess.html), [iputils ping — códigos de saída](https://manpages.debian.org/trixie/iputils-ping/ping.8.en.html#EXIT_STATUS).

### Contrato de Traceroute/tracepath

`trace_check(host, family, runner, command_exists)` recebe o mesmo host já validado, família `4`/`6` e contrato de executor do Ping. O detector injetado `command_exists(name)` informa a disponibilidade das ferramentas: `traceroute` tem prioridade; `tracepath` é escolhido somente na ausência dele. Retorno não zero não aciona fallback nem repetição automática. A instalação opcional continua sob responsabilidade da CLI, com consentimento.

A evidência contém host, família, ferramenta (`tool`), argumentos (`command`), código (`returncode`) e `destination_reached`. Este último permanece `None`: esta etapa não interpreta os saltos e não determina chegada ao destino. A saída normal continua no terminal durante a execução; o adaptador captura `stderr` e o reapresenta, preservando sua mensagem na evidência em caso de erro. Os saltos ainda não são armazenados como dados estruturados.

| Condição | Estado | Limite da conclusão |
| --- | --- | --- |
| Comando retorna zero | `ok` | Execução encerrada com retorno zero; não comprova destino alcançado, resposta de saltos ou saúde da rota |
| Comando retorna valor não zero | `error` | Execução terminou com retorno não zero; preservar código e causa disponível, sem inferir falta de conectividade |
| Falha local normalizada pelo executor | `error` | Preservar código 127 e tipo/mensagem da exceção |
| Nenhuma ferramenta disponível | `error` | Diagnóstico solicitado não pôde iniciar; ferramenta e retorno são `None`, comando vazio, motivo explícito |
| Nenhuma família/evidência solicitada | `skipped` | Nenhum teste executado; não consultar ferramentas nem executar comandos |

`summarize_trace` recebe evidências de `trace_check`. Mantém `ok` agregado quando ao menos uma execução retorna zero, conservando os erros das outras famílias. A CLI apresenta “Execução do traceroute concluída” e mantém avisos individuais. `run_trace` executa todas as famílias solicitadas e devolve o agregado, sem interface.

A classificação de Traceroute não reutiliza a regra `1 = nenhuma resposta` do Ping. As ferramentas não oferecem essa mesma semântica: por exemplo, o código do iputils tracepath encerra com zero após atingir o limite de saltos. `fail` e `warning` não são inferidos a partir do texto nesta extração. Interpretar respostas de saltos e chegada ao destino exige um contrato posterior, com fontes e testes específicos.

Referências consultadas em 15/09/2026: [manual do Traceroute no Debian](https://manpages.debian.org/trixie/traceroute/traceroute.1.en.html), [manual do tracepath no Debian](https://manpages.debian.org/trixie/iputils-tracepath/tracepath.8.en.html), [implementação upstream de tracepath](https://github.com/iputils/iputils/blob/master/tracepath.c).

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

A referência organiza a tela em cabeçalho com nome e versão, menu numerado com destaque, parâmetros do teste, saída técnica, resumo e rodapé de atalhos. É uma orientação de hierarquia e legibilidade; não exige reproduzir exatamente a arte, as dimensões, os textos ou os recursos ilustrados no protótipo.

### Primeira etapa: apresentação sem mudar a interação

- Cabeçalho compacto, seções identificáveis e cores discretas.
- Preservar números e Enter para navegação, saída técnica e retorno ao menu.
- Indicar atalhos de acordo com o contexto; não transformar silenciosamente `q` em cancelamento no campo de host.
- Adaptar a organização à largura do terminal: blocos empilhados em janelas estreitas; painéis lado a lado somente quando houver espaço.
- Manter uma saída simples e legível sem cores ou caracteres de moldura quando o ambiente não os suportar, incluindo saída redirecionada.
- Validar terminal local, SSH, janelas estreitas e interrupção sem exigir ambiente gráfico.

### Segunda etapa: resumo alimentado pelo núcleo

O resumo deve consumir evidências estruturadas produzidas pelo mesmo núcleo usado pela CLI e por futuros relatórios ou interfaces. Quantidade de pacotes, perda e RTT do Ping ainda precisam ser extraídos e testados no núcleo antes de aparecerem em um painel resumido. A interface não deve interpretar a saída bruta dos comandos para criar uma segunda lógica de diagnóstico.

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
