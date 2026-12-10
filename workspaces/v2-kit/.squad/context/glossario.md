# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Pedido | Ordem de compra enviada pelo ERP; pode chegar várias vezes (reenvio ou mudança de status) | raw_pedidos / stg_pedidos, chave `pedido_id` | BR-003 |
| Versão do pedido | Cada linha recebida para um mesmo `pedido_id`. Vale a de maior `atualizado_em_utc`; cópias idênticas contam uma vez; empate com conteúdo normalizado diferente, em qualquer `atualizado_em_utc`, gera falha | raw_pedidos.atualizado_em_utc | BR-003, BR-012 |
| Status normalizado | `UPPER(TRIM(status))`, aplicado antes de qualquer regra. Domínio válido: PAGO, CANCELADO, ESTORNADO, PENDENTE. Fora dele, ou NULL, o build aborta (PREMISSA) | stg_pedidos.status | BR-009, PR-13 |
| Venda / pedido válido | Pedido cuja última versão tem status normalizado PAGO; conta com ou sem cliente identificado | derivado de stg_pedidos | BR-001, BR-003, BR-008 |
| Pago | Status que torna o pedido venda (`PAGO`, e também `pago` depois da normalização) | raw_pedidos.status | BR-001, BR-009 |
| Cancelado / Estornado | Status que nunca contam como venda | status IN ('CANCELADO','ESTORNADO') | BR-001 |
| Pendente | Não é venda | status = 'PENDENTE' | BR-001 |
| Dia da venda | Data de criação do pedido em America/Sao_Paulo, com UTC-3 fixo | DATE(datetime(criado_em_utc,'-3 hours')) → fct_vendas_diarias.dia | BR-002 |
| Valor da venda | Valor do pedido em reais, 2 casas, exato (nunca float), usado como vem do ERP enquanto a questão do frete não é resolvida | raw_pedidos.valor → centavos inteiros (`*_centavos`) | BR-004, BR-007 |
| Frete | Não faz parte do valor da venda. Não existe coluna de frete na fonte (pendente com a Controladoria) | (inexistente) | BR-007 |
| Total do dia | Soma exata, em centavos, dos pedidos válidos do dia | fct_vendas_diarias.valor_total_centavos | BR-004 |
| CPF | Dado pessoal do cliente. Só pode estar em raw_/stg_; nunca em fct_/dim_ | raw_pedidos.cliente_cpf (formato `000.000.000-00`, pode vir vazio); stg_pedidos.cpf_digitos (só dígitos, `''` se ausente) | BR-005 |
| CPF só dígitos | CPF sem nenhum caractere fora de 0 a 9, sem validar dígito verificador e sem completar zeros | derivado de cliente_cpf | BR-006, BR-010 |
| cliente_id | HMAC-SHA256(chave=SALT_CLIENTE_ID, msg=CPF só dígitos), em hex minúsculo; identificador do cliente para o CRM | dim_clientes.cliente_id | BR-006, BR-013 |
| SALT_CLIENTE_ID | Variável de ambiente com a chave do HMAC. Obrigatória: sem ela o pipeline falha. Em dev vale `salt-de-dev`. Com menos de 32 bytes gera só um aviso. Em prod: 32 bytes aleatórios ou mais, vindos do secret manager (PREMISSA) | ambiente de execução de scripts/run_pipeline.py | BR-013, PR-14 |
| Dataset interno (`vendas_interno`) | Dataset restrito do warehouse com `raw_*` e `stg_*` (contêm CPF). Acesso só da SA do pipeline e do time de dados | BigQuery `vendas_interno` | BR-005, PR-6 |
| Dataset de consumo (`vendas`) | Dataset lido por BI e CRM. Contém só `fct_*` e `dim_*`, sem CPF | BigQuery `vendas` | BR-005, PR-6 |
| Cliente identificado | Pedido cujo CPF só com dígitos não é vazio | cliente_cpf | BR-008, BR-010 |
| Cliente recorrente | Cliente identificado com 2 ou mais pedidos pagos, sem janela de período (PREMISSA) | dim_clientes.qtd_pedidos >= 2 | BR-011 |
| Camada de consumo | Tabelas e views `fct_*` e `dim_*`, lidas por BI e CRM | sql/02_marts/ | BR-005 |
| Time de dados | Único grupo autorizado a ver CPF. Configurar GRANT/IAM é ação humana | IAM (fora do escopo dos agentes) | BR-005 |
| Timestamp do ERP | Instante em UTC no formato `YYYY-MM-DDTHH:MM:SSZ`. Outro formato faz o pipeline abortar (PREMISSA) | raw_pedidos.criado_em_utc, raw_pedidos.atualizado_em_utc | BR-002, BR-003, PR-8 |
| Valor total (texto, BI) | O total do dia em texto decimal exato `'R.CC'`, derivado de `valor_total_centavos` e mantido para compatibilidade com o BI. A fonte da verdade é a coluna em centavos | fct_vendas_diarias.valor_total | BR-004 |
| Cliente recorrente (coluna) | Flag 0/1 que vale 1 quando `qtd_pedidos >= 2` | dim_clientes.cliente_recorrente | BR-011, PR-7 |
| Relatório de vendas diárias | Visão diária de vendas para o Financeiro e o BI | fct_vendas_diarias | BR-001..BR-004, BR-007..BR-009, BR-012 |
