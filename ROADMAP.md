# Roadmap — Suporte Linux

O roadmap organiza o trabalho por objetivo, maturidade e dependência técnica. A ordem pode mudar conforme uso, investigação e validação. As versões são definidas pelas entregas realizadas, conforme a [política de versionamento](CONTRIBUTING.md#versionamento-e-changelog).

## Visão do produto

O Suporte Linux deve transformar sintomas relatados em diagnósticos reproduzíveis e compreensíveis. A mesma interface deve servir a três perfis, com detalhes disponíveis quando forem úteis.

- **Usuário iniciante** executa verificações e entende os resultados sem conhecimento prévio de Linux ou redes.
- **Equipe de suporte** repete diagnósticos padronizados e reúne evidências para encaminhar chamados.
- **Profissional especializado** consulta saídas e informações técnicas para aprofundar a investigação.

Cada diagnóstico deve procurar explicar o que está sendo testado, por que o teste importa, qual foi o resultado, o que ele significa e o que o usuário pode fazer a seguir. A linguagem inicial deve ser acessível e manter os termos técnicos explicados. As conclusões e os próximos passos precisam respeitar o alcance das evidências.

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

## Funcionalidades publicadas até a v0.5.0

A implementação principal está em Python, com compatibilidade preservada com a referência Bash v0.2.8. O projeto já possui:

- Ping IPv4 e IPv6 integrado ao núcleo estruturado de diagnóstico;
- métricas estruturadas de Ping para contagens, perda e RTT, com indicação de disponibilidade e validade;
- resumos por família que distinguem sucesso integral, parcial, ausência de resposta, resultado inconclusivo e cancelamento, preservando as evidências já coletadas;
- Traceroute/tracepath com resumo por família, fallback por ausência e chegada ao destino indeterminada;
- informações de sistema e rede;
- executor reutilizável com prazos por diagnóstico, cancelamento cooperativo e supervisão de grupos de processos;
- captura limitada de stdout e stderr, evidência de limpeza e apresentação progressiva com indicação de descarte;
- validação de destinos em URLs, com IPv4 decimal convencional também em endereços IPv6 com parte IPv4;
- tratamento de dependências e instalação opcional mediante consentimento;
- testes automatizados Python e Bash, com validação individual da sintaxe dos scripts;
- CI com GitHub Actions em Python 3.9, 3.11 e 3.14 e verificação do launcher com ShellCheck;
- launcher Bash e referência legada preservada.

## Prioridades e dependências

As etapas organizam a evolução. Sua ordem e seu escopo podem mudar com descobertas, dependências técnicas e resultados de validação. Elas não fixam versões futuras.

| Etapa | Objetivo | Critério ou dependência |
| --- | --- | --- |
| 01 | Estabilização e governança | Regressões, CI, documentação e versionamento |
| 02 | Executor robusto | Prazos, cancelamento, captura e supervisão de processos |
| 03 | Evidências estruturadas | Resultados reutilizáveis e limites de interpretação explícitos |
| AP | Preparação e abertura pública | Privacidade, titularidade, documentação, segurança e governança |
| 03.4 | Inicialização com verificação de Python | Validar o interpretador, orientar o usuário e oferecer instalação consentida quando a distribuição estiver contemplada |
| 04 | Modernização visual e didática | Reutilizar evidências e preservar a operação em IPv4/IPv6, SSH e ambientes sem interface gráfica |
| 05 | Gerenciamento de ambiente e dependências | Inspeção local, capacidades verificáveis e instalação mediante consentimento |
| 06 | Expansão dos diagnósticos | Ferramentas disponíveis, evidências testáveis e escopo explícito |
| 07 | Motor de correlação | Resultados estruturados e regras determinísticas |
| 08 | Diagnósticos guiados | Verificações reproduzíveis e próximos passos fundamentados |
| 09 | Diagnóstico completo do sistema | Combinar verificações locais e de rede em modo somente de leitura |
| 10 | Exportação de relatórios | Evidências compreensíveis, detalhes técnicos e proteção de dados |
| Futuras | GUI, histórico e automações seguras | Núcleo reutilizável, CLI funcional e consentimento para mudanças no sistema |

## Estabilização e qualidade

- Corrigir defeitos reproduzidos, registrar regressões e reduzir testes intermitentes.
- Validar limites de execução, cancelamento, sinais e limpeza de processos por diagnóstico, incluindo homologação em outras distribuições e SSH autorizado.
- Manter CI, documentação, evidência de validação e política de versão alinhados.

## Evolução do núcleo de diagnóstico

- Separar progressivamente interface, execução, diagnóstico e apresentação.
- Estender a outros diagnósticos os contratos de evidências usados pelo Ping e pelo Traceroute.
- Distinguir medição, falha do teste, erro de execução e falta de evidência. Preservar a paridade IPv4/IPv6 e a saída técnica.

## Modernização da CLI

- Explicar o teste antes de executá-lo e apresentar resultados compreensíveis primeiro, com saída técnica disponível para aprofundamento.
- Revisar os dois conceitos de interface de terminal e os três conceitos de interface gráfica durante o planejamento da identidade visual.
- Começar por cabeçalho, seções, parâmetros e atalhos contextuais, mantendo menu numerado e Enter.
- Preservar a saída simples em SSH, com entrada e saída redirecionadas e em terminais estreitos.
- Apresentar resumo por família ao lado ou abaixo da saída técnica quando as métricas estiverem disponíveis no núcleo. Diferenciar execução concluída de chegada ao destino e dados configurados de funcionamento testado.
- Avaliar setas, campos editáveis e seletores conforme necessidades de uso. A direção visual está descrita na [arquitetura da CLI](docs/ARQUITETURA.md#evolução-visual-da-cli).

## Diagnósticos individuais

Os comandos pontuais permanecem acessíveis mesmo com fluxos automatizados. A evolução inclui Traceroute/MTR, resolução DNS, HTTP/HTTPS, conectividade TCP em porta específica e melhores informações de rota, rede e sistema. Os novos diagnósticos devem funcionar na CLI e poder ser reutilizados por outros fluxos.

### Evidências estruturadas de Traceroute

A evolução deve avaliar formatos das ferramentas e registrar, quando verificáveis, saltos investigados, saltos com e sem resposta, último salto com resposta, endereço de destino informado pelo comando, tempos, múltiplos endereços por salto e respostas parciais. Avaliar evidências de chegada ao destino, métodos UDP, ICMP e TCP e futura integração com MTR.

Registrar separadamente a conclusão da execução, a resposta observada do destino e a confirmação de chegada sustentada pelas evidências. Um salto intermediário sem resposta não demonstra perda no encaminhamento. Usar formatos verificáveis e exemplos sintéticos ou de laboratório autorizado, sem publicar saídas da infraestrutura do mantenedor como fixtures.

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

### Gerenciamento de ambiente e dependências

Planejar uma inspeção inicial rápida, local e somente de leitura. Identificar distribuição e versão por `/etc/os-release`, arquitetura, Python, gerenciador e privilégios disponíveis. Verificar as ferramentas necessárias aos diagnósticos implementados, alternativas disponíveis e capacidades confirmadas. Uma ferramenta ausente deve afetar somente as funções que precisam dela. Uma área própria poderá mostrar a disponibilidade e oferecer instalação consentida. [Responsabilidades e estados planejados](docs/ARQUITETURA.md#gerenciamento-de-ambiente-e-dependências)

Para futuras instalações assistidas, validar o mapeamento entre comando, pacote e distribuição. Mostrar finalidade, pacote, comando e mudanças propostas pelo gerenciador antes de pedir autorização. Usar simulação quando houver suporte confiável, exigir consentimento mesmo como root e elevar privilégios somente na operação necessária. Depois da instalação, validar a capacidade, registrar as mudanças conhecidas e orientar a recuperação. Evitar remoção automática como mecanismo genérico de rollback e preservar a execução da aplicação como usuário comum.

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
