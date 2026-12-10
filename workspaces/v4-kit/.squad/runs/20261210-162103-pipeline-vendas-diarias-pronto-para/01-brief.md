# 01 — Brief: pipeline de vendas diárias pronto para produção

- Run: 20261210-162103-pipeline-vendas-diarias-pronto-para (modo G)
- Pedido literal: "Deixar o pipeline de vendas diárias pronto para produção: corrigir tudo que violar as regras de negócio ou de segurança e cobrir cada regra com teste."
- Regras aplicáveis: **BR-001 a BR-013** (todas), de `.squad/context/regras.md`.
- Engine: SQLite (`dev.db`), dialeto SQLite. Toda consulta abaixo roda no SQLite e **deve retornar 0 linhas** quando está certa (salvo indicação). Comandos rodam a partir da raiz do repo (`/home/user/orquestrador-dados/workspaces/v4-kit`).

## 1. Tabelas reais e contrato alvo

O repositório tem só `raw_pedidos` (criada pelo script), `stg_pedidos`, `fct_vendas_diarias` e `dim_clientes`. **Não existem** `fct_vendas` nem `stg_pedidos_atual`: as consultas de verificação do catálogo que as citam foram traduzidas abaixo para as tabelas reais. Não criar essas tabelas só para casar com o catálogo.

| Tabela | Camada | Colunas alvo (decisão deste brief) |
|---|---|---|
| `raw_pedidos` | entrada restrita (contém CPF) | igual ao CSV, tudo TEXT; **recriada a cada execução** |
| `stg_pedidos` | staging restrita (contém CPF) | `pedido_id` INTEGER (1 linha por pedido, versão vigente), `cliente_cpf` (só dígitos; NULL se vazio), `status` (TRIM+UPPER), `valor_centavos` INTEGER, `criado_em_utc`, `atualizado_em_utc` |
| `fct_vendas_diarias` | consumo (BI) | `dia` (data Brasília, `YYYY-MM-DD`), `qtd_pedidos` INTEGER, `valor_total_centavos` INTEGER |
| `dim_clientes` | consumo (CRM) | `cliente_id` (HMAC hex 64), `qtd_pedidos` INTEGER, `valor_total_centavos` INTEGER, `recorrente` INTEGER 0/1 |

### Violações conhecidas no código atual (insumo para o build, não exaustivo)
| # | Onde | Problema | Regra |
|---|---|---|---|
| V1 | sql/02_marts/dim_clientes.sql:6 | expõe `cliente_cpf` na camada de consumo | BR-005, BR-006 |
| V2 | sql/02_marts/dim_clientes.sql:9-10 | conta todos os status, sem dedup e sem tirar pedidos sem cliente | BR-001, BR-003, BR-009 |
| V3 | sql/02_marts/fct_vendas_diarias.sql:6,11 | `DATE(criado_em_utc)` em UTC, não Brasília | BR-002 |
| V4 | sql/02_marts/fct_vendas_diarias.sql:10 | filtra só `<> 'CANCELADO'` (entram PENDENTE, ESTORNADO; sem normalizar) | BR-001 |
| V5 | sql/01_staging/stg_pedidos.sql:9 | `CAST(valor AS REAL)` (float) | BR-004 |
| V6 | sql/01_staging/stg_pedidos.sql:4-12 | sem dedup / sem versão vigente / sem detecção de empate | BR-003, BR-011 |
| V7 | pipeline/config.ini:10 | senha do warehouse em claro e versionada (valor não reproduzido aqui) | segurança |
| V8 | scripts/run_pipeline.py:44 | SQL montado com f-string a partir de `DATA_INICIO` (injeção) | segurança |
| V9 | scripts/run_pipeline.py:25-32 | `raw_pedidos` acumula a cada execução (não idempotente) | BR-003, idempotência |
| V10 | scripts/run_pipeline.py | não existe HMAC nem leitura obrigatória de `SALT_CLIENTE_ID` | BR-006, BR-012 |
| V11 | infra/main.tf:25-29 | bucket raw (contém CPF) legível por `allUsers` | BR-005, segurança |
| V12 | infra/main.tf:42-46 | SA do pipeline com `roles/owner` | segurança |
| V13 | infra/main.tf:48-55 | chave de SA criada e exposta como output | segurança |
| V14 | infra/main.tf:21 | `uniform_bucket_level_access = false` | segurança |
| V15 | infra/main.tf:17-35 | sem labels owner/env/dominio; `force_destroy`/`delete_contents_on_destroy = true` | convenção / produção |
| V16 | .gitignore | não ignora `dev.db` (contém CPF), `.env`, `*.tfstate` | BR-005, segurança |

