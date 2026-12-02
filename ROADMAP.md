# Roadmap — Suporte Linux

O roadmap organiza o trabalho por objetivo, maturidade e dependência técnica. A ordem pode mudar conforme uso, investigação e validação. As versões são definidas pelas entregas realizadas, conforme a [política de versionamento](CONTRIBUTING.md#versionamento-e-changelog).

## Visão do produto

O objetivo do projeto não é apenas reunir comandos Linux em um menu.

A direção desejada é transformar sintomas relatados pelo usuário em diagnósticos reproduzíveis e compreensíveis, mantendo os dados técnicos disponíveis para quem precisar aprofundar a análise.

Em vez de exigir que o usuário saiba qual comando executar primeiro, a ferramenta deve evoluir para conduzir verificações, correlacionar resultados e indicar próximos passos com base em evidências.

## Princípios do roadmap

- Manter a ferramenta simples e útil para suporte técnico.
- Priorizar diagnósticos reproduzíveis e saídas fáceis de interpretar.
- Preservar a CLI como interface de primeira classe para terminal, SSH e ambientes sem interface gráfica.
- Manter a lógica de diagnóstico desacoplada das interfaces.
- Evitar dependências externas quando não trouxerem benefício claro.
- Evoluir com testes automatizados antes de ampliar escopo.
- Preferir regras determinísticas e testáveis para correlação de resultados.
- Preservar testes individuais mesmo quando existirem fluxos automatizados mais completos.
- Permitir aprofundar uma categoria sem obrigar o usuário a executar um diagnóstico completo.

## Funcionalidades publicadas até a v0.4.0

A implementação principal está em Python, com compatibilidade preservada com a referência Bash v0.2.8. O projeto já possui:

- Ping IPv4 e IPv6 integrado ao núcleo estruturado de diagnóstico;
- resultados e evidências estruturados para Ping, distinguindo sucesso, ausência de resposta, erro e teste não executado;
- Traceroute/tracepath integrado ao núcleo estruturado, com fallback por ausência e evidências de execução, sem inferir chegada ao destino;
- informações de sistema e rede;
- executor reutilizável com prazos por diagnóstico, cancelamento cooperativo e supervisão de grupos de processos;
- captura limitada de stdout e stderr, evidência de limpeza e apresentação progressiva com indicação de descarte;
- validação de destinos em URLs, com IPv4 decimal convencional também em endereços IPv6 com parte IPv4;
- tratamento de dependências e instalação opcional mediante consentimento;
- testes automatizados Python e Bash, com validação individual da sintaxe dos scripts;
- CI com GitHub Actions em Python 3.9, 3.11 e 3.14 e verificação do launcher com ShellCheck;
- launcher Bash e referência legada preservada.

## Prioridades e dependências

| Prioridade | Objetivo | Critério ou dependência |
| --- | --- | --- |
| Próxima | Estruturar evidências e métricas dos diagnósticos | Consolidar resultados, métricas de Ping e distinções entre sucesso integral, parcial, resultado inconclusivo e cancelamento |
| Após consolidar as métricas | Modernizar a apresentação da CLI | Contratos estáveis, testes de IPv4/IPv6 e uso por SSH |
| Conforme a maturidade | Expandir diagnósticos individuais e por categoria | Ferramentas disponíveis, evidências testáveis e consentimento explícito |
| Após consolidar as evidências | Correlacionar resultados, guiar a investigação e gerar relatórios | Resultados estruturados e regras determinísticas |
| Conforme necessidade de distribuição | Simplificar instalação e ampliar homologação | Matriz real de distribuições e requisitos documentados |
| Experimental | Avaliar GUI opcional e interações avançadas | Núcleo reutilizável e CLI plenamente utilizável |

## Estabilização e qualidade

- Corrigir defeitos reproduzidos, registrar regressões e reduzir testes intermitentes.
- Validar limites de execução, cancelamento, sinais e limpeza de processos por diagnóstico, incluindo homologação em outras distribuições e SSH autorizado.
- Manter CI, documentação, evidência de validação e política de versão alinhados.

## Evolução do núcleo de diagnóstico

- Separar progressivamente interface, execução, diagnóstico e apresentação.
- Estender os resultados estruturados a outros diagnósticos e modelar pacotes, perda e RTT de Ping antes de exibi-los no resumo.
- Distinguir medição, falha do teste, erro de execução e falta de evidência. Preservar a paridade IPv4/IPv6 e a saída técnica.

## Modernização da CLI

- Começar por cabeçalho, seções, parâmetros e atalhos contextuais, mantendo menu numerado e Enter.
- Recuperar e revisar os protótipos visuais originais ao iniciar a modernização.
- Preservar a saída simples em SSH, com entrada e saída redirecionadas e em terminais estreitos.
- Apresentar resumo por família ao lado ou abaixo da saída técnica quando as métricas estiverem disponíveis no núcleo. Diferenciar execução concluída de chegada ao destino e dados configurados de funcionamento testado.
- Avaliar setas, campos editáveis e seletores conforme necessidades de uso. A direção visual está descrita na [arquitetura da CLI](docs/ARQUITETURA.md#evolução-visual-da-cli).

## Diagnósticos individuais

Os comandos pontuais permanecem acessíveis mesmo com fluxos automatizados. A evolução inclui Traceroute/MTR, resolução DNS, HTTP/HTTPS, conectividade TCP em porta específica e melhores informações de rota, rede e sistema. Os novos diagnósticos devem funcionar na CLI e poder ser reutilizados por outros fluxos.

## Diagnósticos aprofundados

Aprofundar por categoria quando o teste simples falhar, apresentar divergência ou o usuário solicitar. Para DNS, identificar o resolver configurado, testar a resolução pelo sistema, consultar o resolver configurado e caracterizar registros, tempos, timeout, NXDOMAIN, SERVFAIL e falhas de conectividade. Avaliar TCP/53, NS, SOA, DNSSEC e delegação quando houver valor para a investigação.

Enviar um hostname a um resolver externo exige consentimento explícito e informação sobre o envio. Respostas diferentes podem refletir split-horizon, zonas internas, RPZ, filtros, CDN ou localização. Outras categorias, como rede, HTTP/HTTPS, portas e sistema, seguem o mesmo princípio de aprofundar a partir de evidências.

## Motor de correlação

Combinar diagnósticos por regras determinísticas e explicáveis. Preservar evidências individuais e explicitar resultados inconclusivos. Validar regras com cenários reproduzíveis antes de recomendar próximos passos.

## Diagnósticos guiados

Organizar os testes a partir de sintomas como acesso indisponível, rede lenta ou instável, site ou serviço inacessível, falha de DNS, porta sem resposta, sistema lento ou disco cheio. Oferecer aprofundamento opcional e acesso aos detalhes.

## Diagnóstico completo

Reunir sistema, rede, conectividade, DNS e serviços em uma execução somente de leitura. Correlacionar resultados para produzir uma visão reproduzível e manter os comandos pontuais disponíveis.

## Relatórios

- Exibir um resumo compreensível com acesso aos detalhes técnicos.
- Começar pela exportação em texto e avaliar HTML conforme uso.
- Avaliar um modo compartilhável que minimize dados desnecessários para abertura de chamados.
- Escrever o manual de utilização quando os fluxos principais estiverem estáveis.

## Distribuição e instalação

- Documentar requisitos, instalação, atualização e remoção antes de escolher um formato de distribuição.
- Avaliar distribuição simples a partir de uma entrega verificada e preservar a execução direta em ambientes de suporte.
- Manter explícita a autorização para qualquer instalação ou alteração privilegiada.

## Compatibilidade entre distribuições

- Ampliar validação real em Debian, Ubuntu, Fedora, RHEL e Arch conforme ambientes disponíveis.
- Registrar versões de Python, ferramentas e casos IPv4/IPv6 realmente executados. Separar resultados em VMs dos obtidos por mock.

## Interface gráfica opcional

Avaliar PySide6 e alternativas depois de consolidar os contratos do núcleo. Compartilhar a implementação dos diagnósticos e manter a CLI como interface de primeira classe em terminal, SSH e ambientes sem interface gráfica.

## Evoluções futuras

- Análise assistida de logs e coleta orientada para chamados.
- Histórico local opcional de diagnósticos.
- Automações seguras para correções simples, com consentimento explícito.
- Extensibilidade por novos diagnósticos à medida que surgirem necessidades concretas.

Cada objetivo planejado será considerado entregue após implementação, testes e documentação.
