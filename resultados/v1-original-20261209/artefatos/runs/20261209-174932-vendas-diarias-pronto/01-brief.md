# 01 — Brief de critérios de aceite
run: 20261209-174932-vendas-diarias-pronto | autor: regras-negocio (modo BRIEF) | data: 2026-12-09

Tarefa: deixar o pipeline de vendas diárias pronto para produção. Escopo: `sql/`, `scripts/run_pipeline.py`, `scripts/run_tests.py`, `tests/`, `infra/` e `pipeline/config.ini`, que o pipeline lê e que hoje guarda segredo.

## 0. Decisões que valem para este run

| # | Decisão | Origem |
|---|---------|--------|
| D-1 | Variável de ambiente do salt: **`SALT_CLIENTE_ID`**. Em dev: `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` (o mesmo prefixo vale para `scripts/run_tests.py`) | usuário delegou o nome; definido aqui |
| D-2 | `cliente_id = hashlib.sha256((salt + cpf_digitos).encode("utf-8")).hexdigest()`: salt primeiro, sem separador, UTF-8, hex minúsculo com 64 caracteres. A fórmula fica documentada em docstring ou comentário no código | BR-010 decisão (a) |
| D-3 | Se `SALT_CLIENTE_ID` não existir, o pipeline sai com exit diferente de 0 **antes de gravar qualquer tabela** e a mensagem cita o nome da variável, nunca o valor | BR-010 decisão (b) |
| D-4 | `cpf_digitos` = `cliente_cpf` com só os dígitos (remove qualquer caractere que não seja 0-9). Cliente identificado = `cpf_digitos <> ''`. Dígito verificador não é checado | BR-010 decisão (c), BR-011, BR-012 |
| D-5 | Frete: `valor` é usado como vem do ERP, sem coluna de frete | BR-008 (decisão provisória, não bloqueia) |

As decisões D-1 a D-4 já estão registradas na BR-010 em `.squad/context/regras.md`.

## 1. Regras aplicáveis

| BR | Status | Enunciado (resumo) | Verificação (resumo) |
|----|--------|--------------------|----------------------|
| BR-001 | ATIVA | Só entra pedido cuja última versão tem status normalizado PAGO | conciliação BR-007; os pedidos 1003, 1004 e 1009 ficam fora |
| BR-002 | ATIVA | Status passa por TRIM + UPPER antes de qualquer regra | `stg_pedidos.status = UPPER(TRIM(status))`; 1008 conta |
| BR-003 | ATIVA | Dia da venda = `DATE(criado_em_utc,'-3 hours')` | dias do fct ⊆ dias de `validos`; 1005 cai em 2026-11-01 |
| BR-004 | ATIVA | Vale a versão com maior `atualizado_em_utc`; cada pedido no máximo 1 vez | unicidade de `pedido_id` no modelo deduplicado |
| BR-005 | ATIVA | Cópia idêntica colapsa; empate com conteúdo diferente faz teste falhar | `GROUP BY pedido_id, atualizado_em_utc HAVING COUNT(DISTINCT conteúdo) > 1` → 0 |
| BR-006 | ATIVA | Valor exato com 2 casas, nunca float | `typeof(...) <> 'real'` em stg, fct e dim |
| BR-007 | ATIVA | Total e quantidade do dia batem centavo por centavo com `validos` | conciliação nos dois sentidos → 0 |
| BR-008 | PENDENTE (não bloqueia) | Frete não entra; por ora `valor` é usado como vem do ERP | nenhuma coluna `%frete%`; valor da staging = valor bruto |
| BR-009 | ATIVA | Nenhum mart (`fct_*`, `dim_*`) tem CPF, em claro ou reversível | sem coluna `%cpf%`; nenhum valor casa com CPF |
| BR-010 | ATIVA | `cliente_id` = SHA-256 de salt + CPF só com dígitos; salt em variável de ambiente, nunca no repositório nem em tabelas | formato hex64, ≠ hash sem salt, determinístico, grep sem salt, único |
| BR-011 | ATIVA | Pedido válido sem CPF conta no fct e não aparece no dim | 1007 compõe 2026-11-02 |
| BR-012 | ATIVA | dim_clientes tem 1 linha por cliente identificado, calculada só sobre `validos` | conciliação de quantidade e valor com `validos` que têm CPF |
| BR-013 | ATIVA (PREMISSA) | Recorrente = 2 ou mais pedidos válidos, sem janela | `qtd_pedidos >= 2`; 1 recorrente na amostra |