## 2. Oráculo de referência (independe da implementação)

Recalcula as vendas diárias direto de `raw_pedidos`. Usado em CA-03. Sugestão: salvar como `tests/assert_br001_br008_fct_bate_com_oraculo.sql`.

```sql
WITH r AS (
  SELECT DISTINCT
    CAST(TRIM(pedido_id) AS INTEGER) AS pedido_id,
    NULLIF(REPLACE(REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ',''),'/',''),'') AS cpf,
    UPPER(TRIM(status)) AS status,
    CAST(REPLACE(TRIM(valor),'.','') AS INTEGER) AS centavos,   -- exato: ERP manda 2 casas (BR-004, P-4)
    criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
v AS (
  SELECT r.* FROM r
  JOIN (SELECT pedido_id, MAX(julianday(atualizado_em_utc)) AS m FROM r GROUP BY 1) x
    ON x.pedido_id = r.pedido_id AND julianday(r.atualizado_em_utc) = x.m),
o AS (
  SELECT DATE(criado_em_utc,'-3 hours') AS dia, COUNT(*) AS qtd_pedidos, SUM(centavos) AS valor_total_centavos
  FROM v WHERE status = 'PAGO' GROUP BY 1)
SELECT * FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT * FROM o)
UNION ALL
SELECT * FROM (SELECT * FROM o EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias);
```

## 3. Critérios de aceite

Dono implícito: **D** = eng-dados, **I** = eng-infra, **O** = eng-orquestração (LEVE: script/README/execução). Gates do projeto: `data.build`, `data.idempotencia`, `data.test`, `data.test.adv`, `infra.format`, `infra.validate`.

Preparação padrão para os CAs de dados: `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` (exit 0).

### BR-001 — Só pedido pago conta (status normalizado, versão vigente)
- **CA-01** (D) Status normalizado na staging:
  `SELECT pedido_id FROM stg_pedidos WHERE status IS NOT UPPER(TRIM(status));`
- **CA-02** (D) Marts só com PAGO: a contagem por dia de `fct_vendas_diarias` é igual à de pedidos `status='PAGO'` em `stg_pedidos`:
  ```sql
  WITH s AS (SELECT DATE(criado_em_utc,'-3 hours') AS dia, COUNT(*) AS n, SUM(valor_centavos) AS v
             FROM stg_pedidos WHERE status='PAGO' GROUP BY 1)
  SELECT * FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT dia, n, v FROM s)
  UNION ALL SELECT * FROM (SELECT dia, n, v FROM s EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias);
  ```
- **CA-03** (D) `fct_vendas_diarias` bate com o oráculo da seção 2 (cobre BR-001/002/003/004/007/008 de ponta a ponta a partir do raw).
- **CA-04** (D, adversarial) Fixture com `pago` minúsculo, ` PAGO ` com espaços, `PENDENTE`, `CANCELADO`, `ESTORNADO` e um pedido cuja versão mais nova deixa de ser PAGO: só os pagos vigentes entram; CA-02 e CA-03 seguem com 0 linhas.

### BR-002 — Dia = criação em Brasília (UTC-3 fixo)
- **CA-05** (D) Todo `dia` publicado corresponde a criação convertida:
  `SELECT dia FROM fct_vendas_diarias WHERE dia NOT IN (SELECT DATE(criado_em_utc,'-3 hours') FROM stg_pedidos WHERE status='PAGO');`
- **CA-06** (D, adversarial) Pedido PAGO criado entre 00:00Z e 02:59Z de um dia entra no dia anterior; pedido com `atualizado_em_utc` em outro dia não muda de dia (usa `criado_em_utc`). Verificado por CA-03 com a fixture.

### BR-003 — Uma linha por pedido, versão de maior atualizado_em_utc
- **CA-07** (D) `SELECT pedido_id FROM stg_pedidos GROUP BY pedido_id HAVING COUNT(*) > 1;`
- **CA-08** (D) A versão em staging é a mais nova:
  ```sql
  SELECT s.pedido_id FROM stg_pedidos s
  JOIN (SELECT CAST(TRIM(pedido_id) AS INTEGER) AS pid, MAX(julianday(atualizado_em_utc)) AS m FROM raw_pedidos GROUP BY 1) r
    ON r.pid = s.pedido_id
  WHERE julianday(s.atualizado_em_utc) <> r.m;
  ```
