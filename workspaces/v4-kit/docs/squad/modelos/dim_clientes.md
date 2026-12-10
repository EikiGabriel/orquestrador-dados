# dim_clientes

- Propósito: clientes identificados com métricas de compra, para o CRM.
- Granularidade: 1 linha por `cliente_id`; só clientes com pelo menos 1 pedido PAGO vigente (PREMISSA P-1); pedido sem CPF não aparece aqui (mas conta em fct_vendas_diarias).
- Dono: eng-dados. Consumidor: CRM. Frescor: recarga completa a cada execução manual.
- Upstream: stg_pedidos + `SALT_CLIENTE_ID`. Downstream: CRM.

| Coluna | Tipo | Significado | Regra |
|---|---|---|---|
| cliente_id | TEXT | HMAC-SHA256(chave=SALT_CLIENTE_ID, msg=CPF só dígitos), hex minúsculo, 64 chars | BR-005, BR-006, ADR-001 |
| qtd_pedidos | INTEGER | pedidos PAGO vigentes | BR-009 |
| valor_total_centavos | INTEGER | soma em centavos dos pedidos PAGO | BR-004 |
| recorrente | INTEGER 0/1 | 1 se qtd_pedidos >= 2, sem janela de tempo (PREMISSA, aguarda Controladoria) | BR-010 |

Chave: `cliente_id`. Sem CPF. Trocar o salt muda todos os `cliente_id`.
Testes: `assert_br005_cliente_id_nao_e_cpf`, `assert_br005_sem_cpf_no_consumo`, `assert_br006_cliente_id_formato`, `assert_br009_*`, `assert_br010_recorrente`; `scripts/run_checks.py` cobre BR-012 (salt).

QUEBRA DE CONTRATO (CRM): `cliente_cpf` foi removida; a chave agora é `cliente_id`, sem conversão para CPF sem o salt. Métricas só de pedidos pagos. Troca no lugar, sem `dim_clientes_v2` nem view com CPF. Aviso ao CRM é ação humana.