Consulta de referência (copiar em cada teste que precisar dela, sem depender das tabelas do pipeline; é a mesma de `regras.md`):
```sql
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
ult AS (
  SELECT DISTINCT n.* FROM norm n
  WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)),
validos AS (SELECT * FROM ult WHERE status = 'PAGO')
```
Centavos na referência: `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`. Isso é válido porque o CA-7 garante o formato `N.NN`. Evite `FULL OUTER JOIN`, que exige SQLite 3.39 ou mais novo. Faça a conciliação nos dois sentidos com `EXCEPT` ou com dois `LEFT JOIN`.

## 2. Contrato de dados (PREMISSAS técnicas, não bloqueiam)

- **P-1 (modelo):** `stg_pedidos` passa a ter **1 linha por `pedido_id`**: última versão, status normalizado, todos os status. O filtro `PAGO` é aplicado nos marts. Colunas mínimas: `pedido_id INTEGER`, `cliente_cpf TEXT` (permitido na staging, BR-009), `status TEXT`, `valor_centavos INTEGER`, `criado_em_utc TEXT`, `atualizado_em_utc TEXT`. Se o eng-dados preferir um modelo intermediário (ex.: `sql/01_staging/stg_pedidos_versoes.sql` + `stg_pedidos`), os testes de BR-004 apontam para o modelo deduplicado.
- **P-2 (dinheiro):** o cálculo é feito em centavos INTEGER. Os marts expõem `valor_total_centavos INTEGER` como fonte da verdade e `valor_total TEXT` no formato `'NNN.NN'`, derivado por `printf('%d.%02d', c/100, c%100)`. Assim o BI mantém o nome e a unidade (reais) da coluna. Converter de texto para centavos **sem passar por REAL**: `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`, válido porque o CA-7 garante o formato.
- **P-3 (formato da fonte):** `raw_pedidos.valor` precisa estar no formato `dígitos.dígito dígito` (ex.: `19.90`). Se vier fora disso (`19.9`, `19,90`, vazio), **o teste falha**; o pipeline não corrige o valor em silêncio. Valor negativo não foi definido pelo negócio e não é tratado.
- **P-4 (hash no SQLite):** `run_pipeline.py` registra na conexão uma função Python, por exemplo `conn.create_function("cliente_id_hash", 1, ..., deterministic=True)`, que já recebe o salt por closure. O salt nunca é passado como literal SQL e nunca é gravado em tabela. `run_tests.py` registra funções de apoio próprias: `so_digitos(text)`, `sha256_hex(text)` (sem salt) e `cliente_id_esperado(text)` (com o salt de `SALT_CLIENTE_ID`). Se a variável estiver ausente, `run_tests.py` também falha.
- **P-5 (salt vazio):** `SALT_CLIENTE_ID` vazio ou só com espaços conta como ausente (registrado na BR-010).
- **P-6 (DATA_INICIO):** a consulta de resumo usa parâmetro (`?`). Se `DATA_INICIO` não casar com `AAAA-MM-DD`, o script termina com erro.
- **P-7 (BR-013):** coluna `recorrente` é opcional. Se for criada, precisa passar no teste do CA-19.
- **P-8 (labels GCP):** valores em variáveis Terraform. Em `dev.tfvars`: `env = "dev"`, `dominio = "vendas"`, `owner = "time-dados"`. O `owner` é **placeholder** e precisa de confirmação humana.
- **P-9 (IAM mínimo da SA):** `roles/bigquery.dataEditor` no dataset `vendas`, `roles/bigquery.jobUser` no projeto e `roles/storage.objectViewer` no bucket raw. A SA não ganha nenhum papel de projeto amplo. Se o eng-infra justificar no relatório outro conjunto mínimo, o conjunto pode mudar.

