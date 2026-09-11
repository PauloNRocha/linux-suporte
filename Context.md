# Contexto do Projeto

## Objetivo

O Suporte Linux é uma ferramenta prática para diagnóstico de sistemas Linux. O objetivo é reduzir a necessidade de memorizar comandos, padronizar verificações comuns e facilitar a coleta de informações durante atendimentos técnicos.

A ferramenta deve ser útil tanto para profissionais experientes quanto para quem ainda está aprendendo Linux.

## Princípios

- **Simplicidade:** fácil de executar e entender.
- **Clareza:** resultados objetivos, sem poluição visual desnecessária.
- **Confiabilidade:** comportamento previsível e coberto por testes.
- **Compatibilidade:** funcionar no maior número possível de distribuições suportadas.
- **Segurança:** evitar execução inesperada, instalação sem consentimento e interpretação insegura de entradas.
- **Evolução incremental:** ampliar funcionalidades sem transformar o projeto em uma coleção desorganizada de comandos.

## Estado atual

A versão atual é `v0.3.0`.

A implementação principal está em Python e oferece:

- Ping IPv4/IPv6;
- Traceroute com fallback para `tracepath`;
- informações de CPU, memória e disco;
- endereços, gateways e DNS configurados;
- detecção de dependências e instalação opcional mediante confirmação;
- CLI interativa;
- launcher Bash;
- referência Bash v0.2.8 preservada;
- testes automatizados Python e Bash;
- CI com GitHub Actions.

## Direção técnica

A lógica de diagnóstico deve permanecer desacoplada das interfaces. A CLI continua sendo uma interface de primeira classe para terminal, SSH e ambientes sem interface gráfica.

Uma interface gráfica futura deve reutilizar o mesmo núcleo, sem duplicar regras de diagnóstico.

Novos diagnósticos e fluxos guiados devem ser implementados de forma testável e reutilizável.

## Limites atuais

O projeto ainda não oferece, entre outros itens:

- teste de resolução DNS;
- teste HTTP/HTTPS;
- teste de portas TCP;
- diagnóstico guiado por sintomas;
- geração de relatórios;
- análise assistida de logs;
- interface gráfica.

Esses itens só devem ser apresentados como disponíveis após implementação e validação.

## Documentos de referência

- [README.md](README.md) — visão geral, instalação e uso.
- [ROADMAP.md](ROADMAP.md) — direção planejada do projeto.
- [CONTRIBUTING.md](CONTRIBUTING.md) — fluxo de desenvolvimento e contribuição.
- [SECURITY.md](SECURITY.md) — política de segurança.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — arquitetura e decisões técnicas.
- [docs/TESTES.md](docs/TESTES.md) — testes, paridade e validação.
- [CHANGELOG.md](CHANGELOG.md) — histórico por versão.

## Regra de documentação

Evite duplicar a mesma informação detalhada em vários arquivos. Este documento deve permanecer resumido; roadmap, arquitetura, testes e processo de contribuição possuem documentos próprios.