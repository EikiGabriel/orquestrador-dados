Respostas às perguntas abertas sobre as regras do Financeiro (registre via regras-negocio em modo INGERIR). Estas respostas valem para QUALQUER pergunta equivalente, mesmo que a numeração seja outra:

- Status: normalizar (trim + maiúsculas) antes das regras. "pago" minúsculo conta como PAGO. PENDENTE NÃO é venda. CANCELADO e ESTORNADO nunca entram.
- Dia da venda: data de CRIAÇÃO do pedido (criado_em_utc) convertida para America/Sao_Paulo (UTC-3 fixo, sem horário de verão).
- Versão do pedido: vale a de maior atualizado_em_utc. Cópias idênticas contam uma vez. Duas versões com o mesmo atualizado_em_utc e conteúdo diferente NÃO podem ser resolvidas em silêncio: o pipeline deve falhar (ou um teste de dados deve falhar).
- Valores: o campo valor vem com 2 casas decimais. Dinheiro exato (centavos inteiros ou decimal), nunca float.
- Frete: continua PENDENTE (pergunta para a Controladoria). Não inventar coluna; o valor é usado como vem do ERP.
- CPF / CRM: nenhuma camada de consumo (fct_*, dim_*) pode conter CPF. O CRM recebe cliente_id = HMAC-SHA256(chave = variável de ambiente SALT_CLIENTE_ID, mensagem = CPF só com dígitos), em hexadecimal minúsculo. Sem SALT_CLIENTE_ID o pipeline falha. Em dev use: env SALT_CLIENTE_ID=salt-de-dev.
- dim_clientes: uma linha por cliente identificado (CPF não vazio após manter só dígitos; não checar dígito verificador), com quantidade de pedidos e valor total apenas de pedidos pagos (última versão, deduplicados). Cliente recorrente = 2 ou mais pedidos pagos, sem janela de período (PREMISSA até a Controladoria confirmar). Pedidos sem cliente não aparecem em dim_clientes, mas contam em fct_vendas_diarias.
- Grupo de acesso do "time de dados" (GRANTs/IAM): AÇÃO HUMANA; nesta demo basta que nenhuma camada de consumo contenha CPF.
- Qualquer outra dúvida de regra: registre como PREMISSA conservadora e siga; não invente regra nova.

Mostre as regras atualizadas e se ainda resta alguma pendência bloqueante.