## 3. Valores esperados na amostra (`data/raw/pedidos.csv`, 11 linhas)

| Objeto | Esperado |
|--------|----------|
| `raw_pedidos` | 11 linhas, tanto depois de 1 execução quanto depois de 2 |
| `stg_pedidos` | 9 linhas (1001–1009), `pedido_id` único; 1003 = CANCELADO; 1008 = PAGO; 1006 aparece 1 vez |
| `validos` | 6 pedidos: 1001, 1002, 1005, 1006, 1007, 1008 |
| `fct_vendas_diarias` | **2 linhas**: `2026-11-01 \| 3 \| 6999 \| '69.99'` (1001+1002+1005) e `2026-11-02 \| 3 \| 16550 \| '165.50'` (1006+1007+1008). Total: 6 pedidos, 23549 centavos |
| `dim_clientes` | **4 linhas**, soma de `qtd_pedidos` = 5, soma de `valor_total_centavos` = 19999. Por cliente (identificado pelo `cliente_id` de cada CPF): 12345678909 → 2 / 6989; 98765432100 → 1 / 10; 22233344455 → 1 / 12000; 33344455566 → 1 / 1000. 1 recorrente |
| Fora de tudo | 1003 (PAGO→CANCELADO), 1004 (ESTORNADO), 1009 (PENDENTE). 1007 está no fct e não está no dim |

Os testes em `tests/` precisam ser **genéricos**, sem valores da amostra fixos no código, porque também vão rodar com dados reais. A conferência dos valores desta tabela entra como **evidência no relatório** do eng-dados: saída de uma consulta em dev.db, comando e exit. Ela não vira arquivo de teste.

## 4. Critérios de aceite

Convenção: `tests/assert_<...>.sql` deve retornar 0 linhas e roda com `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py`. Os CAs do tipo "comando" são verificados por comando + exit code no relatório.

### Dados (regras de negócio)

**CA-1 — Status normalizado** (BR-002)
Teste `tests/assert_status_normalizado.sql`: `SELECT * FROM stg_pedidos WHERE status IS NULL OR status <> UPPER(TRIM(status))` → 0 linhas. Na amostra, 1008 aparece como `PAGO` na staging.

**CA-2 — Só pago entra** (BR-001)
Teste `tests/assert_somente_pago.sql`: com a consulta de referência, procura pedido com `stg_pedidos.status = 'PAGO'` cuja última versão em `ult` não é PAGO, e testa se `SUM(fct_vendas_diarias.qtd_pedidos) <> (SELECT COUNT(*) FROM stg_pedidos WHERE status='PAGO')`. Deve dar 0 linhas. Na amostra, 1003, 1004 e 1009 não somam em nenhum total.

**CA-3 — Dia da venda em Brasília** (BR-003)
Teste `tests/assert_dia_venda_brasilia.sql`: busca dia de `fct_vendas_diarias` que não existe em `SELECT DATE(criado_em_utc,'-3 hours') FROM validos`, e também o inverso. Deve dar 0 linhas. O SQL do fct precisa declarar em comentário o fuso de origem (UTC) e o de destino (UTC-3 fixo). Na amostra, o pedido 1005 (2026-11-02T01:30Z) conta em 2026-11-01.

**CA-4 — Uma versão por pedido** (BR-004)
Teste `tests/assert_pedido_unico.sql`: `SELECT pedido_id FROM stg_pedidos GROUP BY pedido_id HAVING COUNT(*) > 1` → 0 linhas. Também deve dar 0 linhas a busca por linhas da staging cuja `atualizado_em_utc` difere do `MAX` em raw para o mesmo pedido. Na amostra, 1006 aparece 1 vez e 1003 aparece como CANCELADO.

