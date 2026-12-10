# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Pedido | Ordem de compra registrada no ERP, identificada por número. Pode chegar várias vezes (reenvio ou mudança de status). | `raw_pedidos.pedido_id`, `stg_pedidos.pedido_id` | BR-005, BR-006 |
| Versão do pedido / versão vigente | Cada envio do mesmo pedido. A vigente é a de maior `atualizado_em_utc`. Cópias idênticas contam uma vez. | linha de `raw_pedidos`; `atualizado_em_utc` | BR-005, BR-006 |
| Conflito de versão | Duas versões do mesmo pedido com o mesmo `atualizado_em_utc` e conteúdo diferente (depois de normalizar). Faz o pipeline falhar. | `raw_pedidos` | BR-006 |
| Status normalizado | `UPPER(TRIM(status))` | `stg_pedidos.status` | BR-002 |
| Venda / pedido válido | Versão vigente com status normalizado `PAGO` | resultado de dedup + filtro | BR-001, BR-012, BR-014 |
| Pedido pago | Status normalizado `PAGO` (inclui `pago` minúsculo) | `status` | BR-001, BR-002 |
| Pedido cancelado / estornado | Nunca é venda | `status IN ('CANCELADO','ESTORNADO')` | BR-001 |
| Pedido pendente | Não é venda | `status = 'PENDENTE'` | BR-001 |
| Horário de Brasília | America/Sao_Paulo, UTC-3 fixo, sem horário de verão | `datetime(ts,'-3 hours')` | BR-003 |
| Dia da venda | Data de criação do pedido em horário de Brasília | `fct_vendas_diarias.dia` ← `DATE(datetime(criado_em_utc,'-3 hours'))` | BR-003, BR-004 |
| Valor da venda | Valor do pedido em reais, 2 casas, usado como vem do ERP (frete em aberto) | `raw_pedidos.valor` (texto "19.90") → centavos INTEGER | BR-007, BR-008, BR-009 |
| Frete | Não faz parte do valor da venda. **Não existe na fonte.** Não criar coluna. | — | BR-009 |
| Total do dia | Soma exata, em centavos, das vendas do dia | `fct_vendas_diarias.valor_total_centavos` | BR-008 |
| CPF | Dado pessoal. Só existe em raw e staging. | `raw_pedidos.cliente_cpf`, `stg_pedidos.cliente_cpf` | BR-010, BR-011 |
| CPF só dígitos | CPF sem nenhum caractere fora de 0-9. O dígito verificador não é validado. | derivado de `cliente_cpf` | BR-011, BR-013 |
| Cliente / cliente identificado | Pessoa com CPF não vazio depois de manter só dígitos | `dim_clientes.cliente_id` | BR-011, BR-013, BR-014 |
| cliente_id | HMAC-SHA256(chave = env `SALT_CLIENTE_ID`, msg = CPF só dígitos), hex minúsculo com 64 caracteres | `dim_clientes.cliente_id` | BR-011 |
| SALT_CLIENTE_ID | Chave secreta do HMAC, lida do ambiente. Se faltar, o pipeline falha. Em dev: `salt-de-dev`. | variável de ambiente | BR-011 |
| Cliente recorrente | Cliente com 2 ou mais pedidos pagos, sem janela de período (PREMISSA até a Controladoria confirmar) | `dim_clientes.qtd_pedidos >= 2` | BR-015 |
| Pedido sem cliente identificado | CPF nulo ou vazio depois de manter só dígitos. Conta em vendas, fica fora de dim_clientes. | `cliente_cpf` nulo ou vazio (ex.: 1007) | BR-012, BR-013 |
| Camada de consumo | Objetos `fct_*` e `dim_*`. Nunca contêm CPF. | marts em `sql/02_marts/` | BR-010 |
| Time de dados | Único grupo com acesso a CPF. O controle de acesso é ação humana (fora da demo). | IAM/GRANTs (não implementado) | BR-010 |
| Controladoria / Financeiro | Área dona das regras de vendas (contato: Maria) | — | BR-001 a BR-015 |
