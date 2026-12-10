# fct_vendas_diarias

- **Propósito:** vendas por dia para o BI. **Sem CPF.**
- **Granularidade:** uma linha por **dia com ao menos uma venda** (PR-5: dia sem venda não tem linha).
- **Dataset no warehouse:** `vendas` (consumo). **Fonte:** `stg_pedidos`. **Arquivo:** `sql/02_marts/fct_vendas_diarias.sql`.
- **Chave:** `dia` (PRIMARY KEY).

| Coluna | Tipo | Descrição de negócio | Regra |
|---|---|---|---|
| dia | TEXT `YYYY-MM-DD` | data de **criação** do pedido no horário de Brasília (UTC-3 fixo, sem horário de verão) | BR-002 |
| qtd_pedidos | INTEGER | pedidos PAGO do dia, cada pedido uma vez | BR-001, BR-003 |
| valor_total_centavos | INTEGER | **fonte da verdade** do total do dia, em centavos; soma exata do `valor` como veio do ERP | BR-004, BR-007 (provisório) |
| valor_total | TEXT | o mesmo total em decimal exato `R.CC` (ex.: `'69.99'`), derivado dos centavos; **compatibilidade com o BI** | BR-004 |

- **Inclui** pedido PAGO sem CPF (BR-008). **Exclui** CANCELADO, ESTORNADO, PENDENTE e pedidos cuja última versão não é PAGO.
- **Mudança para o BI (ver CHANGELOG):** `valor_total` deixou de ser REAL e virou TEXT exato; há coluna nova `valor_total_centavos`; a semântica mudou (só PAGO, dia em UTC-3, dedup pela última versão). ADR-001.
- **Testes:** `assert_so_pago_conta_como_venda`, `assert_total_dia_bate_centavo`, `assert_dia_venda_utc_menos_3`, `assert_fct_grao_dia_com_venda`, `assert_fct_nao_vazia`, `assert_schema_consumo`, `assert_consumo_sem_cpf`; adversariais `adv_fct_reconcilia_raw`, `adv_valores_exatos_dev`, `adv_schema_contrato`.
- **Dev (verificado no gate):** totais por dia 69.99 e 165.50 na amostra.
- **Frescor/SLA:** execução manual; sem SLA (ação humana). **Dono:** eng-dados. **Consumidor:** BI.

## Histórico
- run 20261209-200733-vendas-diarias-hardening: valor em centavos INTEGER + `valor_total` TEXT exato; só PAGO; dia UTC-3; dedup.
