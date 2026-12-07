# Checklist de Testes — Suporte Linux v0.6.0 candidata

Migração de linguagem baseada na tag `v0.2.8` (commit `ec22d4ec28ee99fe13a68763d648b0733b9785a2`). O Bash de referência está integralmente preservado em `legacy/suporte-v0.2.8.sh`. Esta matriz registra paridade automatizada; não certifica funcionamento em distribuições ou redes não testadas.

## 1. Testes automatizados

Na raiz do repositório, com Python 3.9+ e Bash:

```bash
python3 -m unittest discover -s tests -v
bash tests/test_suporte.sh
python3 -m py_compile executor.py diagnostics.py ping_metrics.py suporte.py tests/*.py
bash -n suporte.sh &&
bash -n python-bootstrap.sh &&
bash -n legacy/suporte-v0.2.8.sh &&
bash -n tests/test_suporte.sh
```

Se ShellCheck estiver instalado, faça também:

```bash
shellcheck -x suporte.sh python-bootstrap.sh
git diff --check
```

Confirme que a implementação histórica continua idêntica à tag:

```bash
git show v0.2.8:suporte.sh | cmp - legacy/suporte-v0.2.8.sh
```

Resultado local da base v0.3.0 em 09/09/2026: **49 testes Python passaram**, com múltiplos subcasos por teste; **36 verificações Bash passaram**. Ambiente executado: Linux, Python 3.12.3. Compilação Python, sintaxe Bash, ShellCheck do launcher e conferência de whitespace passaram. A sintaxe foi conferida com a gramática Python 3.9, mas outras versões do interpretador não foram executadas. Um smoke adicional de Informações do Sistema com os comandos reais locais passou, sem avisos ou erros; não realizou instalações nem testes de rede.

Validação automatizada da v0.3.1 em 15/09/2026: **57 testes Python passaram** no CI com Python 3.11 e Python 3.14. A regressão Bash e o ShellCheck também passaram. Esse resultado cobre o núcleo estruturado de Ping e os casos adicionais de classificação/preservação de erros introduzidos após a v0.3.0.

A regressão Bash mantém 36 verificações. Na v0.3.3, a verificação de `source` passou a falhar se qualquer comparação de opção ou trap falhar. Ao usar `source suporte.sh`, ela exercita o Bash preservado. A suíte Python verifica a versão candidata `0.6.0` e compara diretamente casos com a referência Bash.

Instalações, ping, traceroute, tracepath e comandos de coleta são simulados. Os testes de integração executam apenas processos locais de Python/Bash, usando arquivos temporários, sinais e pseudoterminal. Os testes unitários bloqueiam chamadas externas não mockadas para evitar instalações ou diagnósticos reais por acidente.

### Inicialização e instalação assistida do Python

Execute `python3 -m unittest discover -s tests -p 'test_python_bootstrap.py' -v` para testar o auxiliar Bash com interpretadores e gerenciadores simulados. Os testes conferem descoberta, falhas, fallback, privilégio efetivo simulado, seleção por distribuição e versão, argumentos exatos, apt/apt-get e dnf/yum, recusa e pós-instalação. Arch e ambientes não reconhecidos recebem instruções manuais. O pseudoterminal controlador verifica EOF e Ctrl+C, além de uma sessão com entrada redirecionada. A suíte também verifica o repasse integral de argumentos, `exec` pelo PID, arquivos ausentes e o caminho de `source`, complementando os testes existentes de links simbólicos.

Os cenários de instalação são simulações. Um teste real de inicialização com Python presente no ambiente não homologa a instalação de pacotes em outra distribuição. Validações reais de instalação exigem ambiente descartável e registro das alterações.

### Executor de comandos

A referência da v0.4.0 é de 101 testes Python em cada versão do CI (3.9, 3.11 e 3.14), 36 verificações Bash, compilação, sintaxe individual e ShellCheck. Os cenários que simulam falhas de supervisão são separados da validação funcional com comandos reais.

`python3 -m unittest discover -s tests -p 'test_executor*.py' -v` executa processos locais sem rede. Um supervisor externo limita cada cenário e os filhos instalam alarmes próprios. Os testes aguardam marcadores ou pipes de sincronização para verificar saída progressiva, sinais repetidos e descendentes, sem usar serviços ou gerenciadores de pacotes reais.

