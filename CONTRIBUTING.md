# Contribuindo com o Suporte Linux

Contribuições são bem-vindas. O objetivo deste projeto é continuar simples, confiável e útil no dia a dia de suporte técnico.

## Antes de começar

- Consulte o [ROADMAP.md](ROADMAP.md) para entender a direção do projeto.
- Para detalhes de arquitetura, veja [docs/ARQUITETURA.md](docs/ARQUITETURA.md).
- Para validação e paridade, consulte [docs/TESTES.md](docs/TESTES.md).
- Se estiver usando um agente de IA, leia também [AGENTS.md](AGENTS.md).

## Pedir ajuda e relatar problemas

Use [Issues](https://github.com/PauloNRocha/linux-suporte/issues) para perguntas de uso, bugs e melhorias. Descreva em suas palavras o que tentou fazer, o resultado esperado e a versão que aparece no menu. Exemplos em loopback ou com dados sintéticos ajudam a reproduzir o problema.

Se compartilhar saída do terminal, mostre só o trecho essencial. Substitua IPs internos, nomes de máquinas, usuários e caminhos pessoais. Preserve credenciais, dados de clientes, configurações completas e topologias privadas fora do relato. Suspeitas de vulnerabilidade devem seguir a [política de segurança](SECURITY.md).

Mantenha comentários respeitosos e centrados na contribuição. Para lidar com assédio ou outro comportamento inadequado, procure o mantenedor em privado.

## Fluxo de desenvolvimento

Evite desenvolver diretamente na `main`.

1. Crie uma branch a partir da `main` atualizada.
2. Faça alterações pequenas e focadas.
3. Execute os testes relevantes localmente.
4. Abra um Pull Request para `main`.
5. Aguarde os jobs `Python 3.9`, `Python 3.11`, `Python 3.14` e `Bash e ShellCheck` no commit final do PR.
6. Submeta a alteração à revisão independente da engenharia e considere o Codex Code Review quando disponível. Trate os comentários e resolva as conversas relevantes.
7. O mantenedor autoriza a integração quando a validação estiver completa.

O projeto usa **Squash and merge** como procedimento para manter o histórico da `main` linear. A revisão do Codex complementa a da engenharia. Os checks automáticos obrigatórios, quando configurados, são os jobs de CI listados acima.

## Nomes de branch

Use nomes curtos e descritivos, por exemplo:

- `feature/dns-test`
- `fix/parser-ipv6`
- `docs/manual-uso`
- `test/caso-regressao`
- `chore/ci`
- `docs/guia-de-uso`

## Testes locais

Na raiz do repositório:

```bash
python3 -m py_compile executor.py diagnostics.py ping_metrics.py suporte.py tests/*.py
python3 -m unittest discover -s tests -v
bash -n suporte.sh &&
bash -n python-bootstrap.sh &&
bash -n legacy/suporte-v0.2.8.sh &&
bash -n tests/test_suporte.sh
bash tests/test_suporte.sh
```

Se o ShellCheck estiver disponível:

```bash
shellcheck -x suporte.sh python-bootstrap.sh
```

O GitHub Actions executa automaticamente as principais validações em Pull Requests para `main` e em pushes na `main`.

Os testes do executor usam processos locais controlados, supervisão externa com prazo e alarmes nos filhos. Para rodar esse conjunto isoladamente, use `python3 -m unittest discover -s tests -p 'test_executor*.py' -v`. Fluxos de instalação usam mocks. [Estratégia de testes](docs/TESTES.md#executor-de-comandos).

## Princípios para código

- Prefira soluções simples e legíveis.
- Evite dependências externas sem necessidade clara.
- Não duplique lógica de diagnóstico entre interfaces.
- Preserve compatibilidade entre distribuições sempre que viável.
- Execute comandos externos com argumentos explícitos e sem shell quando possível.
- Não introduza instalação, alteração de sistema ou ação privilegiada sem consentimento explícito do usuário.
- Novos comportamentos devem vir acompanhados de testes adequados.

## Mudanças de interface

A CLI é uma interface de primeira classe. Alterações futuras em outras interfaces devem reutilizar o mesmo núcleo de diagnóstico e não reduzir a capacidade de uso em terminal, SSH ou ambiente headless.

Ao propor mudanças de apresentação, considere quem está começando, quem atende chamados e quem precisa investigar detalhes técnicos. Explique os termos especializados e confira se as mensagens distinguem o que foi observado do que ainda precisa ser verificado. Use dados sintéticos ou de laboratório autorizado nos exemplos e fixtures. [Direção do projeto](ROADMAP.md#visão-do-produto)

## Documentação

Atualize a documentação quando a mudança alterar:

- instalação ou requisitos;
- comportamento visível ao usuário;
- arquitetura;
- comandos de desenvolvimento ou testes;
- roadmap;
- procedimentos de contribuição.

Evite documentar funcionalidade como existente antes de ela estar implementada.

## Versionamento e changelog

O Suporte Linux usa `MAJOR.MINOR.PATCH`, inspirado no [Versionamento Semântico 2.0.0](https://semver.org/lang/pt-BR/). Durante a fase 0.x, o projeto ainda está desenvolvendo seus contratos, mas deve documentar mudanças incompatíveis e orientar a migração. A versão acompanha a entrega revisada. O roadmap orienta prioridades e dependências.

| Incremento | Quando aplicar |
| --- | --- |
| PATCH | Correções, estabilização e melhorias incrementais compatíveis com o uso pretendido |
| MINOR | Novas funcionalidades e evoluções relevantes. Na fase 0.x, mudanças incompatíveis exigem revisão explícita e notas de migração |
| MAJOR | Mudanças significativas de maturidade, arquitetura ou compatibilidade. A estabilização em 1.0.0 requer uma decisão explícita sobre os contratos públicos |

Cada entrega funcional tem uma versão correspondente. Documentação, CI e testes que preservem o comportamento entregue dispensam incremento. Registre as alterações de comportamento no [changelog](CHANGELOG.md).

A versão exibida pela aplicação vem de `VERSION` em `suporte.py`. O launcher delega a execução à aplicação Python. Documentação e testes podem referenciar a versão esperada para servir como conferência independente. Quando houver incremento, revise:

- a constante e o banner da CLI;
- o launcher, os cabeçalhos de código e as referências no README e na documentação técnica;
- a nova entrada do changelog e os testes de versão;
- metadados de distribuição, quando existirem;
- a correspondência entre a versão e a futura tag/release, após revisão e aprovação.

O Bash histórico mantém sua versão própria, 0.2.8. Tags e releases já publicadas são imutáveis. Um incremento preparado em branch ainda depende da revisão da engenharia antes de tag, release ou merge.

## Pull Requests

Use o [modelo de Pull Request](.github/pull_request_template.md) para resumir a mudança, a validação e as limitações. Separe mudanças independentes para facilitar a revisão. Abra como rascunho enquanto a proposta ainda estiver em preparação.