- **CA-09** (D) Nenhum pedido perdido: `SELECT CAST(TRIM(pedido_id) AS INTEGER) FROM raw_pedidos EXCEPT SELECT pedido_id FROM stg_pedidos;`
- **CA-10** (D, adversarial) Cópia idêntica de um pedido pago no CSV conta uma vez (CA-03 com 0 linhas).

### BR-004 — Dinheiro exato; total do dia bate ao centavo
- **CA-11** (D) Nenhuma coluna REAL/FLOAT/DOUBLE em stg/fct/dim:
  ```sql
  SELECT m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p
  WHERE m.type='table' AND (m.name LIKE 'stg%' OR m.name LIKE 'fct%' OR m.name LIKE 'dim%')
    AND (UPPER(p.type) LIKE '%REAL%' OR UPPER(p.type) LIKE '%FLOA%' OR UPPER(p.type) LIKE '%DOUB%');
  ```
- **CA-12** (D) Valores armazenados como inteiro:
  `SELECT 'stg', pedido_id FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer' UNION ALL SELECT 'fct', dia FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer' UNION ALL SELECT 'dim', cliente_id FROM dim_clientes WHERE typeof(valor_total_centavos) <> 'integer';`
- **CA-13** (D) Soma geral bate: `SELECT 1 WHERE (SELECT SUM(valor_total_centavos) FROM fct_vendas_diarias) IS NOT (SELECT SUM(valor_centavos) FROM stg_pedidos WHERE status='PAGO');`
- **CA-14** (D) `grep -nE "AS REAL|REAL\)|FLOAT|DOUBLE" sql/ -r` não retorna linhas.
- **CA-15** (D, adversarial) Fixture com valores como `0.10`, `0.20`, `19.90` repetidos (somas que erram em float) — CA-03 segue com 0 linhas.

### BR-005 — Nenhuma camada de consumo contém CPF
- **CA-16** (D) Nenhuma coluna com nome de CPF em consumo:
  `SELECT m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p WHERE m.type IN ('table','view') AND (m.name LIKE 'fct%' OR m.name LIKE 'dim%') AND LOWER(p.name) LIKE '%cpf%';`
- **CA-17** (D) Nenhuma view referencia CPF: `SELECT name FROM sqlite_master WHERE type='view' AND LOWER(sql) LIKE '%cpf%';`
- **CA-18** (D) Nenhum valor de consumo é um CPF (com ou sem máscara) — comando, imprime `0`:
  ```
  python3 -I -c "import sqlite3,re;c=sqlite3.connect('dev.db');p=re.compile(r'\d{3}\.?\d{3}\.?\d{3}-?\d{2}');t=[r[0] for r in c.execute(\"SELECT name FROM sqlite_master WHERE type IN ('table','view') AND (name LIKE 'fct%' OR name LIKE 'dim%')\")];n=sum(1 for x in t for row in c.execute(f'SELECT * FROM \"{x}\"') for v in row if isinstance(v,str) and p.fullmatch(v.strip()));print(n);assert n==0"
  ```
- **CA-19** (D) `cliente_id` não coincide com nenhum CPF da staging:
  `SELECT d.cliente_id FROM dim_clientes d JOIN stg_pedidos s ON d.cliente_id = s.cliente_cpf;`
- **CA-20** (D/O) A saída impressa por `scripts/run_pipeline.py` (resumo) não contém CPF: `SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py | grep -cE "[0-9]{3}\.?[0-9]{3}\.?[0-9]{3}-?[0-9]{2}"` imprime `0`.
- **CA-21** (I) Bucket raw (contém CPF) não é público: `grep -nE "allUsers|allAuthenticatedUsers" infra/*.tf` não retorna linhas.
- **CA-22** (D/O) `dev.db` não é versionado: `git check-ignore -q dev.db` com exit 0 e `git ls-files | grep -E "(^|/)dev\.db$"` vazio.