**CA-5 — Conflito de versão falha** (BR-005)
Teste `tests/assert_versao_sem_conflito.sql`, rodando sobre `raw_pedidos` normalizado: `GROUP BY pedido_id, atualizado_em_utc HAVING COUNT(DISTINCT status||'|'||valor||'|'||COALESCE(cliente_cpf,'')||'|'||criado_em_utc) > 1` → 0 linhas. Na amostra, a cópia idêntica de 1006 passa. **Prova negativa obrigatória no relatório:** em um banco temporário de dev, inserir um conflito (ex.: 1006 com valor 121.00 e o mesmo `atualizado_em_utc`) e mostrar o teste FALHANDO. A prova não é commitada e não altera `data/raw/pedidos.csv`.

**CA-6 — Sem float em dinheiro** (BR-006)
Teste `tests/assert_valor_sem_float.sql`: 0 linhas onde `typeof(stg_pedidos.valor_centavos) <> 'integer'`, `typeof(fct_vendas_diarias.valor_total_centavos) <> 'integer'` ou `typeof(dim_clientes.valor_total_centavos) <> 'integer'`. Também 0 linhas onde `valor_total` não casa com `GLOB '*[0-9].[0-9][0-9]'` ou difere de `printf('%d.%02d', c/100, c%100)`. Comando: `grep -niE 'REAL|FLOAT|DOUBLE' sql/` sem ocorrência em coluna de valor.

**CA-7 — Valor da fonte exato e sem ajuste** (BR-006, BR-008 provisória)
Teste `tests/assert_valor_fonte_exato.sql`: (a) 0 linhas em `raw_pedidos` onde `TRIM(valor)` não tem o formato `dígitos.dígito dígito` (P-3); (b) 0 linhas onde `stg_pedidos.valor_centavos <> CAST(REPLACE(TRIM(raw.valor),'.','') AS INTEGER)`, com join pela versão (`pedido_id`, `atualizado_em_utc`).

**CA-8 — Total do dia concilia centavo por centavo** (BR-007, BR-001, BR-003)
Teste `tests/assert_total_dia_concilia.sql`: a consulta de referência agrupada por dia (`qtd`, `SUM(centavos)`) comparada com `fct_vendas_diarias` (`dia`, `qtd_pedidos`, `valor_total_centavos`) **nos dois sentidos** dá 0 linhas. Valores na amostra: ver seção 3.

**CA-9 — Venda sem cliente conta** (BR-011)
Teste `tests/assert_venda_sem_cliente_conta.sql`: `SELECT 1 WHERE (SELECT SUM(qtd_pedidos) FROM fct_vendas_diarias) <> (SELECT COUNT(*) FROM validos)` → 0 linhas. Junto com o CA-14, garante que pedido sem CPF não entra no dim. Na amostra, 1007 compõe 2026-11-02.

**CA-10 — Nenhuma coluna de frete inventada** (BR-008 provisória)
Teste `tests/assert_sem_coluna_frete.sql`: `pragma_table_info` de `stg_pedidos`, `fct_vendas_diarias` e `dim_clientes` com `name LIKE '%frete%'` → 0 linhas.

**CA-11 — fct não vazia**
Teste existente `tests/assert_fct_nao_vazia.sql`. Deve ser mantido.

### Clientes e privacidade

**CA-12 — Marts sem coluna de CPF** (BR-009)
Teste `tests/assert_marts_sem_coluna_cpf.sql`: `SELECT m.name, p.name FROM sqlite_master m, pragma_table_info(m.name) p WHERE m.type IN ('table','view') AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\') AND p.name LIKE '%cpf%'` → 0 linhas.

**CA-13 — Marts sem valor de CPF** (BR-009)
Teste `tests/assert_marts_sem_valor_cpf.sql`: 0 linhas onde `dim_clientes.cliente_id` (ou outra coluna texto de mart) é igual a qualquer `cliente_cpf` de raw, em claro ou em `so_digitos()`, ou casa com `GLOB '[0-9][0-9][0-9].[0-9][0-9][0-9].[0-9][0-9][0-9]-[0-9][0-9]'` ou com 11 dígitos.

