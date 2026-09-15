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
- execução de Ping por família IP;
- consolidação do resultado de Ping preservando a regra de sucesso parcial.

O módulo não imprime mensagens, não solicita entrada do usuário e não decide detalhes de apresentação da CLI.

### `suporte.py`

Implementação principal da interface CLI e das partes ainda não extraídas para o núcleo. Atualmente concentra:

- validação e normalização de entradas;
- detecção e instalação opcional de dependências;
- apresentação e condução do Ping usando o resultado estruturado do núcleo;
- execução de Traceroute;
- coleta de informações de sistema e rede;
- menu interativo da CLI;
- tratamento de sinais e fluxo principal.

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
