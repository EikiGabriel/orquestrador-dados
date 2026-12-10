# 01-perfil (run 20261210-162103, modo G)
Perfil completo reutilizável: .squad/perfis/pedidos.md (11 linhas, 9 pedidos, 2026-11-01..02).

SURPRESAS:
| ID | objeto.coluna | achado | evidência | impacto | vira pergunta de regra? |
|---|---|---|---|---|---|
| S1 | raw_pedidos (run_pipeline.py) | raw é anexado a cada execução, sem truncar | INSERT sem DELETE, CREATE IF NOT EXISTS | 2ª execução duplica linhas; versões idênticas somem na dedup, mas conta/soma sem dedup dobra; afeta gate data.idempotencia | não (defeito técnico; cobrir por teste) |
| S2 | pedidos.status | `pago` minúsculo (1008) | 1 linha | sem normalização perde venda de 10.00 | não (BR-001 cobre) |
| S3 | pedidos.pedido_id 1003 | 2 versões, PAGO -> CANCELADO | atualizado_em 15:00 vs 18:30 | vigente = CANCELADO, fora das vendas | não (BR-003) |
| S4 | pedidos.pedido_id 1006 | 2 cópias idênticas | mesmo conteúdo | conta uma vez | não (BR-003) |
| S5 | pedidos.criado_em_utc 1005 | 01:30Z vira 22:30 do dia anterior em UTC-3 | 2026-11-02T01:30Z | venda de 49.99 cai em 11-01 | não (BR-002) |
| S6 | pedidos.valor | REAL na staging; 0.10 e 0.20 presentes | CAST AS REAL | soma flutua, viola BR-004 | não (BR-004) |
| S7 | pedidos.cliente_cpf | todos mascarados (###.###.###-##); 1 vazio (1007); 8 de 10 com DV inválido | contagem | BR-009 manda só dígitos sem checar DV; 1007 fora de dim_clientes, dentro das vendas | não (BR-008/009 cobrem) |
| S8 | pedidos (empate) | nenhum empate (pedido_id, atualizado_em) com conteúdo diferente | 0 casos | BR-011 não é exercitada pelo dado real; exige teste adversarial | não |
| S9 | pedidos.cliente_cpf 1001/1005 | mesmo CPF em 2 pedidos pagos | 123.***.***-09 | cliente recorrente (BR-010) com 2 pedidos | não |

Nenhuma surpresa exige nova pergunta de regra.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: dado-inesperado
cmds: ok=4 falha=0 nv=0
-->