A suíte cobre os dois pipes simultâneos, captura e truncamento, bytes inválidos, retorno real, exceção local, espera e sinais de limpeza, grupos externos, cancelamento durante o spawn, stdout e stderr parciais e Ctrl+C em pseudoterminal. A integração com Ping e Traceroute verifica que timeout não é ausência de resposta e não ativa fallback. Instalações continuam simuladas. Para a validação manual real, use o launcher com Ping e Traceroute apenas em `127.0.0.1` e `::1`, e confira as opções de sistema e rede. Pseudoterminal não equivale a homologação SSH.

A revisão do executor acrescenta testes com callback bloqueado, fila saturada e CLI real com um comando sintético e pipes fechados ou sem leitor ativo. Um supervisor externo verifica o término do filho antes de voltar a ler, além do código 130 após SIGINT e SIGTERM. Fixtures cobrem permissões negadas, montagem restrita, stat malformado, perda de posse de espera e falhas de chamadas, de registro e de fechamento dos pipes. Processos experimentais têm alarme independente e o supervisor tem prazo próprio. O sistema hospedeiro não é reconfigurado.

### Evidências e resumos da v0.5.0

O CI da v0.5.0 inclui 132 testes Python em cada versão da matriz (3.9, 3.11 e 3.14) e 36 verificações Bash, além de compilação, sintaxe individual e ShellCheck.

A regressão de classificação verifica que RTT contraditório ou contagens inválidas tornam a execução normal inconclusiva, com preservação dos campos válidos e da saída original. Os testes também cobrem RTT indisponível, precedência de timeout, cancelamento e erro, agregação por família e resumo da CLI.

Os testes de métricas usam [fixtures com origem registrada](../tests/fixtures/README.md) e casos sintéticos sem rede. Cobrem zero, perda, duplicatas, erros ICMP, RTT, formatos alternativos, localidade, precisão, inconsistência, truncamento e saída interrompida. A matriz do núcleo verifica sucesso integral e parcial, ausência de resposta, incerteza e cancelamento com preservação da primeira família. A CLI é testada com saída técnica, resumo, EOF, launcher, sinais e redirecionamento. A captura e a apresentação têm regressões independentes.

A validação funcional local compara o rodapé de Ping com o resumo da mesma execução em 127.0.0.1 e ::1. Também inclui Traceroute por loopback, coletas de sistema e rede, execução direta e via launcher, EOF e Ctrl+C em pseudoterminal. BusyBox local foi consultado em loopback e recusou a operação por permissão. Suas formas comuns e as de GNU inetutils são verificadas com exemplos baseados nos fontes. SSH e outras distribuições continuam sem homologação real.

Os testes de contrapressão da CLI usam pipes reais com supervisão externa, sinais repetidos e Ping sintético sem rede. Cobrem o início da bateria, a transição entre famílias e a apresentação do resumo, com canal cheio, fechado e retomada da leitura. Verificam código 130, preservação da evidência IPv4, ausência de um novo processo IPv6 após cancelamento, flags herdadas e aviso em escrita parcial. Fixtures de ICMP e conflito de endereço verificam a semântica da apresentação.

### Regressões históricas do contrato do núcleo

Validação local adicional em 15/09/2026: **61 testes Python passaram**. As quatro novas verificações cobrem:

- `test_summarize_ping_without_evidence_is_skipped`: lista, tupla e iterador vazios retornam `skipped`, sem evidências ou famílias;
- `test_run_ping_without_families_does_not_call_runner`: ausência de famílias não executa comandos nem representa falta de resposta;
- `test_ping_runner_preserves_process_status_and_error_evidence`: o adaptador real da CLI preserva os retornos `0`, `1`, `2` e `127` e as mensagens produzidas pelo processo;
- `test_ping_runner_converts_local_errors_without_losing_the_cause`: `FileNotFoundError` e `PermissionError` simulados chegam ao resultado estruturado como `error`, com tipo e mensagem preservados.

Esses resultados são históricos. Os testes atuais do adaptador usam mocks do novo executor e verificam a exceção estruturada com retorno `None`. A regra de sucesso parcial permanece coberta.

### Extração de Traceroute/tracepath na v0.3.2

