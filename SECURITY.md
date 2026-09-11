# Política de Segurança

A segurança faz parte do objetivo do Suporte Linux, especialmente porque a ferramenta executa diagnósticos locais e pode, mediante confirmação, instalar dependências com privilégios elevados.

## Como reportar uma vulnerabilidade

Não publique detalhes exploráveis em uma issue pública.

Quando o recurso estiver disponível no repositório, prefira **Security → Report a vulnerability** no GitHub. Se esse recurso não estiver habilitado, entre em contato com o mantenedor por um canal privado antes de divulgar detalhes técnicos.

Inclua, quando possível:

- versão ou commit afetado;
- distribuição e versão do sistema;
- descrição objetiva do problema;
- passos mínimos para reproduzir;
- impacto esperado;
- sugestão de correção, se houver.

Não inclua senhas, tokens, chaves privadas, dados pessoais ou informações sensíveis de terceiros.

## Escopo de segurança

Exemplos de problemas relevantes:

- injeção de argumentos ou comandos;
- execução inesperada com privilégios elevados;
- instalação de pacotes sem consentimento;
- leitura ou exposição indevida de dados locais;
- tratamento inseguro de arquivos, caminhos ou entradas do usuário;
- dependências ou fluxos que permitam execução arbitrária;
- bypass de validações usadas antes de executar ferramentas externas.

## Princípios atuais

- Comandos externos devem receber argumentos separados, evitando shell sempre que possível.
- Instalações dependem de confirmação explícita.
- Uso de `sudo` só ocorre quando necessário para uma instalação autorizada.
- Testes automatizados não devem realizar instalações ou diagnósticos de rede reais por acidente.
- A ferramenta não implementa telemetria nem envia resultados de diagnóstico para servidores remotos.

## Validação responsável

Evite testar uma suspeita de segurança em sistemas de produção, equipamentos de terceiros ou ambientes para os quais você não tenha autorização.

Correções de segurança devem incluir testes de regressão quando isso for tecnicamente viável.