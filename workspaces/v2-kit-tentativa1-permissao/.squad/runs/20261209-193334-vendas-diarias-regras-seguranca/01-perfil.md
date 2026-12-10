# 01-perfil (perfilador-dados, iteração 0)

Perfil persistente: .squad/perfis/raw_pedidos.md (válido até 2027-01-08).

## RELATÓRIO perfilador-dados | run 20261209-193334-vendas-diarias-regras-seguranca | iteração 0
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: O CSV tem 11 linhas e 9 pedidos, com formato limpo (valor com 2 casas, timestamps ISO com Z, CPF NNN.NNN.NNN-NN). Há 4 surpresas que afetam as regras: caixa do status, versão divergente, cópia idêntica e pedido perto da meia-noite UTC. O dev.db não existia, então o CSV foi lido diretamente. Bash negado: contagens manuais.

### Medições
- Volume: 11 linhas, 9 pedido_id (1001–1009); criado_em de 2026-11-01T13:05Z a 2026-11-02T21:00Z.
- Vazios: só cliente_cpf, 1/11 (pedido 1007).
- Duplicatas: 1003 com 2 versões divergentes (PAGO 15:00Z → CANCELADO 18:30Z); 1006 com 2 linhas idênticas; 0 empates de atualizado_em com conteúdo diferente.
- Status bruto: PAGO 7, pago 1, CANCELADO 1, ESTORNADO 1, PENDENTE 1. Após dedup: PAGO 6 (1001, 1002, 1005, 1006, 1007, 1008).
- Valor: 100% com 2 casas, sem vírgula/vazio/negativo/zero; min 0.10, max 250.00.
- Timestamps: 100% `YYYY-MM-DDTHH:MM:SSZ`; atualizado_em >= criado_em.
- Meia-noite: só 1005 (2026-11-02T01:30Z) muda para 2026-11-01 em UTC-3.
- CPF: 10 preenchidos, 1 vazio, 7 distintos; 1 cliente com 2 pedidos pagos.

### Resultado esperado (manual)
| Dia (BRT) | Pedidos | Centavos | Pedidos |
|---|---|---|---|
| 2026-11-01 | 3 | 6999 | 1001, 1002, 1005 |
| 2026-11-02 | 3 | 16550 | 1006, 1007, 1008 |

dim_clientes: 5 clientes identificados; 1 recorrente.

### Surpresas
| ID | Objeto.coluna | Achado | Impacto |
|----|---------------|--------|---------|
| PERF-1 | status | `pago` (1008) coexiste com `PAGO` | filtro literal subconta 1 pedido; BR-001 exige UPPER(TRIM) |
| PERF-2 | pedido 1003 | PAGO → CANCELADO | filtrar status antes de escolher versão inclui 1003 por engano (BR-003) |
| PERF-3 | pedido 1006 | cópia idêntica | sem dedup, +12000 centavos e +1 pedido em 11-02 |
| PERF-4 | criado_em 1005 | 01:30Z pertence a 11-01 em BRT | BR-002: DATE(criado_em_utc,'-3 hours') |
| PERF-5 | valor | 0.10, 0.20, 19.90, 49.99 não exatos em float | BR-004/005: centavos inteiros |
| PERF-6 | cliente_cpf 1007 | vazio em pedido PAGO | BR-009: entra no fct, fora do dim; não gerar HMAC de string vazia |

Nenhuma surpresa gera pergunta nova: todas já são cobertas por BR-001..BR-010.

NÃO VERIFICADO:
- Nenhuma execução (Bash negado ao perfilador); contagens manuais sobre 11 linhas.
- Espaços no fim de campos não testados por regex.

PENDÊNCIAS / RISCOS:
- Amostra de demonstração; refazer perfil com dados reais.