Validação local em 15/09/2026: **72 testes Python passaram**, além das **36 verificações Bash**, compilação Python, sintaxe Bash, ShellCheck e `git diff --check`. Os resultados históricos da v0.3.0, v0.3.1 e da etapa intermediária de 61 testes permanecem acima como referência.

Os sete testes em `TraceCoreTests` e quatro novos testes de integração cobrem:

- ferramenta, família, argumentos e retorno preservados;
- prioridade de traceroute e fallback somente quando ausente, sem executar tracepath após erro de traceroute;
- ausência das ferramentas e coleções vazias, sem execução indevida;
- código zero mesmo com saídas contendo apenas asteriscos, limite de saltos ou texto `reached`: esta etapa não interpreta o texto e mantém `destination_reached=None`;
- retornos `1`, `2`, `127` e terminação por sinal como erro de execução, sem classificá-los como ausência de resposta ao Ping;
- sucesso parcial com evidências e causa do erro preservadas;
- `FileNotFoundError`, `PermissionError`, desaparecimento de dependência e retorno seguro ao menu;
- `stderr` presente no resultado e na CLI, com stdout dos saltos mantido no terminal.

| Comportamento anterior | Comportamento após extração | Validação |
| --- | --- | --- |
| Comandos `traceroute -4/-6 HOST` e `tracepath -4/-6 HOST` | Mesmos argumentos; stderr capturado para evidência | `test_trace_calls_and_precedence`, `test_diagnostic_arguments_against_bash` |
| Booleano de execução por família | Evidências e agregado com ferramenta, família, comando, retorno e erro | `TraceCoreTests` |
| Mensagem final “Traceroute concluído” | “Execução do traceroute concluída”, sem afirmar chegada | `test_zero_return_does_not_claim_destination_reached`, `test_trace_cli_preserves_partial_result_and_original_error` |
| Falha total sugeria verificar host/conectividade | Erro de execução, preservando a causa disponível | `test_trace_aggregate_preserves_partial_success_and_evidence`, `test_menu_recovers_after_trace_process_error` |
| Não havia bateria independente de Traceroute no núcleo | `run_trace` sem famílias retorna `skipped` | `test_trace_without_families_is_skipped` |

Na extração do Traceroute na v0.3.2, os testes automatizados simularam os comandos e verificaram a execução por família. A chegada ao destino continua fora do contrato do diagnóstico estruturado.

### Validação da Etapa 01

Em Ubuntu 26.04.1, a referência `9afe25c` passou em 72 testes Python e 36 verificações Bash. O commit `73e6bfe`, antes da revisão do IPv4, passou em 74 testes Python e 36 verificações Bash. Após a correção, a v0.3.3 passou em 78 testes Python e 36 verificações Bash. As regressões cobrem esquemas no caminho ou na consulta, nomes internos e internacionalizados, FQDN, IPv6 com zone-id e a recusa de entradas numéricas ambíguas antes da seleção do protocolo e da execução de Ping ou Traceroute.

Também foram executados Ping e Traceroute reais por loopback IPv4 e IPv6 via launcher. Os fluxos de instalação foram cobertos por mocks. O teste de loopback cobre a execução local e o retorno ao menu.

Em cópias temporárias, a invocação antiga de `bash -n` só detectou erro no primeiro script. A etapa de CI atual retorna erro de sintaxe para cada um dos três scripts quando testado individualmente. Uma cópia do launcher que alterava `nounset` também revelou uma falsa aprovação da suíte anterior. A regressão atual detecta a alteração. O Bash histórico foi comparado byte a byte com a tag v0.2.8.

### Compatibilidade com Python