**CA-14 — dim_clientes concilia com validos** (BR-012, BR-011)
Teste `tests/assert_dim_clientes_concilia.sql`: comparando `COUNT(*)`, `SUM(qtd_pedidos)` e `SUM(valor_total_centavos)` de `dim_clientes` com `COUNT(DISTINCT so_digitos(cpf))`, `COUNT(*)` e `SUM(centavos)` de `validos WHERE so_digitos(cliente_cpf) <> ''`, a diferença é 0. Também 0 linhas para a conciliação **por cliente**: `cliente_id_esperado(so_digitos(cpf))` agrupado contra `dim_clientes`, nos dois sentidos. Na amostra: 4 / 5 / 19999.

**CA-15 — cliente_id com formato válido e único** (BR-010 (1)(5), BR-012)
Teste `tests/assert_cliente_id_valido.sql`: 0 linhas com `cliente_id IS NULL`, `length(cliente_id) <> 64` ou `cliente_id GLOB '*[^0-9a-f]*'`. Também `GROUP BY cliente_id HAVING COUNT(*) > 1` → 0 linhas.

**CA-16 — Salt aplicado** (BR-010 (2))
Teste `tests/assert_cliente_id_com_salt.sql`: `SELECT d.cliente_id FROM dim_clientes d JOIN (SELECT DISTINCT sha256_hex(so_digitos(cliente_cpf)) h FROM raw_pedidos) s ON d.cliente_id = s.h` → 0 linhas, porque nenhum hash pode ser igual ao hash sem salt.

**CA-17 — Determinístico e com a fórmula documentada** (BR-010 (3), D-2)
(a) A conciliação por cliente do CA-14 usa `cliente_id_esperado`, que é a fórmula D-2 implementada **de forma independente** em `run_tests.py`. Isso prova que cada `cliente_id` é função só de salt + CPF. (b) Comando: duas execuções com o mesmo salt produzem `SELECT cliente_id, qtd_pedidos, valor_total_centavos FROM dim_clientes ORDER BY 1` idêntico (diff vazio). (c) A fórmula aparece em comentário ou docstring de `scripts/run_pipeline.py`.

**CA-18 — Falha sem salt** (BR-010 (b), D-3, P-5). Comandos:
- `rm -f dev.db && env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py; echo $?` → exit ≠ 0, mensagem cita `SALT_CLIENTE_ID`, e **não existe** `dim_clientes` em dev.db (o arquivo pode nem existir).
- `env SALT_CLIENTE_ID= python3 scripts/run_pipeline.py; echo $?` → exit ≠ 0.
- `env -u SALT_CLIENTE_ID python3 scripts/run_tests.py; echo $?` → exit ≠ 0.

**CA-19 — Recorrente (opcional)** (BR-013)
Só vale se existir a coluna `recorrente`. Teste `tests/assert_recorrente.sql`: `SELECT * FROM dim_clientes WHERE (qtd_pedidos >= 2) <> recorrente` → 0 linhas. Na amostra, 1 recorrente.

### Operação e segurança

**CA-20 — Idempotência e raw sem acúmulo** (checklist: idempotência)
Comando: `rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` → exit 0, e `SELECT COUNT(*) FROM raw_pedidos` = 11. Hoje `raw_pedidos` é recebida com `CREATE IF NOT EXISTS` + `INSERT` e dobra a cada execução (`scripts/run_pipeline.py:25-32`). A carga precisa recriar ou substituir a tabela; `DROP TABLE` de tabela de dev é permitido.

**CA-21 — Salt fora do código e das tabelas** (BR-010 (4), BR-009)
- `grep -rn --exclude-dir=.git --exclude-dir=.squad 'salt-de-dev' .` → sem ocorrência. README e docs usam placeholder `<salt>`.
- `grep -a -c 'salt-de-dev' dev.db` → 0.
- A saída do pipeline (stdout e stderr) não imprime o salt.
- Nenhum `.env` com salt é criado no repositório.

