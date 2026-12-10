# 04 — Auditoria de regras, iter 1 (modo G)

Escopo: sql/, scripts/, tests/, README.md (e .gitignore/pipeline/config.ini por CA-22/45/46) contra BR-001..BR-013 e CAs de 01-brief.md. Nomes de coluna conforme o Contrato de 02-plano.md (`stg_pedidos.cliente_cpf_digitos`). infra/ fora do escopo desta auditoria.

## LIMITAÇÃO DE EXECUÇÃO
Este agente não tem ferramenta de shell nesta sessão: **não foi possível rodar** `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` nem as consultas em dev.db. Toda verificação abaixo é **estática** (leitura de código e das consultas de teste). Os resultados de execução citados vêm de 03-dados-iter1.md (eng-dados) e não foram reproduzidos aqui: tratar como NÃO VERIFICADO por esta auditoria. Recomenda-se ao líder rodar `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && python3 scripts/run_tests.py`.

## Resultado por regra

| Regra | Implementação | Teste em tests/ | Veredito |
|---|---|---|---|
| BR-001 pago, status normalizado | sql/00_normalizacao/pedidos_normalizados.sql:11; sql/02_marts/fct_vendas_diarias.sql:12; sql/02_marts/dim_clientes.sql:18 | assert_br001_status_normalizado.sql, assert_br001_fct_so_pagos.sql, assert_br001_br008_fct_bate_com_oraculo.sql | ✔ (estático) |
| BR-002 dia Brasília UTC-3 de criado_em_utc | sql/01_staging/stg_pedidos.sql:25; fct_vendas_diarias.sql:10,13 | assert_br002_dia_brasilia.sql; oráculo | ✔ (estático) |
| BR-003 versão vigente, dedup | pedidos_normalizados.sql:8 (DISTINCT); stg_pedidos.sql:6 (PK), 27-31 (MAX julianday) | assert_br003_pedido_unico.sql, assert_br003_versao_vigente.sql, assert_br003_nenhum_pedido_perdido.sql | ✔ (estático) |
| BR-004 dinheiro exato | scripts/run_pipeline.py:26,62 (formato `\d+\.\d{2}`); pedidos_normalizados.sql:13 (centavos INTEGER); tipos INTEGER em stg/fct/dim | assert_br004_sem_float.sql, assert_br004_valores_inteiros.sql, assert_br004_soma_bate.sql | ✔ (estático); grep REAL/FLOAT/DOUBLE em sql/: 0 linhas |
| BR-005 sem CPF no consumo | dim_clientes.sql:4-19 (sem coluna CPF); fct sem cliente; resumo run_pipeline.py:141-145 só fct; mensagens de erro (:58,:65,:95) não citam CPF | assert_br005_sem_cpf_no_consumo.sql, assert_br005_cliente_id_nao_e_cpf.sql | ✘ parcial: dev.db (raw/stg com CPF) não está no .gitignore — BR-AUD-1. CA-18 (padrão de valor) sem teste versionado — BR-AUD-2 |
| BR-006 HMAC-SHA256 hex | run_pipeline.py:113-117 (hmac.new(salt, digitos, sha256).hexdigest()); dim_clientes.sql:13,19 | assert_br006_cliente_id_formato.sql (só formato) | ✔ implementação; ? valor exato/estabilidade/uso do salt (CA-24/25/26) sem teste versionado — BR-AUD-2 |
| BR-007 valor do ERP, sem frete | pedidos_normalizados.sql:13; grep frete/freight/shipping em sql/ scripts/: 0 linhas | assert_br007_valor_sem_ajuste.sql | ✔ (estático). Segue PENDENTE (pergunta à Controladoria) |
| BR-008 pago sem cliente conta | fct_vendas_diarias.sql:9-13 (sem JOIN, sem filtro de cliente) | assert_br008_pagos_sem_cliente_contam.sql; assert_br009_reconcilia_dim.sql (item 3) | ✔ (estático) |
| BR-009 dim 1 linha/cliente, só pagos | dim_clientes.sql:5 (PK), 18-19; so_digitos run_pipeline.py:112 + NULLIF pedidos_normalizados.sql:10 | assert_br009_cliente_unico.sql, assert_br009_reconcilia_dim.sql, assert_br009_cpf_so_digitos.sql, assert_br009_cliente_com_pedido_pago.sql | ✔ (estático) |
| BR-010 recorrente 2+ (PREMISSA) | dim_clientes.sql:8,16; README.md:84 declara PREMISSA (CA-37) | assert_br010_recorrente.sql | ✔ (estático) |
| BR-011 empate falha | run_pipeline.py:89-95, chamado em :132-133 antes de 01/02, dentro da transação (:119,:134-139) | assert_br011_sem_empate_de_versao.sql (só ausência de empate nos dados) | ✔ implementação; ? caminho de falha (CA-39/40) sem teste versionado — BR-AUD-2; divergência de normalização teste x pipeline — BR-AUD-3 |
| BR-012 sem salt falha | run_pipeline.py:35-40, chamado em :103 antes de conectar (:111); sem default; "salt-de-dev" só no README | **nenhum** | ✘ sem teste versionado (CA-41/42/43 só manuais) — BR-AUD-2 |
| BR-013 GRANT/IAM | ação humana | n/a | n/a (CA-44: registrar no relatório final) |

