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

## Estado atual — v0.3.0

A implementação principal está em Python, com compatibilidade preservada com a referência Bash v0.2.8. O projeto já possui:

- Ping IPv4 e IPv6;
- Traceroute com fallback para `tracepath`;
- informações de sistema e rede;
- validação de entradas e tratamento de dependências;
- testes automatizados Python e Bash;
- CI com GitHub Actions;
- launcher Bash e referência legada preservada.

## v0.3.x — estabilização e base técnica

- Continuar removendo flakiness e ampliar testes de regressão quando necessário.
- Validar o comportamento em mais distribuições Linux.
- Melhorar documentação técnica e de contribuição.
- Refinar mensagens e saídas sem ampliar desnecessariamente o escopo.
- Preparar a separação interna entre lógica de diagnóstico e interfaces.

## v0.4.0 — diagnósticos adicionais

- Teste de resolução DNS.
- Teste HTTP/HTTPS.
- Verificação de conectividade em portas TCP.
- Melhorias na coleta e apresentação de informações de rede.
- Manter todos os novos diagnósticos utilizáveis pela CLI.

## v0.5.0 — diagnóstico guiado e relatórios

- Criar fluxos guiados orientados ao problema relatado, e não apenas ao comando técnico.
- Correlacionar resultados básicos para sugerir próximos passos sem esconder os dados coletados.
- Criar um diagnóstico completo somente de leitura para coletar estado de sistema, rede e conectividade.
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