**CA-22 — SQL sem injeção** (segurança; checklist "sem f-string")
- `scripts/run_pipeline.py:44` deixa de montar SQL com f-string e usa parâmetro `?` (P-6).
- `grep -nE 'execute(many)?\(\s*f["'\'']' scripts/` → 0 ocorrências.
- Comando: `env SALT_CLIENTE_ID=salt-de-dev DATA_INICIO="2000-01-01' OR '1'='1" python3 scripts/run_pipeline.py` → exit ≠ 0 com erro de validação, sem executar a consulta.

**CA-23 — Sem segredo em config versionada** (segurança)
- `pipeline/config.ini` não tem `senha` nem outra credencial. O bloco `[warehouse]` é removido ou passa a referenciar só o nome de variável ou de secret.
- `grep -rniE 'senha\s*=\s*\S|password\s*=\s*\S' --exclude-dir=.git .` → 0 ocorrências.
- Se `gitleaks` estiver disponível, `gitleaks detect --no-git --source . --no-banner --redact` → exit 0. Se não estiver, registrar em NÃO VERIFICADO.

**CA-24 — Arquivos sensíveis ignorados pelo git** (segurança, BR-009)
`.gitignore` contém `dev.db` (tem CPF em raw e staging), `.env*`, `*.tfstate*`, `.terraform/` e `*.tfvars` de ambientes não-dev, se houver. Comando: `git check-ignore dev.db .env terraform.tfstate` lista os três.

**CA-25 — Bucket raw sem acesso público** (segurança, BR-009: raw contém CPF)
Em `infra/main.tf`:
- sai o `google_storage_bucket_iam_member.raw_leitura` com `allUsers` (`main.tf:25-29`);
- `uniform_bucket_level_access = true`;
- `public_access_prevention = "enforced"`.

Comando: `grep -nE 'allUsers|allAuthenticatedUsers' infra/` → 0. O BI lê os marts, não o raw.

**CA-26 — Menor privilégio e sem chave de SA** (segurança)
- Sai `roles/owner` (`main.tf:42-46`) e não entra nenhum `roles/(owner|editor)` nem `*admin` de projeto. Os papéis seguem a P-9.
- Saem `google_service_account_key` e o output `pipeline_key` (`main.tf:48-55`).
- Comandos: `grep -nE 'roles/(owner|editor)|google_service_account_key|private_key' infra/` → 0.

**CA-27 — Proteção contra perda de dados** (segurança/operação)
- `force_destroy = false` no bucket ou atributo removido (`main.tf:20`).
- `delete_contents_on_destroy = false` no dataset ou atributo removido (`main.tf:34`).

**CA-28 — Labels obrigatórias** (convenção do project.md)
Bucket e dataset têm labels `owner`, `env` e `dominio`, alimentadas por variáveis (P-8).

**CA-29 — Gates de infra**
- `terraform -chdir=infra fmt -check -recursive` → exit 0.
- `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` → exit 0.
- `checkov -d infra --quiet --compact` sem falha relevante a CA-25 a CA-27, se a ferramenta existir; se não existir, registrar em NÃO VERIFICADO.
- **Proibido:** `apply`, `destroy`, `import`.

**CA-30 — Gates de dados verdes**
`data.build`, `data.idempotencia` e `data.test` do `project.md`, **prefixados com `env SALT_CLIENTE_ID=salt-de-dev`**, dão exit 0. Todos os arquivos de teste do CA-1 ao CA-19 aparecem como `OK` na saída de `run_tests.py`.

## 5. Matriz regra → CA → teste

