# Perfil: data/raw/pedidos.csv e stg_pedidos
Data: 2026-12-10 | Validade: 30 dias (até 2027-01-09) | Engine: SQLite dev (arquivo CSV lido com python3 -I csv) | Amostra: arquivo inteiro (11 linhas < 100000)
Comando: python3 -I (csv.DictReader + regex de dígitos + cálculo do dígito verificador); CPF mascarado, nada em claro.

## Volume e chaves
- 11 linhas de dados, 9 pedido_id distintos (1001-1009), período criado_em_utc 2026-11-01 a 2026-11-02. UTF-8, sem CR.
- Duplicatas por pedido_id: 1003 (2 versões: PAGO -> CANCELADO, atualizado_em diferente) e 1006 (2 cópias 100% idênticas).
- Empate (pedido_id, atualizado_em_utc) com conteúdo diferente: 0 casos neste arquivo (BR-011 não é exercitada pelos dados).
- Joins: cliente = CPF; 1001 e 1005 compartilham o mesmo CPF (1:N, cliente recorrente); 1007 sem CPF (órfão de cliente).

## Colunas (todas TEXT no raw; staging tipa pedido_id INTEGER, valor REAL)
| coluna | nulos/vazios | observado |
|---|---|---|
| pedido_id | 0 | inteiro puro |
| cliente_cpf | 1 de 11 (9%) | 10 preenchidos, todos com máscara (###.###.###-##), 11 dígitos; dígito verificador: 2 válidos (123.***.***-09 x2 linhas, 987.***.***-00), 8 linhas inválidas (111.***.***-44, 555..., 222... x2, 333..., 444...) |
| status | 0 | PAGO(6 linhas), CANCELADO, ESTORNADO, PENDENTE, `pago` minúsculo (1008). Sem espaços nas bordas neste arquivo, mas BR-001 exige trim |
| valor | 0 | ponto decimal, sempre 2 casas, sem vírgula, sem negativos; 0.10 e 0.20 (armadilha de float), min 0.10 max 250.00 |
| criado_em_utc / atualizado_em_utc | 0 | ISO-8601 `YYYY-MM-DDTHH:MM:SSZ`, texto |

## Datas e fuso
- Perto da meia-noite UTC-3: 1005 criado 2026-11-02T01:30Z = 2026-11-01 22:30 em Brasília (dia da venda 11-01, não 11-02). 1008 20:00Z = 17:00, 1009 21:00Z = 18:00 (mesmo dia).
- Horário de verão: nenhuma data cai em período de DST (BR sem DST desde 2019; BR-002 fixa UTC-3).
- 1003: atualizado_em 18:30Z, mesmo dia de criação.

## Staging (sql/01_staging/stg_pedidos.sql)
- Só faz CAST; não normaliza status, não deduplica, não converte fuso, valor em REAL (viola BR-004), mantém cliente_cpf (ok só em staging, BR-005).
- run_pipeline.py faz INSERT em raw_pedidos sem limpar (CREATE IF NOT EXISTS): cada execução duplica o raw em dev.db.
