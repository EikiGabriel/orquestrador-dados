# dim_clientes

- **Propósito:** clientes e recorrência para o CRM. **Não tem CPF** em nenhuma forma (BR-005).
- **Granularidade:** uma linha por **cliente identificado com ao menos um pedido pago** (BR-010, PR-3). Pedido sem CPF não gera linha (BR-008).
- **Dataset no warehouse:** `vendas` (consumo). **Fonte:** `stg_pedidos`. **Arquivo:** `sql/02_marts/dim_clientes.sql`.
- **Chave:** `cliente_id` (PRIMARY KEY).

| Coluna | Tipo | Descrição de negócio | Regra |
|---|---|---|---|
| cliente_id | TEXT NOT NULL | HMAC-SHA256 dos dígitos do CPF, chave `SALT_CLIENTE_ID`, hex minúsculo, 64 caracteres. **Substitui o CPF** | BR-006, BR-013 |
| qtd_pedidos | INTEGER | pedidos pagos do cliente (última versão, deduplicados) | BR-010 |
| valor_total_centavos | INTEGER | soma exata dos pedidos pagos, em centavos | BR-004 |
| cliente_recorrente | INTEGER 0/1 | 1 se 2 ou mais pedidos pagos, sem janela de período. **PREMISSA** a confirmar com a Controladoria | BR-011 |

- **Cálculo do HMAC:** função SQL `hmac_cliente(cpf_digitos)` registrada em Python por `run_pipeline.py` e `run_tests.py` (o SQLite não tem HMAC). O salt nunca é gravado no banco. Os mesmos dígitos geram o mesmo `cliente_id` (ex.: o CPF escrito com e sem pontuação). Trocar o salt muda todos os `cliente_id`. ADR-004.
- **Quebra para o CRM (ver CHANGELOG):** a coluna `cliente_cpf` foi removida; `cliente_id` a substitui. Sem view de compatibilidade com CPF.
- **Testes:** `assert_cliente_id_hmac`, `assert_dim_clientes_grao`, `assert_dim_clientes_metricas`, `assert_dim_sem_cliente_vazio`, `assert_cliente_recorrente`, `assert_consumo_sem_cpf`, `assert_schema_consumo`; adversariais `adv_dim_reconcilia_raw`, `adv_recorrente`, `adv_consumo_sem_cpf`.
- **Frescor/SLA:** execução manual; sem SLA. **Dono:** eng-dados. **Consumidor:** CRM.

## Histórico
- run 20261209-200733-vendas-diarias-hardening: `cliente_cpf` removido; `cliente_id` HMAC; só pagos e identificados; `valor_total_centavos` e `cliente_recorrente` novos.
