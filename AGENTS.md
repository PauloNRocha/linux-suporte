# AGENTS.md

Este arquivo orienta agentes de IA que trabalhem neste repositório. Ele deve permanecer curto e apontar para a documentação oficial, evitando duplicar informações que mudam com frequência.

## Objetivo do projeto

Suporte Linux é uma ferramenta de diagnóstico e apoio ao suporte técnico em sistemas Linux.

O objetivo é reduzir a necessidade de memorizar comandos, padronizar verificações comuns e apresentar resultados de forma clara e reproduzível.

Antes de alterar o projeto, leia:

- [README.md](README.md) — visão geral, instalação e uso;
- [ROADMAP.md](ROADMAP.md) — direção planejada;
- [CONTRIBUTING.md](CONTRIBUTING.md) — fluxo de desenvolvimento;
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — decisões técnicas;
- [docs/TESTES.md](docs/TESTES.md) — testes, paridade e validação.

Não trate itens do roadmap como funcionalidades já implementadas.

## Princípios

- Manter o projeto simples e legível.
- Evitar feature creep.
- Preservar a CLI como interface de primeira classe.
- Manter a lógica de diagnóstico independente das interfaces.
- Evitar dependências externas sem necessidade clara.
- Preservar compatibilidade entre distribuições sempre que viável.
- Projetar diagnósticos para serem determinísticos, reproduzíveis e testáveis.
- Não introduzir IA/LLM, serviço remoto, telemetria ou comunicação automática como dependência do diagnóstico sem decisão arquitetural explícita.
- Não adicionar credenciais, branding, infraestrutura, hosts, endereços ou procedimentos específicos de um ambiente particular.

## Ao receber uma tarefa

1. Confirme o escopo solicitado.
2. Consulte o roadmap e a arquitetura antes de propor mudanças estruturais.
3. Faça somente o necessário para resolver a tarefa.
4. Não aproveite uma alteração pequena para refatorar, reorganizar ou adicionar funcionalidades não relacionadas.
5. Preserve comportamentos existentes que não façam parte da mudança.
6. Se houver mais de uma solução arquitetural razoável, exponha as opções antes de escolher silenciosamente uma delas.
7. Não apresente funcionalidade futura como concluída.

## Git e revisão

Não desenvolver diretamente na `main`.

Fluxo esperado:

```text
branch → alteração → testes → Pull Request → CI → review → merge
```

O projeto prefere **Squash and merge** para manter o histórico da `main` compacto.

## Versionamento

Não altere versão, crie release ou registre uma nova versão no changelog apenas por mudanças em:

- documentação;
- CI;
- organização de arquivos;
- testes que não alterem o comportamento entregue pela aplicação.

Mudanças funcionais, de requisitos ou de compatibilidade devem ser avaliadas para versionamento e registro em `CHANGELOG.md`.

## Compatibilidade legada

`legacy/suporte-v0.2.8.sh` é um artefato histórico usado como referência de compatibilidade.

Não o modifique silenciosamente.

## Testes

Antes de considerar uma mudança de código concluída, execute as validações relevantes:

```bash
python3 -m py_compile suporte.py tests/test_suporte.py
python3 -m unittest discover -s tests -v
bash -n suporte.sh legacy/suporte-v0.2.8.sh tests/test_suporte.sh
bash tests/test_suporte.sh
```

Quando disponível:

```bash
shellcheck -x suporte.sh
```

A documentação detalhada de validação está em [docs/TESTES.md](docs/TESTES.md).
