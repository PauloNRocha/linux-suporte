# Contribuindo com o Suporte Linux

Contribuições são bem-vindas. O objetivo deste projeto é continuar simples, confiável e útil no dia a dia de suporte técnico.

## Antes de começar

- Consulte o [ROADMAP.md](ROADMAP.md) para entender a direção do projeto.
- Para detalhes de arquitetura, veja [docs/ARQUITETURA.md](docs/ARQUITETURA.md).
- Para validação e paridade, consulte [docs/TESTES.md](docs/TESTES.md).
- Para vulnerabilidades, siga [SECURITY.md](SECURITY.md) em vez de abrir uma issue pública com detalhes sensíveis.

## Fluxo de desenvolvimento

Evite desenvolver diretamente na `main`.

1. Crie uma branch a partir da `main` atualizada.
2. Faça alterações pequenas e focadas.
3. Execute os testes relevantes localmente.
4. Abra um Pull Request para `main`.
5. Aguarde o CI.
6. Trate comentários de review e resolva conversas relevantes.
7. Faça merge somente com o PR em estado consistente.

O projeto prefere **Squash and merge** para manter o histórico da `main` compacto.

## Nomes de branch

Use nomes curtos e descritivos, por exemplo:

- `feature/dns-test`
- `fix/parser-ipv6`
- `docs/manual-uso`
- `test/caso-regressao`
- `chore/ci`

## Testes locais

Na raiz do repositório:

```bash
python3 -m py_compile suporte.py tests/test_suporte.py
python3 -m unittest discover -s tests -v
bash -n suporte.sh legacy/suporte-v0.2.8.sh tests/test_suporte.sh
bash tests/test_suporte.sh
```

Se o ShellCheck estiver disponível:

```bash
shellcheck -x suporte.sh
```

O GitHub Actions executa automaticamente as principais validações em Pull Requests para `main` e em pushes na `main`.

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

Mudanças em CI, documentação, organização do repositório e testes que não alteram o comportamento entregue ao usuário normalmente não exigem nova versão da aplicação.

Mudanças funcionais, correções com impacto no comportamento, requisitos ou compatibilidade devem ser avaliadas para versionamento e registro no `CHANGELOG.md`.

## Pull Requests

Um bom Pull Request deve deixar claro:

- qual problema está sendo resolvido;
- o que foi alterado;
- o que ficou fora do escopo;
- como a mudança foi validada;
- riscos ou limitações conhecidas, quando houver.

Mantenha o PR focado. Mudanças independentes devem, sempre que possível, ser separadas.