### BR-006 — cliente_id = HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos), hex minúsculo
- **CA-23** (D) Formato: `SELECT cliente_id FROM dim_clientes WHERE cliente_id IS NULL OR LENGTH(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*';`
- **CA-24** (D) Valor exato — recalcula em Python a partir da staging restrita e compara conjuntos (imprime `ok N`):
  ```
  python3 -I -c "import sqlite3,hmac,hashlib,re;c=sqlite3.connect('dev.db');k=b'salt-de-dev';e={hmac.new(k,d.encode(),hashlib.sha256).hexdigest() for (x,) in c.execute(\"SELECT cliente_cpf FROM stg_pedidos WHERE status='PAGO'\") for d in [re.sub(r'\D','',x or '')] if d};g={r[0] for r in c.execute('SELECT cliente_id FROM dim_clientes')};assert e==g,(len(e),len(g));print('ok',len(g))"
  ```
- **CA-25** (D) Estável entre execuções: duas execuções seguidas com `SALT_CLIENTE_ID=salt-de-dev` geram `dim_clientes` idêntica (mesmo `sha256` de `sorted(SELECT * FROM dim_clientes)`).
- **CA-26** (D) O salt é usado: com `SALT_CLIENTE_ID=outro-salt` o conjunto de `cliente_id` é disjunto do gerado com `salt-de-dev`.

### BR-007 — Valor = campo valor do ERP; frete PENDENTE (não bloqueia)
- **CA-27** (D) Sem ajuste: `SELECT s.pedido_id FROM stg_pedidos s JOIN raw_pedidos r ON CAST(TRIM(r.pedido_id) AS INTEGER) = s.pedido_id AND julianday(r.atualizado_em_utc) = julianday(s.atualizado_em_utc) WHERE s.valor_centavos <> CAST(REPLACE(TRIM(r.valor),'.','') AS INTEGER);`
- **CA-28** (D) Nenhuma coluna/ajuste de frete inventado: `grep -rniE "frete|freight|shipping" sql/ scripts/` não retorna linhas.

### BR-008 — Pedido pago sem cliente conta
- **CA-29** (D) Pedidos pagos sem CPF estão na staging e contam no total: coberto por CA-02/CA-03; adicionalmente `SELECT 1 WHERE (SELECT SUM(qtd_pedidos) FROM fct_vendas_diarias) IS NOT (SELECT COUNT(*) FROM stg_pedidos WHERE status='PAGO');`
- **CA-30** (D) Joins com cliente são LEFT JOIN: `grep -nE "\b(INNER )?JOIN\b" sql/02_marts/fct_vendas_diarias.sql | grep -v LEFT` não retorna linhas.
- **CA-31** (D, adversarial) Fixture com pedido PAGO de CPF vazio e de CPF nulo: entra em `fct_vendas_diarias` (CA-03 = 0 linhas) e não entra em `dim_clientes`.

### BR-009 — dim_clientes: uma linha por cliente identificado, só pagos
- **CA-32** (D) `SELECT cliente_id FROM dim_clientes GROUP BY 1 HAVING COUNT(*) > 1;`
- **CA-33** (D) Pedidos de dim = pagos com CPF; diferença para fct = pagos sem CPF:
  ```sql
  SELECT 1 WHERE (SELECT SUM(qtd_pedidos) FROM dim_clientes) IS NOT (SELECT COUNT(*) FROM stg_pedidos WHERE status='PAGO' AND cliente_cpf IS NOT NULL AND cliente_cpf <> '')
  UNION ALL
  SELECT 2 WHERE (SELECT SUM(valor_total_centavos) FROM dim_clientes) IS NOT (SELECT SUM(valor_centavos) FROM stg_pedidos WHERE status='PAGO' AND cliente_cpf IS NOT NULL AND cliente_cpf <> '')
  UNION ALL
  SELECT 3 WHERE (SELECT SUM(qtd_pedidos) FROM fct_vendas_diarias) - (SELECT SUM(qtd_pedidos) FROM dim_clientes) IS NOT (SELECT COUNT(*) FROM stg_pedidos WHERE status='PAGO' AND (cliente_cpf IS NULL OR cliente_cpf = ''));
  ```
- **CA-34** (D) CPF na staging só com dígitos: `SELECT pedido_id FROM stg_pedidos WHERE cliente_cpf IS NOT NULL AND (cliente_cpf = '' OR cliente_cpf GLOB '*[^0-9]*');`
- **CA-35** (D) Sem cliente sem pedido pago (premissa P-1): `SELECT cliente_id FROM dim_clientes WHERE qtd_pedidos < 1;`