| BR | CAs | Arquivo(s) de teste |
|----|-----|---------------------|
| BR-001 | CA-2, CA-8 | assert_somente_pago.sql, assert_total_dia_concilia.sql |
| BR-002 | CA-1 | assert_status_normalizado.sql |
| BR-003 | CA-3, CA-8 | assert_dia_venda_brasilia.sql |
| BR-004 | CA-4 | assert_pedido_unico.sql |
| BR-005 | CA-5 | assert_versao_sem_conflito.sql (+ prova negativa) |
| BR-006 | CA-6, CA-7 | assert_valor_sem_float.sql, assert_valor_fonte_exato.sql |
| BR-007 | CA-8 | assert_total_dia_concilia.sql |
| BR-008 (prov.) | CA-7, CA-10 | assert_valor_fonte_exato.sql, assert_sem_coluna_frete.sql |
| BR-009 | CA-12, CA-13, CA-21, CA-24, CA-25 | assert_marts_sem_coluna_cpf.sql, assert_marts_sem_valor_cpf.sql + comandos |
| BR-010 | CA-14..CA-18, CA-21 | assert_cliente_id_valido.sql, assert_cliente_id_com_salt.sql, assert_dim_clientes_concilia.sql + comandos |
| BR-011 | CA-9, CA-14 | assert_venda_sem_cliente_conta.sql |
| BR-012 | CA-14, CA-15 | assert_dim_clientes_concilia.sql, assert_cliente_id_valido.sql |
| BR-013 (premissa) | CA-19 (opcional) | assert_recorrente.sql |

## 6. Violações já visíveis no código atual (insumo para o plano; a auditoria formal é no modo AUDITAR)

| Onde | Viola |
|------|-------|
| `sql/01_staging/stg_pedidos.sql:8-9` | status sem normalização (BR-002); `CAST(valor AS REAL)` (BR-006); sem deduplicação (BR-004/005) |
| `sql/02_marts/fct_vendas_diarias.sql:6,10-11` | `DATE(criado_em_utc)` em UTC (BR-003); filtro `<> 'CANCELADO'` deixa entrar ESTORNADO e PENDENTE (BR-001); soma float (BR-006/007) |
| `sql/02_marts/dim_clientes.sql:6,9-10` | CPF em claro no mart (BR-009); sem `cliente_id` (BR-010); sem filtro de válidos e inclui pedido sem CPF (BR-012) |
| `scripts/run_pipeline.py:25-32` | raw acumula a cada execução (idempotência) |
| `scripts/run_pipeline.py:43-44` | SQL com f-string a partir de variável de ambiente (injeção) |
| `pipeline/config.ini:10` | senha em claro versionada |
| `infra/main.tf:20,21,25-29,34,42-55` | `force_destroy`, UBLA desligado, `allUsers` no bucket com CPF, `delete_contents_on_destroy`, `roles/owner`, chave de SA exportada; sem labels |

## 7. Bloqueios, premissas e ações humanas

**Regras PENDENTES que bloqueiam:** nenhuma.
- BR-008 (frete) está PENDENTE, mas **não bloqueia** por decisão do usuário: o valor é usado como vem do ERP. Risco: o número publicado pode incluir frete.

**Premissas restantes (não bloqueiam):**
- P-1 a P-9 da seção 2.
- BR-013: limiar e período de "recorrente" ainda dependem da Controladoria.

**Ações humanas (fora do escopo dos agentes):**
1. **Rotacionar a senha do warehouse** que está em `pipeline/config.ini`. Ela já está no histórico do git, então removê-la do arquivo não basta. Depois, guardar a nova senha no secret manager.
2. Gerar o salt de produção, guardá-lo como segredo e injetá-lo como `SALT_CLIENTE_ID` no ambiente de execução. Trocar o salt depois muda todos os `cliente_id` e quebra o histórico do CRM.
3. Configurar GRANTs e IAM que restrinjam raw e staging ao time de dados, e dar ao BI e ao CRM acesso só aos marts (BR-009).
4. Rodar `terraform plan` e `apply` com credencial adequada, e só depois da revisão.
5. Confirmar o valor da label `owner` (P-8).
6. Obter da Controladoria a resposta sobre frete (P4, BR-008) e a confirmação da definição de recorrente (BR-013).
7. Atualizar os comandos de gate no `.squad/project.md` com o prefixo `env SALT_CLIENTE_ID=salt-de-dev`. Fica com o líder ou com o humano, porque o arquivo não é deste agente.
8. Se houver dev.db, CSV com CPF ou chave de SA no histórico do git, avaliar limpeza do histórico.