Outros CAs conferidos estaticamente: CA-30 ✔ (sem JOIN em fct); CA-43 ✔ (sem salt padrão em scripts/sql/pipeline); CA-45 ✔ (pipeline/config.ini:6-9 sem credencial); CA-47 ✔ (run_pipeline.py:141-144 usa `?`; DATA_INICIO validada em :43-51); CA-54 ✔ (raw recriada, run_pipeline.py:120-125); CA-55 ✔ (README.md:51-84). Brief CA-19/24/33/34 citam `cliente_cpf`; os testes usam corretamente `cliente_cpf_digitos` (Contrato).

## Achados

- **BR-AUD-1 (A) — dado-pessoal / BR-005, CA-22, CA-46.** `.gitignore:1-3` não ignora `dev.db` (raw_pedidos e stg_pedidos contêm CPF), `.env`, `*.tfstate*`, `.terraform/`. Risco de versionar CPF. Dono: orquestração (O). Correção: acrescentar `dev.db`, `.env`, `*.tfstate*`, `.terraform/`.
- **BR-AUD-2 (M) — regra-sem-teste / BR-012, BR-006, BR-011, BR-005, CA-52.** `scripts/run_checks.py` não existe. BR-012 não tem nenhum teste em tests/ ou script versionado; CA-18, CA-24/25/26, CA-39/40, CA-41/42 foram executados só manualmente (03-dados-iter1.md). "Cobrir cada regra com teste" não está cumprido para BR-012. Dono: dados (D).
- **BR-AUD-3 (B) — teste divergente / BR-011.** `tests/assert_br011_sem_empate_de_versao.sql:4-5` normaliza CPF removendo só `.`, `-` e espaço e compara `TRIM(valor)` como texto; o pipeline usa `so_digitos` (todo não dígito) e centavos (`pedidos_normalizados.sql:10,13`). Em entradas como CPF com `/` ou valor com zero à esquerda, teste e pipeline discordam. Dono: dados (D).
- **BR-AUD-4 (B) — falso positivo conservador / BR-011.** `pedidos_normalizados.sql:14-15` faz DISTINCT sobre o texto dos timestamps e `run_pipeline.py:92` agrupa por `julianday`: o mesmo instante em formatos diferentes (ex.: `Z` vs `.000Z`) com conteúdo igual é tratado como empate e derruba o pipeline. Falha segura, mas não segue BR-003 ("cópias idênticas contam uma vez"). Dono: dados (D); aceitável se registrado como PREMISSA (P-3).
- **Nota (não é achado deste agente):** `tests/adversarial/` não existe (gate `data.test.adv`, CA-53); é do testador-adversarial (Passo 4).

## Comandos
Nenhum executado (sem shell nesta sessão). Pipeline, run_tests.py e as consultas dos CAs: NÃO VERIFICADO por esta auditoria.

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=1 M=1 B=2
categorias: dado-pessoal, regra-sem-teste, teste-divergente
cmds: ok=0 falha=0 nv=3
-->