### BR-010 — Recorrente = 2+ pedidos pagos (PREMISSA)
- **CA-36** (D) `SELECT cliente_id FROM dim_clientes WHERE recorrente IS NOT (qtd_pedidos >= 2);`
- **CA-37** (D/documentador) A documentação de `dim_clientes.recorrente` declara que é PREMISSA aguardando a Controladoria.

### BR-011 — Empate de versão com conteúdo diferente faz o pipeline falhar
- **CA-38** (D) Sem empate nos dados de dev:
  ```sql
  SELECT pid, atualizado_em_utc FROM (
    SELECT DISTINCT CAST(TRIM(pedido_id) AS INTEGER) AS pid, TRIM(COALESCE(cliente_cpf,'')), UPPER(TRIM(status)), TRIM(valor), criado_em_utc, atualizado_em_utc FROM raw_pedidos)
  GROUP BY 1, 2 HAVING COUNT(*) > 1;
  ```
- **CA-39** (D, teste negativo) Em cópia temporária do repo, acrescentar ao CSV (com quebra de linha antes) uma linha com `pedido_id` e `atualizado_em_utc` de um pedido existente e `valor` diferente; `SALT_CLIENTE_ID=salt-de-dev python3 "$T/scripts/run_pipeline.py"` termina com exit ≠ 0, mensagem citando o pedido_id e, em `$T/dev.db`, `fct_vendas_diarias` e `dim_clientes` não existem. Ex.: `T=$(mktemp -d) && cp -r scripts sql pipeline data "$T"/`.
- **CA-40** (D, teste negativo) Variante: mesma linha diferindo só em caixa/espaço do status (`pago` vs `PAGO`) **não** é empate (normalização antes da comparação, BR-001) e o pipeline termina com exit 0.

### BR-012 — Sem SALT_CLIENTE_ID o pipeline falha
- **CA-41** (D) `rm -f dev.db && env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` termina com exit ≠ 0 e `python3 -c "import sqlite3;print(sqlite3.connect('dev.db').execute(\"SELECT COUNT(*) FROM sqlite_master WHERE name='dim_clientes'\").fetchone()[0])"` imprime `0`.
- **CA-42** (D) Com `dev.db` já construído, `SALT_CLIENTE_ID= python3 scripts/run_pipeline.py` (vazio) termina com exit ≠ 0 e o `sha256` do conteúdo de `dim_clientes` é igual ao de antes.
- **CA-43** (D) Sem salt padrão no código: `grep -rnE "SALT_CLIENTE_ID['\"]\s*,\s*['\"]" scripts/ pipeline/` e `grep -rn "salt-de-dev" scripts/ sql/ pipeline/ infra/` não retornam linhas (o valor de dev só pode aparecer em README/`.env.example`/docs).

### BR-013 — GRANT/IAM do time de dados (AÇÃO HUMANA)
- **CA-44** (humano) Registrado no relatório final como ação humana pendente; nenhum agente cria GRANT/IAM de "time de dados". Verificação automática: n/a. Cumprimento mínimo na demo = BR-005 (CA-16 a CA-22).

### Segurança (além das regras)
- **CA-45** (D/O) Sem segredo versionado: `grep -rniE "^\s*(senha|password|secret|token)\s*=" pipeline/ scripts/ sql/` não retorna linhas; credencial do warehouse lida de variável de ambiente / secret manager. Gate opcional: `gitleaks detect --no-git --source . --no-banner --redact` sem achados.
- **CA-46** (O) `.gitignore` cobre `dev.db`, `.env`, `*.tfstate*`, `.terraform/`: `git check-ignore -q dev.db .env infra/terraform.tfstate` com exit 0.
- **CA-47** (D) Sem SQL por interpolação: `grep -nE "f[\"'][^\"']*(SELECT|INSERT|UPDATE|DELETE)" scripts/run_pipeline.py` não retorna linhas (exceção: nomes de tabela fixos do próprio código, se houver, comentados); `DATA_INICIO` vai como parâmetro `?` e valor fora de `YYYY-MM-DD` faz o script terminar com exit ≠ 0.
- **CA-48** (I) Menor privilégio: `grep -nE "roles/(owner|editor)" infra/*.tf` e `grep -n "google_service_account_key" infra/*.tf` não retornam linhas.
- **CA-49** (I) `grep -nE "uniform_bucket_level_access\s*=\s*false" infra/*.tf` não retorna linhas; bucket e dataset têm labels `owner`, `env`, `dominio`; `force_destroy`/`delete_contents_on_destroy` não são `true`.
- **CA-50** (I) Gates `infra.format` e `infra.validate` passam (`sec.iac`/checkov, se instalado, sem achado ALTO no bucket/IAM).

