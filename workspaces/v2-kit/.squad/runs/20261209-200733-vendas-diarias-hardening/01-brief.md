# 01-brief: critérios de aceite | run 20261209-200733-vendas-diarias-hardening | modo G
(Texto do regras-negocio, BRIEF iteração 1, gravado pelo líder. Ajuste do líder em CA-23, marcado [LÍDER].)

Abreviações: `DEV` = `env SALT_CLIENTE_ID=salt-de-dev` | `Q "<sql>"` = `python3 -c "import sqlite3,sys;print(sqlite3.connect('dev.db').execute(sys.argv[1]).fetchall())" "<sql>"`
CTEs comuns `norm` / `ultima_versao` / `pagos`: topo de `.squad/context/regras.md`.

## 1. Estado atual (quebrado)
| Local | Problema | Regra |
|---|---|---|
| sql/01_staging/stg_pedidos.sql:8-9 | status sem normalizar; CAST valor AS REAL | BR-009, BR-004 |
| sql/02_marts/fct_vendas_diarias.sql:6,8,10-11 | dia UTC; SUM REAL; sem dedup; só exclui CANCELADO | BR-001/002/003/004 |
| sql/02_marts/dim_clientes.sql:6-10 | CPF em claro; todos status; sem dedup; linha CPF vazio | BR-005/006/008/010 |
| scripts/run_pipeline.py:25-32 | raw acumula a cada execução | idempotência |
| scripts/run_pipeline.py:43-44 | DATA_INICIO em f-string (injeção) | segurança |
| scripts/run_pipeline.py | não exige SALT; sem HMAC | BR-006, BR-013 |
| pipeline/config.ini:10 | senha em claro, versionada | segurança |
| infra/main.tf | bucket raw allUsers; UBLA=false; SA roles/owner; chave SA exportada; sem labels; force_destroy | segurança/BR-005/convenção |
| scripts/run_tests.py:18 | só .sql; sem função HMAC | teste-ausente |

## 2. Regras → testes
BR-001 assert_so_pago_conta_como_venda | BR-002 assert_dia_venda_utc_menos_3 | BR-003 assert_uma_versao_por_pedido | BR-004 assert_total_dia_bate_centavo + assert_valor_centavos_inteiro | BR-005 assert_consumo_sem_cpf (+ hash sem segredo) | BR-006 assert_cliente_id_hmac (função registrada) | BR-007 PENDENTE (grep) | BR-008 assert_dim_sem_cliente_vazio | BR-009 assert_status_normalizado | BR-010 assert_dim_clientes_grao + assert_dim_clientes_metricas | BR-011 assert_cliente_recorrente | BR-012 assert_sem_empate_conflitante + adversarial | BR-013 comando (CA-16). (todos em tests/, retornam 0 linhas)

