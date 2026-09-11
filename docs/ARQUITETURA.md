# Arquitetura do Suporte Linux

Este documento registra a arquitetura atual e a direção técnica do projeto. Ele não descreve funcionalidades como concluídas antes de sua implementação.

## Objetivo arquitetural

Separar progressivamente a lógica de diagnóstico das interfaces de uso, mantendo a ferramenta simples e adequada tanto a execução local quanto a terminal remoto.

## Estrutura atual

### `suporte.py`

Implementação principal em Python. Atualmente concentra:

- validação e normalização de entradas;
- detecção e instalação opcional de dependências;
- execução de Ping e Traceroute;
- coleta de informações de sistema e rede;
- menu interativo da CLI;
- tratamento de sinais e fluxo principal.

### `suporte.sh`

Launcher Bash responsável por localizar a implementação Python e iniciá-la. Quando carregado com `source`, preserva a compatibilidade com a biblioteca Bash v0.2.8.

### `legacy/`

Contém a implementação Bash preservada como referência estável de compatibilidade.

### `tests/`

Contém testes Python e Bash, incluindo regressão, paridade com a implementação preservada, launcher, sinais e TTY.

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

O objetivo é que cada diagnóstico possua uma única implementação reutilizável.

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
