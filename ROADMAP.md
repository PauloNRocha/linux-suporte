# Roadmap — Suporte Linux

Este documento registra a direção planejada do projeto. Prioridades e marcos podem mudar conforme testes, feedback e necessidades reais de uso.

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

## Modelo de uso em camadas

A evolução do projeto deve atender tanto quem deseja executar um teste pontual quanto quem precisa de uma investigação conduzida automaticamente.

As funcionalidades devem ser organizadas em quatro camadas complementares:

### 1. Testes individuais

Execuções rápidas e diretas para uma única necessidade técnica, como:

- Ping;
- Traceroute/MTR;
- resolução DNS;
- HTTP/HTTPS;
- conectividade em porta TCP;
- informações de rota, rede e sistema.

Esses testes devem permanecer acessíveis de forma independente, inclusive para usuários experientes que já sabem exatamente o que querem verificar.

### 2. Diagnósticos aprofundados por categoria

Quando um teste simples falhar, apresentar comportamento inesperado ou o usuário solicitar mais detalhes, a ferramenta poderá oferecer uma investigação mais profunda daquela categoria.

Exemplo para DNS:

1. identificar o resolver configurado na máquina;
2. testar a resolução pelo sistema;
3. consultar diretamente o resolver configurado;
4. oferecer, com consentimento explícito do usuário, comparação com resolvers externos de referência;
5. verificar registros relevantes, tempos de resposta e códigos de erro;
6. diferenciar falhas de conectividade, timeout, `NXDOMAIN`, `SERVFAIL` e divergências de resposta;
7. oferecer verificações avançadas quando fizer sentido, como TCP/53, NS, SOA, DNSSEC e rastreamento da delegação.

Nenhum hostname deve ser enviado automaticamente a resolvers de terceiros durante diagnósticos automáticos. A comparação externa deve ser opcional e informar que o nome consultado será enviado a servidores DNS externos.

Diferenças entre o resolver local e resolvers externos não devem ser classificadas automaticamente como erro. A análise deve considerar cenários legítimos como split-horizon, zonas internas, RPZ, filtros e respostas dependentes de localização ou CDN.

O mesmo princípio deve valer para outras categorias, como rede, HTTP/HTTPS, portas e sistema.

### 3. Diagnóstico guiado por sintoma

Fluxos orientados ao problema relatado pelo usuário, por exemplo:

- sem acesso à Internet;
- site ou serviço não abre;
- rede lenta ou instável;
- problema de DNS;
- serviço ou porta não responde;
- sistema lento;
- disco cheio.

O fluxo deve escolher e coordenar os testes necessários sem exigir que o usuário saiba previamente qual comando executar.

### 4. Diagnóstico completo

Executar uma bateria geral somente de leitura envolvendo sistema, rede, conectividade, DNS e serviços, correlacionar os resultados e produzir um resumo interpretável acompanhado das evidências técnicas.

O diagnóstico completo deve ser útil também para usuários experientes: seu valor não é substituir comandos individuais, mas economizar a execução manual de várias verificações e entregar uma visão consolidada e reproduzível do estado do sistema.

## Estado atual — v0.3.1

A implementação principal está em Python, com compatibilidade preservada com a referência Bash v0.2.8. O projeto já possui:

- Ping IPv4 e IPv6 integrado ao núcleo estruturado de diagnóstico;
- resultados e evidências estruturados para Ping, com distinção entre sucesso, ausência de resposta e erro de execução;
- Traceroute com fallback para `tracepath`;
- informações de sistema e rede;
- validação de entradas e tratamento de dependências;
- testes automatizados Python e Bash;
- CI com GitHub Actions;
- launcher Bash e referência legada preservada.

## Alterações posteriores à v0.3.1, ainda não lançadas

- Ping sem famílias/evidências retorna `skipped`, com contrato do executor documentado e testado.
- Traceroute/tracepath usa o núcleo estruturado, preservando a CLI e o fallback existente. O resultado informa a execução e os erros por família; não interpreta saltos nem conclui que o destino foi alcançado.

## v0.3.x — estabilização e base técnica

- Continuar removendo flakiness e ampliar testes de regressão quando necessário.
- Validar o comportamento em mais distribuições Linux.
- Melhorar documentação técnica e de contribuição.
- Refinar mensagens e saídas sem ampliar desnecessariamente o escopo.
- Continuar separando progressivamente a lógica de diagnóstico das interfaces.
- Expandir o modelo de resultados estruturados para outros diagnósticos, reutilizando a base já aplicada ao Ping.

## v0.4.0 — diagnósticos adicionais

- Implementar teste individual de resolução DNS.
- Implementar teste individual HTTP/HTTPS.
- Implementar verificação individual de conectividade em portas TCP.
- Melhorar a coleta e apresentação de informações de rede.
- Iniciar diagnósticos aprofundados por categoria, começando pelos componentes mais maduros.
- Manter todos os novos diagnósticos utilizáveis pela CLI e reutilizáveis por fluxos automatizados posteriores.

## v0.5.0 — diagnóstico guiado e relatórios

- Criar fluxos guiados orientados ao problema relatado, e não apenas ao comando técnico.
- Permitir que resultados simples ofereçam aprofundamento opcional da categoria quando houver falha, divergência ou solicitação do usuário.
- Correlacionar resultados básicos para sugerir próximos passos sem esconder os dados coletados.
- Criar um diagnóstico completo somente de leitura para coletar estado de sistema, rede, conectividade, DNS e serviços.
- Permitir alternar entre resumo fácil de interpretar e detalhes técnicos completos.
- Exportar relatório de diagnóstico em formato texto e avaliar HTML posteriormente.
- Avaliar um modo de relatório compartilhável com sanitização de dados que não sejam necessários ao diagnóstico.
- Manter os relatórios claros, reproduzíveis e adequados para anexar a chamados.
- Criar o manual de utilização quando os fluxos principais estiverem estáveis.

## v0.6.0 — interface gráfica opcional

- Avaliar implementação em PySide6.
- Reutilizar o mesmo núcleo de diagnóstico da CLI.
- Não duplicar regras de negócio entre interfaces.
- Manter a CLI disponível e plenamente funcional.

## Futuro

Itens abaixo ainda não possuem marco definido:

- análise assistida de logs;
- coleta orientada para abertura de chamados;
- histórico local opcional de diagnósticos;
- automações seguras para correções simples;
- extensibilidade por novos diagnósticos sem transformar o projeto em uma coleção desorganizada de comandos.

## Fora do escopo imediato

O roadmap não representa compromisso de prazo. Uma funcionalidade só deve ser considerada concluída quando estiver implementada, testada e documentada.
