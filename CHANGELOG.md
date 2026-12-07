# Changelog

Todas as mudanças notáveis deste projeto serão documentadas aqui.

## v0.6.0 — candidata

- O launcher valida a execução e a versão do Python por `sys.version_info`, identifica ausência, incompatibilidade e falha e usa uma alternativa compatível já disponível.
- Com Python ausente em distribuições contempladas, o inicializador oferece instalação de `python3` em terminal mediante consentimento e nova verificação. No Arch e em ambientes sem identificação confiável ou sem terminal, apresenta orientação manual.
- Testes isolados de Bash com executáveis simulados verificam o consentimento, os argumentos do gerenciador e do `sudo`, falhas, sinais, compatibilidade por links e preservação de `source suporte.sh`. O incremento MINOR registra o novo comportamento de inicialização.

## v0.5.0 - 2026-12-03

- Evidências de Ping com contagens, perda e RTT em tipos numéricos e indicação explícita para valores parciais, indisponíveis e inválidos.
- Consolidação por família distingue sucesso integral, sucesso parcial, ausência de resposta, resultado inconclusivo e cancelamento. O resumo textual preserva a saída técnica progressiva.
- Traceroute e tracepath exibem estados por família e conclusão da execução. A chegada ao destino permanece indeterminada.
- A localidade de mensagens e números do subprocesso Ping é estabilizada, preservando a categoria de caracteres e o ambiente dos demais comandos.
- Os anúncios por família usam escrita não bloqueante em pipes, terminais e sockets. Resumos incompletos geram aviso de apresentação quando há canal disponível, inclusive durante o cancelamento.
- O resumo do Ping diferencia mensagens ICMP de erro de respostas ao Ping e explicita divergências de endereço.
- Uma execução normal de Ping com métricas inválidas fica inconclusiva, com preservação dos campos válidos e da saída original.
- A nova evidência estruturada e o resumo visível ao usuário justificam o incremento MINOR.
- CI com 132 testes em cada versão da matriz Python 3.9, 3.11 e 3.14, 36 verificações Bash e ShellCheck. A validação funcional comparou o resumo do Ping com a saída original em loopback IPv4 e IPv6. [Testes e escopo da validação](docs/TESTES.md#evidências-e-resumos-da-v050).

## v0.4.0 - 2026-12-02

- Novo executor reutilizável para comandos de diagnóstico em Linux, com estados separados para conclusão, prazo excedido, cancelamento, falha de inicialização, sinal e erro de supervisão.
- Prazos específicos por comando e controle da sessão de diagnóstico com SIGTERM, tolerância e SIGKILL quando necessário. A CLI continua retornando 130 em SIGINT ou SIGTERM.
- Captura simultânea de stdout e stderr com limite por fluxo, indicação de truncamento e recuperação de saída parcial. Ping e Traceroute continuam exibindo progresso.
- Ping mantém os significados de retorno do iputils. Timeout e cancelamento são registrados separadamente. Traceroute mantém o fallback por ausência e registra conclusão do comando.
- As coletas de sistema e rede deixam de interpretar stdout parcial ou truncado como dado confirmado. A instalação consentida mantém sua sessão e seus descritores interativos.
- Supervisão preservada sob contrapressão da saída, com fila de apresentação limitada e indicadores separados da captura.
- Observação de grupos em `/proc` distingue ausência observada, visibilidade insuficiente e erro de inspeção. Falhas de limpeza preservam a tentativa de recuperação do filho direto e registram a delegação ou a pendência.

### Validação

- CI com 101 testes em cada versão da matriz Python 3.9, 3.11 e 3.14, 36 verificações Bash e ShellCheck. Bash v0.2.8 conferido byte a byte. [Testes e escopo da validação](docs/TESTES.md#executor-de-comandos).

## v0.3.3 - 2026-11-24

### Corrigido

- Ping e Traceroute preservam o host original quando outro esquema aparece no caminho ou na consulta da entrada.
- Entradas com controles embutidos, espaços internos no endereço, IPs literais malformados ou portas inválidas são recusadas antes da execução. Hostnames internos, nomes internacionalizados e literais IPv6 com zone-id continuam aceitos.
- A CLI Python aceita apenas IPv4 decimal convencional, inclusive quando embutido em IPv6. Grafias numéricas ambíguas são recusadas com orientação antes de Ping ou Traceroute. A referência Bash v0.2.8 conserva o comportamento histórico.

### Validação e governança

- CI verifica a sintaxe de cada script Bash e testa o mínimo declarado de Python 3.9, além de 3.11 e 3.14. A suíte Bash exige sucesso em todas as verificações de opções e traps após `source`.
- Roadmap organizado por objetivos e dependências. Política de versionamento documentada no guia de contribuição.

## v0.3.2 - 2026-09-15

### Corrigido

- Em 15/09/2026, `summarize_ping` e `run_ping` passam a retornar `skipped` quando não recebem evidências ou famílias, evitando classificar um teste não executado como ausência de resposta. O fluxo atual da CLI continua selecionando ao menos uma família e permanece inalterado.

### Alterado

- Em 15/09/2026, Traceroute/tracepath passa a usar `DiagnosticEvidence` e `DiagnosticResult`, registrando ferramenta, família, comando, retorno e motivo de erro. Seleção automática IPv4/IPv6, escolha para hostnames, consentimento e fallback permanecem iguais.
- Retornos não zero de Traceroute são classificados como `error`, sem aplicar a regra de ausência de resposta do Ping. Ausência de ferramentas também gera erro estruturado; bateria vazia retorna `skipped` sem execução.
- A CLI passa a informar “Execução do traceroute concluída” quando ao menos uma família retorna zero e erro de execução quando nenhuma conclui dessa forma. As evidências individuais permanecem no agregado; `destination_reached` fica desconhecido (`None`), inclusive com retorno zero.
- Mensagens de `stderr` e exceções locais do Traceroute são preservadas na evidência pelo adaptador existente, mantendo a saída normal de saltos no terminal.

### Documentado e testado

- Contrato do executor do Ping explicitado: argumentos sem shell, resultado `CompletedProcess`, retornos não zero preservados e falhas locais convertidas em evidência com tipo e mensagem da exceção. O executor existente não foi alterado.
- Regressões para coleções vazias e integração do adaptador da CLI com o núcleo, sem rede ou instalações reais.
- Testes da extração de Traceroute cobrem ambas as ferramentas/famílias, prioridade, ausência, retorno não zero sem fallback, sucesso parcial, causa original, retorno ao menu e o limite de não inferir chegada ao destino.

A v0.3.2 reúne as correções do contrato do núcleo e as mensagens mais precisas do Traceroute. Versão interna, cabeçalhos da aplicação e do launcher, README, roadmap e testes de versão foram alinhados. Os requisitos e os diagnósticos disponíveis permanecem os mesmos; o Bash histórico mantém sua versão v0.2.8.

## v0.3.1 - 2026-09-15

### Adicionado

- Novo módulo `diagnostics.py` para iniciar a separação entre a lógica de diagnóstico e a interface CLI.
- Estruturas `DiagnosticResult` e `DiagnosticEvidence`, com estados padronizados `ok`, `warning`, `fail`, `error` e `skipped` para consumo futuro por CLI, relatórios e outras interfaces.
- Testes unitários específicos do núcleo de diagnóstico, sem acesso real à rede.

### Alterado

- O teste de Ping passa a utilizar o novo núcleo estruturado, preservando o fluxo atual da CLI e a regra de sucesso parcial quando ao menos uma família IP responde.
- O pipeline de execução preserva mensagens de erro produzidas pelo `ping` e falhas locais de `subprocess`, permitindo que consumidores estruturados identifiquem a causa do erro em vez de receber apenas um código de retorno.
- CI e documentação de arquitetura/contribuição foram atualizados para incluir o novo módulo e sua suíte de testes.

### Corrigido

- Códigos de saída do `iputils ping` passam a ser interpretados corretamente: `0` como sucesso, `1` como ausência de resposta e outros códigos, incluindo `2`, como erro de execução do diagnóstico.
- Falhas locais ao iniciar um comando, como `FileNotFoundError` e `PermissionError`, são classificadas como `error` em vez de falha de conectividade e preservam o tipo e a mensagem da exceção.
- A consolidação do Ping não informa mais "nenhuma resposta" quando o teste não pôde ser executado; erros de execução permanecem distintos de falhas reais de conectividade.
- Fixtures de launcher foram ajustadas para incluir `diagnostics.py`, preservando execução por caminhos com espaços e links simbólicos.

### Testes

- Cobertura ampliada para classificação dos retornos `0`, `1`, `2` e `127`, sucesso parcial, erro agregado e preservação de mensagens de erro.
- CI validado em Python 3.11 e Python 3.14, além da regressão Bash e ShellCheck.

## v0.3.0 - 2026-09-09

### Alterado

- Implementação principal migrada de Bash para Python 3.9+, em `suporte.py`, somente com biblioteca padrão e sem frameworks ou dependências via pip.
- Mantidos menu, Ping, Traceroute, informações de sistema/rede, seleção de família, dependências opcionais, gerenciadores e fallbacks da v0.2.8.
- Na v0.3.0, a validação com `ipaddress` normalizava os octetos para preservar a classificação de IPv4 com zeros à esquerda do Bash, inclusive quando embutido em IPv6.
- Comandos externos usam listas de argumentos com `subprocess.run`, sem shell.
- `suporte.sh` passa a iniciar o Python, com erro claro quando `python3` está ausente. Ao ser carregado com `source`, continua oferecendo a biblioteca Bash v0.2.8.
- README, contexto, créditos e roteiro de testes atualizados para a migração, sem implementar itens futuros do roadmap.

### Preservado

- Implementação Bash v0.2.8 integral em `legacy/suporte-v0.2.8.sh` e suíte Bash original sem alterações.
- Instalação somente após confirmação, com sudo quando necessário; `pacman -S --noconfirm`, sem sincronização isolada de índices.

### Corrigido

- Launcher resolve o caminho real com `readlink -e` antes de localizar Python ou Bash legado, corrigindo execução e `source` através de links simbólicos (review do PR #3). Testes cobrem links absolutos, relativos, encadeados e em diretórios com espaços.
- `::` agora atravessa também o parser de host; o Bash reconhecia o literal no validador, mas o descartava na extração por não conter alfanuméricos.
- Hosts começando com `-` são recusados para impedir interpretação como opções por ping/traceroute/tracepath.
- EOF encerra o menu; anteriormente podia causar repetição indefinida. A pausa usa a mesma política de TTY das demais perguntas.
- Falhas de ferramentas de sistema/rede recebem avisos adicionais; limpeza de tela ocorre somente quando a saída é TTY.

### Testes

- 49 testes Python, com subcasos de parser, IPv4/IPv6, protocolos, pacotes, instalação simulada, comandos, fallbacks, mensagens, menu, importação e subprocessos.
- Comparação direta com Bash de parser, classificação IP e argumentos de Ping/Traceroute.
- Regressão com TTY controlador real e stdin redirecionado; launcher testado em caminho com espaços, sem Python e com EOF; SIGINT/SIGTERM verificados em processos locais.
- 36 verificações da suíte Bash original passaram. Matriz e limites da validação registrados em `Testes.md`.

## v0.2.8 - 2026-09-04

### Corrigido
- Validação de IPv6 agora verifica a estrutura do endereço em vez de apenas caracteres permitidos, evitando classificar como IPv6 entradas inválidas como `1::2::3`, `12345::1` e endereços MAC.
- Validação cobre compressão `::`, limite de 8 grupos de 16 bits, hextetos de 1 a 4 dígitos hexadecimais, IPv4 embutido no final e zone-id (`%interface`).
- `source suporte.sh` não altera mais `errexit`, `nounset`, `pipefail` nem substitui os traps `INT`/`TERM` do shell chamador; strict mode e traps passam a ser ativados somente na execução normal do programa.

### Adicionado
- Testes de regressão específicos para os casos apontados pelo review automatizado do Codex no PR #1.
- Testes para IPv6 válidos (`::`, `::1`, IPv4 embutido, endereço completo e zone-id) e diversos formatos inválidos.
- Teste automatizado que confirma a preservação das opções e traps do shell ao carregar o arquivo com `source`.

### Alterado
- `README.md`, `Testes.md`, cabeçalho e variável `VERSION` atualizados para `v0.2.8`.

## v0.2.7 - 2026-09-04

### Adicionado
- Detecção automática de protocolo para endereços literais: IPv4 usa somente IPv4 e IPv6 usa somente IPv6; domínios continuam permitindo escolher IPv4, IPv6 ou ambos.
- Mapeamento de pacotes por gerenciador/distribuição para `ping`, `ip` e `traceroute` (`apt`/`apt-get`, `dnf`/`yum` e `pacman`).
- Testes automatizados em `tests/test_suporte.sh` para parser de hosts, detecção de IP e mapeamento de pacotes.
- Função `main()` com proteção para permitir `source suporte.sh` sem iniciar o menu automaticamente.

### Corrigido
- Extração de IPv6 entre colchetes com porta (`[2001:db8::1]:443`) e URLs como `https://[2001:db8::1]:443/`, removendo corretamente os colchetes e a porta.
- Entrada inválida em Ping/Traceroute não encerra mais o programa por causa de `set -e`; o fluxo retorna ao menu principal.
- Leitura interativa não tenta mais usar `/dev/tty` apenas por ele existir; agora verifica se o dispositivo pode realmente ser aberto, melhorando execução com STDIN redirecionado/sem TTY controladora.
- Instalação automática no Fedora/RHEL e Arch Linux passa a usar os nomes de pacotes apropriados (`iputils`, `iproute`/`iproute2`).

### Alterado
- Comando de instalação via `pacman` mudou de `pacman -Sy --noconfirm` para `pacman -S --noconfirm`, evitando sincronização isolada da base de pacotes durante a instalação de uma única dependência.
- `README.md` atualizado para a v0.2.7 com compatibilidade, dependências e testes automatizados.
- `Testes.md` revisado para separar claramente o que está implementado do que continua no roadmap.
- Cabeçalho e variável `VERSION` atualizados para `v0.2.7`.

## v0.2.6 - 2025-12-04

### Adicionado
- Verificação automática de dependências por funcionalidade (ping, traceroute, rede) com prompt para instalação (apt/dnf/yum/pacman) e mensagens guiadas.

### Corrigido
- Extração de host para endereços IPv6 entre colchetes com porta (`[2001:db8::1]:443`), evitando erros de “unknown host”.
- Traceroute não encerra mais o script quando a ferramenta não está instalada; o fluxo volta ao menu.
- Fallback para `df` quando a opção `--total` não existe, mantendo compatibilidade com implementações minimalistas.
- Saídas de Ping/Traceroute agora refletem sucesso real: se todas as tentativas falharem, o script avisa em vez de mostrar “[OK] concluído”.
- Input inválido (ex.: setas ↑↓ ou caracteres de escape) agora é limpo; hosts sem caracteres alfanuméricos são rejeitados antes de iniciar o teste.

### Alterado
- UX mais clara: avisos detalhados quando dependências faltam/instalação falha, inicialização segura de variáveis para evitar abortos com `set -u` e mensagens específicas nas falhas de traceroute IPv4/IPv6.
- Menu principal agora mostra saída em uma única linha (“0) Sair (atalho: q)”) para reduzir redundância visual.

## v0.2.5

### Removido
- Testes automáticos de ping para os DNS públicos do Google (IPv4 e IPv6) ao final do teste de Ping. Agora apenas o host solicitado é testado, tornando o fluxo mais direto.

### Alterado
- UX/UI: cabeçalhos de seção com destaque (`==>`) e cor; prompts mais claros; opção de saída também por `q`/`Q`; no seletor de protocolo, Enter aceita padrão “Ambos (3)”.

## v0.2.4

### Corrigido
- Restaura o mini-menu de seleção de protocolo (IPv4, IPv6 ou ambos) nos testes de Ping e Traceroute, com leitura direta do TTY e validação da entrada (1-3). Corrige cenário em que o prompt de protocolo não aparecia e retornava ao menu principal.

### Alterado
- Padronização dos prompts interativos via função `ask()` que lê de `/dev/tty` quando disponível, aumentando a robustez em ambientes com STDIN redirecionado.

## v0.2.3

Versão focada em robustez, mensagens claras e compatibilidade de ambiente (UTF-8/LF), além de pequenas melhorias de diagnóstico e usabilidade.

### Adicionado
- Banner com versão interna `v0.2.3`.
- Tratamento de interrupção com `trap` (Ctrl+C) e mensagens padronizadas.
- Helpers de saída com cores e níveis (`ok`, `warn`, `err`) quando em TTY.
- Fallback de rota: usa `tracepath` quando `traceroute` não está disponível.
- Detecção de DNS via `resolvectl dns` (quando disponível), com fallback para `/etc/resolv.conf`.

### Alterado
- `extrair_host` mais resiliente: remove esquema (`http(s)://`), caminho, query, fragmento, `usuario@host`, colchetes em IPv6 e porta quando aplicável.
- Testes de ping exibem avisos claros em falhas (sem quebrar o fluxo).
- Informações de rede agora mostram IPv4 e IPv6 por interface, além de gateways v4/v6 separados.
- Informações de sistema com fallback para `/proc/cpuinfo` quando `lscpu` não existe.
- Normalização de codificação e EOL: todos os arquivos em UTF-8 e LF; `.gitattributes` força LF em `.sh` e `.md`.
- `.gitignore` não ignora mais `Testes.md`; `README` atualizado com requisitos e instruções corrigidas.

### Corrigido
- Acentuação corrompida (UTF-8) em vários arquivos.
- Inconsistência no diretório de instalação do README (`cd linux-suporte`).
- Mensagens de erro/entrada inválida padronizadas e mais legíveis.

## v0.2.2

### Adicionado
- Opção para escolher protocolo (IPv4, IPv6 ou ambos) nos testes de Ping e Traceroute.
- Melhoria na função `extrair_host` para lidar com URLs contendo caminhos ou fragmentos.

## v0.2.1

### Corrigido
- Bug ao inserir URLs com caminho (ex: `uol.com.br/games`) ou com `https://`, que antes quebrava o ping/traceroute.
- Agora o script extrai corretamente apenas o domínio para os testes.

## v0.2

### Alterado
- Correção da detecção de CPU:
  - Agora funciona em sistemas em português e inglês.
  - Exibe "Não foi possível detectar" caso o comando falhe.
- Ping e Traceroute mais confiáveis:
  - Entrada do usuário agora remove automaticamente `http://` ou `https://`.
  - Evita erro de "nome desconhecido" ao digitar URLs.
- Verificação de dependências:
  - Se o comando `traceroute` não estiver instalado, o script avisa e sugere o comando para instalar.
  - Reduz erros durante a execução.
- Pequenas melhorias visuais e de estabilidade do menu interativo.

## v0.1

### Adicionado
- Teste de conectividade (ping IPv4/IPv6).
- Traceroute.
- Informações do sistema (CPU, RAM, disco).
- Informações de rede (IP, gateway, DNS).
