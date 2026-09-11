# Objetivo

Esta é uma ferramenta prática para suporte técnico em sistemas Linux. O objetivo é ajudar profissionais de TI a diagnosticar e resolver problemas de forma eficiente — útil tanto para técnicos de campo em provedores de internet quanto para usuários e administradores de sistemas.

A ideia é reunir em um único script testes úteis e informações relevantes, sem complicação e sem precisar decorar comandos complexos. A ferramenta é simples, direta e prática, ajudando a economizar tempo na resolução de problemas comuns.

## Princípios

- Simplicidade: fácil de rodar, até para quem não é avançado.
- Clareza: mostrar resultados limpos e objetivos, sem poluição visual.
- Compatibilidade: funcionar no máximo de distribuições possível.
- Evolução aberta: o código é colaborativo e aberto a contribuições.

## Quem pode se beneficiar

- Técnicos de suporte e de campo em provedores de internet.
- Administradores de sistemas iniciantes ou avançados.
- Profissionais de TI que precisam de diagnósticos rápidos e eficientes.
- Usuários Linux que querem uma "caixa de ferramentas" pronta para diagnósticos.
- Quem precisa coletar informações rápidas para abrir um chamado.

## Funcionalidades atuais (v0.3.0)

- Testes de conectividade: ping IPv4 e IPv6.
- Teste de rotas: traceroute.
- Exibição de informações do sistema: CPU, memória e disco.
- Informações de rede: IP, gateway, DNS.
- Interface interativa no terminal com menus simples.
- Saídas claras e objetivas para facilitar suporte remoto.

## Escopo da migração v0.3.0

A migração de Bash para Python preserva as funcionalidades da v0.2.8. O roadmap abaixo permanece futuro; nenhum desses itens faz parte desta etapa. A matriz de paridade e os testes estão em [Testes.md](Testes.md).

## Planejamento (roadmap)

- Testes de DNS e HTTP/HTTPS.
- Verificação de portas abertas e conectividade em serviços comuns.
- Exportação de relatórios em .txt ou .html.
- Integração com logs e coleta de erros frequentes.
- Automação de correções simples (ex.: renovar DHCP, reiniciar rede).
- Melhorias na interface interativa com navegação por menus.
- Interface gráfica opcional em PySide6, reutilizando o mesmo núcleo Python e preservando a CLI para terminal, SSH e ambientes sem interface gráfica.

## Como contribuir

- Manter o código simples e bem comentado.
- Garantir compatibilidade com múltiplas distros.
- Sugerir melhorias com valor real para o dia a dia.
- Trabalhar em branch própria e abrir Pull Request para a `main`; evitar desenvolvimento direto na branch estável.
- Antes do merge, aguardar os checks automáticos, tratar os comentários de review e manter as conversas relevantes resolvidas.

## Integração contínua

O GitHub Actions executa automaticamente em Pull Requests para `main` e em pushes na `main`:

- Python 3.11 e Python 3.14: `py_compile` e suíte `unittest`;
- sintaxe e regressão Bash;
- ShellCheck do launcher.

O CI existe para detectar regressões antes do merge e complementa a validação manual. A matriz de duas versões de Python é intencionalmente enxuta e não redefine sozinha o requisito mínimo documentado da aplicação.

## Padrões de codificação

- Código simples e bem comentado para facilitar contribuições.
- Evitar dependências externas desnecessárias.
- Seguir boas práticas de compatibilidade entre distribuições.
- Mensagens claras e consistentes no output.
- Lógica de diagnóstico deve permanecer desacoplada das interfaces para permitir reutilização futura pela CLI e por uma GUI.

## Bibliotecas e Ferramentas

- Python 3.9+ e biblioteca padrão; `suporte.py` concentra a implementação principal.
- `suporte.sh` inicia o Python; o Bash v0.2.8 permanece integralmente em `legacy/suporte-v0.2.8.sh`.
- Dependências externas mínimas:
  - ip, ping
  - traceroute (ou tracepath)
  - df, free

## Diretrizes de interface do usuário

- A CLI continua sendo uma interface de primeira classe, adequada a terminal, SSH e servidores sem ambiente gráfico.
- Saídas limpas, sem poluição visual.
- Destaques visuais (sucesso/erro/alerta) para facilitar leitura.
- Uma futura GUI deve ser opcional e consumir o mesmo núcleo de diagnóstico, sem duplicar a lógica da aplicação.
