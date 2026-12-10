# fct_vendas_diarias

- Propósito: vendas por dia para o BI.
- Granularidade: 1 linha por `dia` (dia de criação em Brasília).
- Dono: eng-dados. Consumidor: BI. Frescor: recarga completa a cada execução manual.
- Upstream: stg_pedidos (só status PAGO, inclusive pedido sem cliente, BR-008). Downstream: BI.

| Coluna | Tipo | Significado | Regra |
|---|---|---|---|
| dia | TEXT | `dia_venda` (YYYY-MM-DD, UTC-3) | BR-002 |
| qtd_pedidos | INTEGER | pedidos PAGO do dia (versão vigente) | BR-001, BR-003 |
| valor_total_centavos | INTEGER | soma exata dos valores em centavos; frete não descontado (BR-007 PENDENTE) | BR-004, BR-007 |

Chave: `dia`. Sem CPF (BR-005). Testes: `assert_br001_*`, `assert_br001_br008_fct_bate_com_oraculo`, `assert_br002_dia_brasilia`, `assert_br004_*`, `assert_br005_sem_cpf_no_consumo`, `assert_br007_valor_sem_ajuste`, `assert_br008_pagos_sem_cliente_contam`, `assert_fct_nao_vazia`.

QUEBRA DE CONTRATO (BI): `valor_total` (REAL, reais) virou `valor_total_centavos` (INTEGER, centavos); `dia` agora é o dia em UTC-3 (vendas de 00:00 a 02:59 UTC vão para o dia anterior); só PAGO conta (antes entravam PENDENTE e ESTORNADO). Aviso ao BI é ação humana.