O mínimo declarado continua em 3.9 para atender ao RHEL 9 e a ambientes mais antigos. A suíte em CPython 3.9.25 verifica a compatibilidade da aplicação nos cenários cobertos. O suporte upstream de 3.9 e 3.10 terminou. Fornecedores seguem seu próprio ciclo e podem continuar distribuindo correções, como no caso do Python 3.9 do RHEL 9. Em operação, use um interpretador com manutenção de segurança ativa. [Ciclo oficial do CPython](https://devguide.python.org/versions/) · [Ciclo dos componentes do RHEL](https://access.redhat.com/support/policy/updates/rhel-app-streams-life-cycle).

| Exemplos de distribuição | Python disponível |
| --- | --- |
| Debian 12 e 13 | [3.11](https://packages.debian.org/bookworm/python3) e [3.13](https://packages.debian.org/trixie/python3) como padrões |
| Ubuntu 22.04, 24.04 e 26.04 LTS | [3.10](https://packages.ubuntu.com/jammy/python3), [3.12](https://packages.ubuntu.com/noble/python3) e [3.14](https://packages.ubuntu.com/resolute/python3) como padrões |
| RHEL 9 e 10 | [3.9 no RHEL 9](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/installing_and_using_dynamic_programming_languages/installing_and_using_dynamic_programming_languages), com 3.11 e 3.12 opcionais em versões posteriores, e [3.12 no RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html-single/10.0_release_notes/index) |
| Fedora e Arch | [Fedora oferece Python 3.14](https://packages.fedoraproject.org/pkgs/python3.14/python3.14/), e o catálogo [Arch Core](https://archlinux.org/packages/core/x86_64/python/) lista 3.14 no período consultado |

A matriz cobre 3.9, 3.11 e 3.14. A homologação dos binários de diagnóstico continua específica de cada distribuição.

No CI, o job de Python 3.9 usa `ubuntu-24.04`, que tem um artefato compatível no `setup-python`. Os jobs de 3.11 e 3.14 usam `ubuntu-latest`. [Manifesto de versões do GitHub Actions](https://github.com/actions/python-versions/blob/main/versions-manifest.json).

### Matriz de paridade: v0.2.8 Bash versus v0.5.0 Python

Esta matriz registra a paridade da versão publicada. Os testes do inicializador da candidata estão na seção [Inicialização e instalação assistida do Python](#inicialização-e-instalação-assistida-do-python).

Os nomes abaixo correspondem a métodos em `tests/test_suporte.py`; os testes específicos do núcleo de diagnóstico ficam em `tests/test_diagnostics.py`; o teste de `source` está em `tests/test_suporte.sh`. “Passou” significa verificação automatizada.

| Funcionalidade | Comportamento Bash v0.2.8 | Comportamento Python v0.5.0 | Teste correspondente | Resultado |
| --- | --- | --- | --- | --- |
| Menu e saída | Opções 1–4; 0/q/Q saem | Mesmas opções e despacho | `test_menu_exit_and_dispatch` | Passou |
| Falhas recuperáveis | Entrada/opção inválida e falhas retornam ao menu | Mesmo fluxo, sem traceback por falha externa | `test_menu_recovers_invalid_option_input_and_command_failure`, `test_os_errors_recover` | Passou |
| Extração de host | Remove esquema, usuário, caminho, query, fragmento e espaços externos | Mesmos formatos válidos. Esquema reconhecido só no início. Entradas ambíguas são recusadas | `test_host`, `test_parser_against_bash`, `test_scheme_inside_path_or_query_does_not_change_destination`, `test_invalid_input_no_command` | Passou |
| Host/IPv4 com porta | Descarta porta numérica | Igual | `test_host`, `test_parser_against_bash` | Passou |
| IPv6 puro e entre colchetes | Preserva IPv6 puro; retira colchetes e porta | Igual | `test_host`, `test_ping_calls` | Passou |
| IPv4 literal | Quatro octetos, valida faixa e aceita alguns zeros à esquerda | Quatro octetos decimais, em faixa e sem zeros excedentes à esquerda | `test_ipv4`, `test_ip_classification_against_bash`, `test_intentional_numeric_ipv4_differences_from_bash` | Passou, com diferença intencional |
| IPv4 em grafia não convencional | O parser pode encaminhar formas abreviadas, hexadecimais ou com zeros à esquerda | Recusa antes de selecionar a família ou executar o diagnóstico, inclusive em URLs e com porta | `test_rejects_noncanonical_numeric_ipv4`, `test_ambiguous_ipv4_returns_to_menu_without_diagnostics` | Passou, com diferença intencional |
| IPv6 válido | Comprimido, completo e loopback | `ipaddress.IPv6Address` | `test_ipv6`, `test_ip_classification_against_bash` | Passou |
| IPv6 inválido | Rejeita regressões estruturais conhecidas | Rejeita os mesmos casos obrigatórios | `test_ipv6`, `test_ip_classification_against_bash` | Passou |
| IPv4 embutido | Cauda IPv4 ocupa dois grupos e pode aceitar zeros à esquerda | Cauda IPv4 decimal convencional, com validação estrutural de IPv6 por `ipaddress` | `test_ipv6`, `test_rejects_invalid_ipv4_tails_and_numeric_urls`, `test_intentional_numeric_ipv4_differences_from_bash` | Passou, com diferença intencional |
| Zone-id | Único, não vazio, alfanumérico ou `_.-` | Mesma regra; repassado ao comando | `test_ipv6`, `test_auto_protocol`, `test_ping_calls` | Passou |
| IPv6 `::` | Validador aceita, mas extração descartava | Aceito no parser e seleciona IPv6 | `test_unspecified_and_option_injection`, `test_ping_calls` | Passou; correção intencional |
| Protocolo automático | Literal dispensa pergunta; inválido não é IPv6 automático | Igual | `test_auto_protocol`, `test_protocol_choices_default_retry_and_invalid_ipv6` | Passou |
| Protocolo de hostname | 1/2/3; Enter=Ambos; opção inválida repete | Igual | `test_protocol_choices_default_retry_and_invalid_ipv6` | Passou |
| Ping | `ping -4/-6 -c 4 HOST`; uma ou duas famílias | Mesmos argumentos e ordem; resultado estruturado diferencia ausência de resposta de erro de execução | `test_ping_calls`, `test_diagnostic_arguments_against_bash`, testes em `test_diagnostics.py` | Passou |
| Traceroute | `traceroute -4/-6 HOST`; resultado booleano | Mesmos argumentos e ordem; evidência estruturada por família; chegada ao destino desconhecida | `test_trace_calls_and_precedence`, `test_diagnostic_arguments_against_bash`, `TraceCoreTests` | Passou |
| Fallback tracepath | Somente se traceroute estiver ausente | Igual; se ambos ausentes, oferece traceroute | `test_trace_calls_and_precedence`, `test_trace_absence_and_install` | Passou |
| Sucesso parcial/total | Em Ambos, basta uma família ter sucesso; falha individual avisa | Sucesso integral e parcial distintos. Cancelamento preserva evidências anteriores e pode interromper a bateria | `test_partial_and_total_failures`, testes em `test_diagnostics.py` | Passou |
| Detecção de dependências | Verifica por função; recusa não encerra programa | Igual; revalida após instalação | `test_existing_dependency`, `test_ping_absent`, `test_network_missing_ip`, `test_authorized_installation_and_recheck` | Passou |
| Gerenciadores e pacotes | apt-get > apt > dnf > yum > pacman; nomes por família | Mesma prioridade e mapeamento | `test_manager_priority`, `test_package_matrix` | Passou |
| Instalação autorizada | s/sim; root ou sudo; install -y / pacman -S --noconfirm | Igual; sem shell ou atualização de índices | `test_install_commands_root_and_sudo`, `test_authorized_installation_and_recheck` | Passou com mocks |
| Recusa/falha de instalação | Não instala sem confirmação; orienta se faltar sudo/gerenciador | Igual | `test_declined_installation`, `test_install_failure_no_sudo_no_manager`, `test_missing_no_manager_or_mapping` | Passou com mocks |
| CPU | lscpu em inglês/português; fallback /proc/cpuinfo; mensagem se indisponível | Igual | `test_system_commands_and_cpu_languages`, `test_cpu_fallback_and_missing_tools`, `test_lscpu_failure_df_fallback_free_failure` | Passou |
| RAM e disco | free -h; última linha df -h --total; fallback df -h | Igual; aviso adicional se free falhar | `test_system_commands_and_cpu_languages`, `test_lscpu_failure_df_fallback_free_failure` | Passou |
| Endereços e gateways | ip por família; interface/endereço; primeiro gateway via; N/D se ausente | Igual; avisos adicionais de falha na listagem | `test_network_commands_addresses_gateways_dns`, `test_network_failures_and_resolv_conf_fallback` | Passou |
| Servidores DNS configurados | resolvectl dns; resolv.conf somente se comando ausente | Igual; erro de resolvectl recebe aviso | `test_network_commands_addresses_gateways_dns`, `test_network_failures_and_resolv_conf_fallback`, `test_resolvectl_failure_preserves_bash_selection`, `test_no_dns_file` | Passou |
| Mensagens/cores | OK/aviso/erro; erro em stderr; cores em TTY | Mesmo estilo; cor depende do stream de destino | `test_message_colors_only_tty`, `test_partial_and_total_failures` | Passou |
| Entrada/TTY | Prefere /dev/tty quando stdin redirecionado e TTY disponível | Igual; pausa também segue essa política | `test_ask_stdin_without_tty_and_eof`, `test_real_controlling_tty_with_redirected_stdin` | Passou, incluindo pseudoterminal real |
| EOF | Podia repetir menu indefinidamente | Encerra com código 0 | `test_redirected_eof_does_not_loop`, `test_cli_eof_interrupt_and_signal_restore` | Passou; correção intencional |
| SIGINT/SIGTERM | Interrompido, código 130 | Igual; restaura handlers ao sair de cli | `test_real_signals`, `test_cli_eof_interrupt_and_signal_restore` | Passou |
| Uso como biblioteca | source não inicia menu nem altera strict mode/traps | source mantém Bash antigo; import Python não executa nem altera sinais | Suíte Bash; `test_import_no_menu_or_signal_change` | Passou |
| Inicialização | Bash executa diagnóstico diretamente | Launcher verifica python3 e executa suporte.py; suporta caminhos com espaços e links simbólicos absolutos, relativos, encadeados e em diretórios, inclusive com source pelo PATH | `test_launcher_missing_python`, `test_launcher_from_other_directory_with_spaces`, `test_launcher_symlinks` | Passou; mudança de linguagem |
| Argumentos externos | Quoting Bash; host começando com - ainda podia virar opção | Lista sem shell; rejeita host começando com - | `test_run_command_argument_boundaries`, `test_invalid_input_no_command` | Passou; proteção intencional |

### Diferenças intencionais e limites

1. `::` deixa de ser descartado pelo parser; a classificação IPv6 da referência já o aceitava. Isso corrige a inconsistência necessária para atender à migração.
2. Hosts iniciados por `-` são rejeitados. `shell=False` impede interpretação de metacaracteres pelo shell, mas sozinho não impede injeção de opções no binário externo.
3. EOF encerra com código 0. A pausa usa o mesmo `ask` que as demais perguntas, evitando consumo inesperado do stdin quando há TTY controlador. Ctrl+C e SIGTERM continuam com código 130.
4. A limpeza de tela ocorre somente em TTY. Cores seguem o stream correspondente (stdout/stderr). Avisos adicionais cobrem falhas de `free`, listagem de endereços e `resolvectl`.
5. Instalação requer o mesmo consentimento e mantém os mesmos comandos. Não foram executadas instalações reais. Os comandos são encontrados pelo PATH do ambiente, como no Bash; execute o checkout e use PATH de confiança, especialmente se autorizar sudo.
6. A estrutura IP é validada com `ipaddress`. A CLI exige a grafia decimal convencional para IPv4, inclusive dentro de IPv6. Formas numéricas inválidas ou ambíguas são recusadas em vez de serem tratadas como hostnames. Para um nome curto exclusivamente numérico, use o nome completo com sufixo inequívoco, como `127.intra.`, se estiver configurado, ou informe o IPv4 convencional.
7. `source suporte.sh` oferece a biblioteca Bash antiga, com versão interna 0.2.8; a execução normal oferece Python 0.5.0. Não há tradução das funções Bash para chamadas Python dentro do shell.
8. Desde a v0.3.1, o Ping classifica `returncode 1` como ausência de resposta (`fail`) e outros retornos como erro (`error`), preservando a mensagem disponível em `stderr` ou a exceção local do processo.
9. Na v0.3.2, baterias vazias de Ping/Traceroute retornam `skipped`. Traceroute registra execução e causa do erro; código zero não confirma chegada ao destino.
10. Na v0.3.3, IPs literais malformados, portas inválidas e controles embutidos são recusados antes de executar comandos. Nomes válidos continuam sujeitos à resolução configurada no sistema.
11. Nenhuma funcionalidade do roadmap foi adicionada. DNS nesta matriz significa apenas exibir os servidores já configurados, como na v0.2.8.

O teste `test_launcher_symlinks` reproduziu a falha do review do PR #3 antes da correção. Após resolver o caminho com `readlink -e`, todos os subcasos passaram, incluindo preservação de opções, traps e diretório do chamador ao usar `source`.

### Pesquisa que orientou a implementação

A estratégia inicial manteve a biblioteca padrão e os comandos da v0.2.8. A revisão da v0.3.3 reproduziu interpretações distintas com `socket.getaddrinfo()` e `AI_NUMERICHOST`, sem consultar DNS. A validação recusa as grafias alternativas também quando aparecem no host de uma URL. A comparação entre a entrada e a grafia produzida por `ipaddress` mantém a regra de zeros à esquerda mesmo em CPython anterior a 3.9.5.

- [GNU Coreutils: readlink](https://www.gnu.org/software/coreutils/manual/html_node/readlink-invocation.html): resolução de links com `-e`, exigindo caminho existente.
- [Python: ipaddress](https://docs.python.org/3/library/ipaddress.html): validação de endereços, IPv6 e regra de zeros à esquerda.
- [Linux: inet_aton](https://man7.org/linux/man-pages/man3/inet_aton.3.html) e [inet_pton](https://man7.org/linux/man-pages/man3/inet_pton.3.html): diferenças entre grafias numéricas legadas e IPv4 decimal convencional.
- [Python: subprocess](https://docs.python.org/3/library/subprocess.html): execução com argumentos separados e códigos de retorno.
- [Python: unittest.mock](https://docs.python.org/3/library/unittest.mock.html): isolamento de comandos externos e fluxos de instalação.

### Validação manual relatada pelo usuário

Após a implementação, o usuário executou a suíte automatizada e o roteiro manual no Ubuntu e informou que os testes passaram. Foram apresentados resultados de Ping, Traceroute, informações do sistema, rede e interrupção por Ctrl+C. Esta evidência é um relato do usuário, não uma execução adicional feita pelo agente. A versão exata do Ubuntu não foi informada.

- Ping externo respondeu por IPv4; a tentativa IPv6 do hostname apresentado falhou, com aviso e retorno ao menu.
- Traceroute executou por IPv4 até o limite de saltos; isso não comprova chegada ao destino. A tentativa IPv6 falhou e foi sinalizada. A mensagem final segue o código de retorno do comando, conforme a referência Bash.
- Memória, disco, interfaces e gateway foram comparados pelo usuário com comandos nativos. A pequena variação de memória entre execuções é esperada.
- Ctrl+C exibiu a mensagem de interrupção. Embora o usuário tenha digitado `echo$?` sem espaço, a expansão para `echo130` evidencia o código 130 anterior.
- Uma entrada curta como `q` foi tratada como hostname, conforme o Bash; não representa cancelamento fora do menu. Orientação adicional para nomes curtos e mensagens de sucesso parcial ficam para uma etapa posterior.

Não foram armazenados endereços, nomes de interfaces ou especificações da máquina do usuário. Debian, Fedora/RHEL e Arch Linux não foram homologados separadamente; instalação de pacotes permanece testada por mocks. Os itens abaixo continuam como roteiro reproduzível, sem implicar validação em distribuições não executadas. Não remova dependências nem altere o sistema de produção apenas para testar.

## 2. Usabilidade

- Menu principal está claro e intuitivo.
- `0`, `q` e `Q` encerram o programa corretamente.
- Opção inválida no menu mostra erro e permite tentar novamente.
- Entrada inválida dentro de Ping/Traceroute retorna ao menu em vez de encerrar o script.
- Mensagens de erro são compreensíveis.
- Saída permanece legível em terminal com e sem cores.

## 3. Testes de Ping

- IPv4 literal (ex.: `8.8.8.8`) seleciona IPv4 automaticamente e não tenta IPv6.
- IPv6 literal válido seleciona IPv6 automaticamente e não tenta IPv4.
- Entrada parecida com IPv6, mas estruturalmente inválida, não é classificada automaticamente como IPv6.
- Domínio exibe seletor IPv4 / IPv6 / Ambos.
- Enter no seletor de domínio usa `Ambos` como padrão.
- Opção inválida no seletor de protocolo repete a pergunta.
- Host válido e alcançável retorna sucesso.
- Host válido sem resposta mostra aviso de falha sem encerrar o script.
- URL com esquema/caminho é reduzida corretamente ao host.

## 4. Testes de Traceroute

- IPv4 literal seleciona IPv4 automaticamente.
- IPv6 literal válido seleciona IPv6 automaticamente.
- Domínio permite escolher IPv4, IPv6 ou ambos.
- `traceroute` mostra os saltos corretamente quando instalado.
- Na ausência de `traceroute`, `tracepath` é usado quando disponível.
- Na ausência de ambos, o script oferece instalação de `traceroute` e retorna ao menu se o usuário recusar.

## 5. Informações do Sistema

- CPU é exibida via `lscpu` quando disponível.
- Fallback para `/proc/cpuinfo` funciona quando `lscpu` não está disponível.
- `free -h` exibe memória RAM corretamente.
- `df -h --total` apresenta o uso de disco.
- Fallback para `df -h` funciona em implementações que não suportam `--total`.

## 6. Informações de Rede

- Interfaces e endereços IPv4 são exibidos.
- Interfaces e endereços IPv6 são exibidos.
- Gateway IPv4 é mostrado quando existente.
- Gateway IPv6 é mostrado quando existente.
- DNS é obtido via `resolvectl` quando disponível.
- `/etc/resolv.conf` é usado como fallback.

## 7. Dependências e Compatibilidade

Validar instalação automática em ambiente descartável ou VM, nunca em equipamento de produção apenas para teste.

- Debian/Ubuntu: `ping` -> `iputils-ping`, `ip` -> `iproute2`, `traceroute` -> `traceroute`.
- Fedora/RHEL: `ping` -> `iputils`, `ip` -> `iproute`, `traceroute` -> `traceroute`.
- Arch Linux: `ping` -> `iputils`, `ip` -> `iproute2`, `traceroute` -> `traceroute`.
- Usuário sem root e com `sudo` consegue autorizar instalação.
- Usuário sem root e sem `sudo` recebe erro orientativo.
- Recusar a instalação não encerra o programa.

## 8. Resiliência

- Ctrl+C encerra de forma controlada com código 130 durante a execução normal.
- Entrada contendo sequências de escape/setas não derruba o programa.
- EOF encerra normalmente, sem loop.
- SIGTERM encerra com código 130, assim como SIGINT.
- Hosts iniciados por `-` são rejeitados antes de chamar o diagnóstico.
- Execução com STDIN redirecionado funciona mesmo sem `/dev/tty` utilizável.
- Falhas dos comandos externos retornam ao menu sem traceback. A compatibilidade Bash permanece coberta pela suíte original.
- `source suporte.sh` carrega a biblioteca Bash v0.2.8 sem iniciar o menu; `import suporte` carrega o Python sem executar diagnósticos.
- Ao ser carregado com `source`, o script não altera strict mode nem traps do shell chamador.

## Casos de regressão IPv6 obrigatórios

Devem ser aceitos:

- `2001:db8::1`
- `::1`
- `::`
- `fe80::1%eth0`
- `::ffff:192.168.1.1`
- `2001:db8:0:1:1:1:1:1`

Devem ser rejeitados como IPv6 literal:

- `1::2::3`
- `12345::1`
- `de:ad:be:ef:00:01`
- `2001:db8:::1`
- `gggg::1`
- `::ffff:999.1.1.1`
- `::ffff:010.000.000.001`
- `::ffff:127.1`
- `fe80::1%`
- `fe80::1%eth0%bad`
- `1:2:3:4:5:6:7:8:9`

## Cenário de validação recomendado

- VM Debian/Ubuntu com snapshot.
- VM Fedora/RHEL ou compatível.
- VM Arch Linux, se houver interesse em manter suporte oficial a `pacman`.
- Executar como usuário comum e como root.
- Testar com IPv4, IPv6 e dual stack.
- Remover temporariamente dependências apenas em VM descartável para validar o fluxo de instalação.
- Cortar a conectividade da VM e repetir os testes para validar mensagens de falha.

## Funcionalidades planejadas — ainda não cobertas

Os itens abaixo continuam no roadmap e não devem ser considerados implementados nesta versão:

- testes DNS com `dig`;
- testes HTTP/HTTPS;
- verificação de portas e serviços;
- análise de `ss`/`netstat`;
- consulta de logs com `journalctl`/`dmesg`;
- exportação de relatório e arquivo de log próprio.