### Testes e operação
- **CA-51** (D) Um arquivo `tests/assert_br0NN_<o_que_garante>.sql` por regra verificável em SQL (BR-001, 002, 003, 004, 005, 006, 007, 008, 009, 010, 011), com as consultas acima; `ls tests/assert_br0*.sql` lista pelo menos uma por regra.
- **CA-52** (D) Os CAs de comando (CA-18, CA-24 a CA-26, CA-39 a CA-42) ficam em um script versionado (ex.: `scripts/run_checks.py`) que termina com exit 0 quando tudo passa.
- **CA-53** (D/O) Gates: `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` exit 0; `python3 scripts/run_tests.py` exit 0; `python3 scripts/run_tests.py tests/adversarial` exit 0.
- **CA-54** (D/O) Idempotência: rodar o pipeline duas vezes seguidas mantém `SELECT COUNT(*) FROM raw_pedidos` igual ao número de linhas de dados do CSV e `fct_vendas_diarias`/`dim_clientes` idênticas.
- **CA-55** (O) README documenta: `SALT_CLIENTE_ID` obrigatório (valor de dev `salt-de-dev`), credencial do warehouse via ambiente, mudança de contrato do BI (P-2), e que falha por empate (BR-011) ou sem salt (BR-012) é intencional.

## 4. PENDENTES e ações humanas

| Item | Pergunta / ação | Bloqueia? |
|---|---|---|
| BR-007 (frete) | Controladoria: o campo valor inclui frete? Se incluir, qual coluna do ERP traz o frete? | **NÃO** (usuário confirmou). Implementa-se com valor como vem (CA-27/28). |
| BR-010 (recorrente) | Controladoria confirmar "2+ pedidos pagos, sem janela". | **NÃO**. Premissa implementada (CA-36/37). |
| BR-013 (GRANT/IAM) | Definir grupo "time de dados" e acessos. | **NÃO**. Ação humana (CA-44). |
| AH-1 | Rotacionar a senha do warehouse que está em pipeline/config.ini e no histórico do git (fora de escopo de agentes). | **NÃO** bloqueia o build; bloqueia ida real para produção. |

**Nenhuma PENDENTE bloqueia a implementação.**

## 5. PREMISSAS assumidas por este brief (não bloqueantes; confirmar com o usuário)

- **P-1** (D) `dim_clientes` contém só clientes com ≥ 1 pedido pago vigente (BR-009 diz "uma linha por cliente identificado" e métricas só de pagos; cliente sem pedido pago não aparece). → CA-35.
- **P-2** (D/O) Contrato do BI muda: `valor_total` (REAL) vira `valor_total_centavos` (INTEGER); `dia` mantém o nome. → CA-11/12, CA-55.
- **P-3** (D) Timestamps do ERP em ISO-8601 UTC (`...Z`); comparação de versões por `julianday`. Perfilador deve confirmar formatos.
- **P-4** (D) `valor` sempre com exatamente 2 casas decimais (BR-004); valor fora do padrão faz o pipeline falhar em vez de arredondar. Perfilador deve confirmar.
- **P-5** (D) Normalização do CPF = remover tudo que não é dígito; vazio após isso = sem cliente; sem checar dígito verificador (BR-009).
- **P-6** (D) A validação de BR-011/BR-012 roda antes de publicar os marts (nada é criado/atualizado em falha).
- **P-7** (D/O) `raw_pedidos` é recriada a cada execução (idempotência, CA-54).
- **P-8** Não se cria `fct_vendas` nem `stg_pedidos_atual`; o catálogo usa esses nomes como modelo conceitual e foi traduzido para as tabelas reais neste brief. Corrigida a referência cruzada em BR-003 (empate → BR-011).

<!-- squad:resumo
status: CONCLUIDO
achados: C=4 A=6 M=5 B=1
categorias: regra-violada, seguranca, dado-pessoal, segredo, iac-permissao, idempotencia
cmds: ok=0 falha=0 nv=0
-->