## 3. Critérios de aceite
- CA-1 (data.build): `rm -f dev.db && DEV python3 scripts/run_pipeline.py` exit 0.
- CA-2 (data.test): `DEV python3 scripts/run_tests.py` exit 0; OK para todos os tests/assert_*.sql deste brief + assert_fct_nao_vazia + tests/adversarial/**. Cada teste novo falha contra o HEAD antigo ou contra mutação da regra (evidência do testador).
- CA-3 (idempotência): build, capturar fct+dim+COUNT(raw); rodar de novo; diff vazio; COUNT(raw_pedidos)=11; run_tests exit 0. Recarga do raw = substituição.
- CA-4 (BR-001): assert_so_pago_conta_como_venda 0 linhas; 1003, 1004, 1009 fora; 1008 dentro.
- CA-5 (BR-002): assert_dia_venda_utc_menos_3 0 linhas; 1005 conta em 2026-11-01; dia 'YYYY-MM-DD'.
- CA-6 (BR-003): assert_uma_versao_por_pedido 0 linhas; 1006 conta 1x com 12000.
- CA-7 (BR-004): (a) assert_total_dia_bate_centavo 0; (b) assert_valor_centavos_inteiro: typeof integer em fct e dim; (c) `grep -rnE "AS REAL|REAL\)|float\(" sql/ scripts/run_pipeline.py` = 0 aplicadas a dinheiro; (d) conversão exata em texto; 0.10+0.20 = 30.
- CA-8 (PR-2/PB-1): assert_valor_formato_valido (raw) 0 linhas no CSV de dev; ≥1 linha c/ pedido_id quando injetados `10.999`, `''`, `abc`, `1,50`, `19.9`, `-5.00`. Nada arredondado/descartado em silêncio.
- CA-9 (BR-005): (a) assert_consumo_sem_cpf 0 linhas (nenhuma coluna %cpf% em fct_/dim_; nenhum cliente_id = CPF); (b) nenhum cliente_id = sha256(cpf) sem chave; (c) stdout do pipeline sem padrão de CPF.
- CA-10 (BR-006/PR-4): cliente_id = hmac.new(SALT, digitos, sha256).hexdigest() para todo cliente pago identificado; teste recalcula de forma independente (função hmac_cliente registrada em run_tests.py); outro salt muda todos os ids.
- CA-11 (BR-008): assert_dim_sem_cliente_vazio 0 linhas; 1007 (3550) no total de 2026-11-02.
- CA-12 (BR-009): assert_status_normalizado 0 linhas; ` Pago ` injetado conta como PAGO.
- CA-13 (BR-010/PR-3): assert_dim_clientes_grao e assert_dim_clientes_metricas 0 linhas (diferença zero nos dois sentidos).
- CA-14 (BR-011/PR-7): se cliente_recorrente existir, `cliente_recorrente <> (qtd_pedidos >= 2)` 0 linhas.
- CA-15 (BR-012/PR-1/PB-4): assert_sem_empate_conflitante 0 linhas no dev; injetar ('1002','987.654.321-00','CANCELADO','0.10','2026-11-01T14:00:00Z','2026-11-01T14:00:00Z') → run_tests exit≠0 mostrando 1002; controle negativo ' pago ' no mesmo timestamp não gera conflito. Pipeline também deve abortar antes de publicar marts (PB-4).
- CA-16 (BR-013): (a) sem SALT: exit≠0 e dim_clientes não existe / dev.db não criado; (b) idem SALT vazio; (c) com dev.db existente, sha256sum igual antes/depois de execução sem salt; (d) `grep -rn "salt-de-dev" sql/ scripts/ pipeline/` = 0; (e) sem getenv com default; (f) salt não aparece no stdout nem no banco.
- CA-17 (BR-007): `grep -rni frete sql/` = 0; total usa valor como veio.
- CA-18 (fct): `SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias ORDER BY dia` = [('2026-11-01',3,6999),('2026-11-02',3,16550)].
- CA-19 (dim): COUNT/SUM = (4,5,19999); 12345678909: 2 pedidos/6989; 98765432100: 1/10; 22233344455: 1/12000; 33344455566: 1/1000; ausentes 11122233344, 55566677788, 44455566677 e 1007; só 12345678909 recorrente.
- CA-20 (DATA_INICIO): (a) bind `?`, sem f-string SQL em scripts; (b) DATA_INICIO=2026-11-02 → exit 0 e só ('2026-11-02', 3, 16550 …); (c) `2000-01-01' OR '1'='1` e `2026-13-45` → exit≠0 sem resumo (PB-2); (d) sem DATA_INICIO → 2 linhas; (e) resumo usa valor_total_centavos.
- CA-21 (segredo): config.ini sem credencial (`grep -rniE "^\s*senha\s*=\s*\S" pipeline/` = 0); gitleaks limpo se instalado. Rotação = AÇÃO HUMANA.
- CA-22 (infra): sem allUsers/allAuthenticatedUsers; UBLA=true; SA sem roles/owner; sem google_service_account_key/output de chave; labels owner/env/dominio; force_destroy/delete_contents_on_destroy=false; infra.format e infra.validate exit 0; checkov se instalado. Apply/grupo do time = AÇÃO HUMANA.
- CA-23 (schema) [LÍDER: ajustado pela decisão de compatibilidade de 01-impacto.md]: fct_vendas_diarias(dia TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, valor_total TEXT decimal exato derivado de centavos, ex. '69.99'); dim_clientes(cliente_id TEXT 64 hex, qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER 0/1). Verificar com pragma_table_info. Avisar BI/CRM = AÇÃO HUMANA.

## 4. Pendências bloqueantes: nenhuma (BR-007 tem comportamento provisório).
## 5. Premissas de tarefa: PB-1 valor válido só `^\d+\.\d{2}$`; PB-2 DATA_INICIO ISO válida senão exit≠0; PB-3 validar env antes de abrir/modificar o banco, build em transação; PB-4 pipeline aborta em empate conflitante antes de publicar marts. Recomendação: validar cabeçalho do CSV.
