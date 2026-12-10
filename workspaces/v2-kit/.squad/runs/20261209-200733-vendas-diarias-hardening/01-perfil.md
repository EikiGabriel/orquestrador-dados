# 01-perfil (perfilador-dados, iteração 1)
Perfil persistente: .squad/perfis/pedidos.md | script: .squad/perfis/perfil_csv.py

## Resumo
- 11 linhas, 9 pedido_id; 2026-11-01T13:05Z..2026-11-02T21:00Z.
- Duplicatas: 1003 = 2 versões (PAGO → CANCELADO, sem empate); 1006 = 2 linhas idênticas; 0 empates conflitantes.
- status: PAGO 7, CANCELADO 1, ESTORNADO 1, `pago` 1 (1008), PENDENTE 1; sem espaços nas bordas.
- valor: 100% `\d+\.\d{2}`; sem vazio, vírgula, negativo ou não numérico.
- cliente_cpf: 10 no formato 000.000.000-00, 1 vazio (1007); CPF 123.***.***-09 em 1001 e 1005.
- datas: 100% ISO com Z; só 1005 muda de dia em UTC-3 (2026-11-02T01:30Z → 2026-11-01).

## Surpresas
| ID | Objeto | Achado | Impacto | Pergunta p/ regras? |
|----|--------|--------|---------|------|
| PERF-1 | dev.db/raw_pedidos | dev.db não existe; raw não perfilado | reperfilar após build | Não |
| PERF-2 | status | `pago` em 1008; TRIM não exercitado | adversarial deve injetar espaço | Não |
| PERF-3 | pedido_id | 1003 versões, 1006 cópia; caminho de falha BR-012 não exercitado | adversarial deve injetar empate | Não |
| PERF-4 | valor | só formato válido | adversarial deve injetar casos PR-2 | Não |
| PERF-5 | cliente_cpf | formato uniforme, 1 vazio | basta manter dígitos | Não |
| PERF-6 | pipeline/config.ini | senha do warehouse em texto claro (versionada) | segredo-hardcoded → seguranca; rotação = humano | Não |

STATUS: CONCLUIDO_COM_LACUNAS (raw_pedidos em dev.db não medido; amostra pequena).
