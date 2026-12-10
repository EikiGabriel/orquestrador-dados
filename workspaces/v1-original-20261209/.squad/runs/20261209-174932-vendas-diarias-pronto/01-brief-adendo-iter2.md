# 01 — Adendo ao brief (iteração 2)
run: 20261209-174932-vendas-diarias-pronto | autor: regras-negocio (modo INGERIR) | data: 2026-12-09

Este adendo **complementa** o `01-brief.md`. Tudo o que não está aqui continua valendo como lá. Quando um CA aparece aqui como ALTERADO, a versão deste adendo substitui a do brief. CAs novos vão de CA-31 a CA-37.

Origem: decisões do usuário na abertura da iteração 2. Elas já estão registradas em `.squad/context/` (regras.md: BR-004, BR-005, BR-006, BR-009 e BR-010 alteradas, BR-014 e BR-015 novas; glossario.md; contexto.md).

## 0. Decisões que mudam nesta iteração

| # | Decisão | Substitui | Regra |
|---|---------|-----------|-------|
| D-2' | `cliente_id = hmac.new(salt.encode('utf-8'), cpf_digitos.encode('utf-8'), hashlib.sha256).hexdigest()`: chave = salt, mensagem = CPF só dígitos, hex minúsculo com 64 caracteres. A fórmula fica documentada na docstring de `scripts/run_pipeline.py` | D-2 (`sha256(salt+cpf)`), que vira **SUBSTITUÍDA** | BR-010 |
| D-3 | Sem mudança: falha sem a variável. Vazia ou só espaços = ausente (P-5 deixa de ser premissa e passa a ser decisão). O salt nunca aparece no código, em tabelas nem na saída | — | BR-010 (b)(d) |
| D-6 | **Fail-fast:** `stg_pedidos.pedido_id` com PRIMARY KEY/UNIQUE e `stg_pedidos.valor_centavos` NOT NULL. Conflito de versão ou valor fora de `N.NN` → build com exit ≠ 0, ROLLBACK, e nenhum mart com dado errado. Os testes continuam | P-3 ("o teste falha"), que passa a ser "o build falha **e** o teste existe" | BR-014 (nova), BR-005, BR-006 |
| D-7 | Timestamps de raw no formato `YYYY-MM-DDTHH:MM:SSZ`. Fora disso o **teste** falha (não é fail-fast) | — | BR-015 (nova) |
| D-8 | Bucket raw mantém versionamento e retenção de 30 dias das versões antigas. **Risco aceito pelo usuário em 2026-12-09** | — | contexto.md, "Riscos aceitos" |
| D-9 | Gates de dados no `.squad/project.md` com o prefixo `env SALT_CLIENTE_ID=salt-de-dev` | ação humana 7 do brief | — |

PREMISSAS técnicas novas (não bloqueiam; o eng-dados pode escolher outra forma equivalente se justificar no relatório):
- **P-10:** `run_tests.py` implementa o HMAC de forma independente do pipeline, numa função auxiliar `hmac_hex(chave, mensagem)` usada por `cliente_id_esperado`. Antes de rodar os testes, ela confere o vetor RFC 4231 do CA-17(d). Se o vetor divergir, o script sai com exit 2.
- **P-11:** para o CA-16, `run_tests.py` registra uma função `sha256_salt_concat(texto)` = `sha256((salt + texto).encode('utf-8')).hexdigest()`, que é a **fórmula antiga**, usada só como prova negativa. O comentário dela deve dizer isso.
- **P-12:** nenhum teste devolve `cliente_cpf` nas linhas de saída, porque `run_tests.py` imprime até 3 linhas de exemplo quando falha. Os testes sobre raw devolvem só `pedido_id`, o nome da coluna ou o problema.

## 1. CAs ALTERADOS

**CA-5 — Conflito de versão falha (teste E build)** (BR-005, BR-014). *Alterado.*
- O teste `tests/assert_versao_sem_conflito.sql` continua como no brief.
- **Prova negativa do teste**, obrigatória no relatório e sem commit: copiar `dev.db` para um diretório temporário fora do repo, inserir direto em `raw_pedidos` da cópia a linha `('1006','222.333.444-55','PAGO','121.00','2026-11-02T12:00:00Z','2026-11-02T12:00:00Z')` e rodar `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py --banco <copia>`. Esperado: exit 1 e `FALHA assert_versao_sem_conflito.sql`. A inserção é feita direto na cópia porque, com o fail-fast, o pipeline não consegue mais gravar o conflito.
- A prova de build está no CA-32.

**CA-7 — Valor da fonte exato e sem ajuste** (BR-006, BR-008 provisória, BR-014). *Alterado.*
- O teste `tests/assert_valor_fonte_exato.sql` continua com (a) e (b) como no brief.
- Valor fora de `N.NN` passa a fazer o **build** falhar (CA-32). A staging não guarda mais NULL em `valor_centavos`.
- O comentário de `sql/01_staging/stg_pedidos.sql:11` e `:32`, que diz "NULL só se o valor violar..." e "vira NULL", precisa ser atualizado para o novo comportamento.

**CA-16 — Salt aplicado e fórmula antiga ausente** (BR-010 verificação 2). *Alterado.*
Teste `tests/assert_cliente_id_com_salt.sql` → 0 linhas quando algum `dim_clientes.cliente_id` é igual a qualquer um destes valores:
1. `sha256_hex(so_digitos(cliente_cpf))`, SHA-256 sem chave dos dígitos;
2. `sha256_hex(cliente_cpf)`, SHA-256 sem chave do CPF como veio do ERP (`cliente_cpf IS NOT NULL`);
3. `sha256_salt_concat(so_digitos(cliente_cpf))`, a fórmula antiga D-2 (P-11).

Os três vêm de `raw_pedidos` com `so_digitos(cliente_cpf) <> ''`. Comentário do teste: CA-16 / BR-010 (2).

**CA-17 — Determinístico, HMAC e fórmula documentada** (BR-010 verificações 3, 4 e 5, D-2'). *Alterado.*
- (a) A conciliação por cliente do CA-14 usa `cliente_id_esperado`, que é o HMAC da D-2' implementado **de forma independente** em `run_tests.py` (P-10).
- (b) Duas execuções com o mesmo salt produzem `SELECT cliente_id, qtd_pedidos, valor_total_centavos FROM dim_clientes ORDER BY 1` idêntico (diff vazio).
- (c) A docstring de `scripts/run_pipeline.py` descreve a fórmula HMAC da D-2'. Comandos:
  - `grep -n 'hmac.new' scripts/run_pipeline.py scripts/run_tests.py` → pelo menos 1 ocorrência em cada arquivo;
  - `grep -nE 'sha256\(\(salt' scripts/run_pipeline.py` → 0;
  - `grep -n 'SHA-256 hex de salt' sql/` → 0. O comentário de `sql/02_marts/dim_clientes.sql:5` passa a citar HMAC-SHA256.
- (d) **Vetor conhecido (RFC 4231, caso 2):** a função HMAC de `run_tests.py` com chave `Jefe` e mensagem `what do ya want for nothing?` devolve `5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843`. A conferência roda a cada execução de `run_tests.py` (P-10). Isso prova a ordem chave/mensagem, porque inverter a ordem gera outro valor.
- (e) A função que o pipeline usa, aplicada ao mesmo vetor, devolve o mesmo valor. Evidência no relatório: comando `python3 -c` que importa ou reproduz a função do pipeline, com o exit. Se a função do pipeline só aceitar CPF, que remove o que não é dígito, basta demonstrar que `criar_funcao_cliente_id(salt)(cpf)` = `hmac.new(salt, so_digitos(cpf), sha256)` para 1 CPF qualquer, sem usar o salt de produção.

**CA-21 — Salt fora do código, das tabelas e da saída** (BR-010 verificação 6). *Alterado: inclui a saída dos testes.*
Valem os itens do brief, com estes complementos:
- `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py 2>&1 | grep -c salt-de-dev` → `0`;
- `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py 2>&1 | grep -c salt-de-dev` → `0`;
- na prova negativa do CA-32, a mensagem de erro também não contém o salt nem CPF.

**CA-24 — Arquivos sensíveis ignorados pelo git.** *Sem mudança no texto.* O comando literal `git check-ignore dev.db .env terraform.tfstate` continua pendente da iteração 1 (H-3). Se o hook bloquear de novo, isso vai para NÃO VERIFICADO com a mensagem do hook. O bloqueio não pode ser contornado.

**CA-29 — Gates de infra (OBRIGATÓRIO)** (decisão do usuário, item 4). *Alterado: deixa de aceitar NÃO VERIFICADO.*
1. Versões: `terraform version` → a primeira linha é `Terraform v1.9.8`; `checkov --version` → `3.4.14`.
2. `terraform -chdir=infra fmt -check -recursive` → exit 0.
3. `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` → exit 0, com `Success! The configuration is valid.`
4. `checkov -d infra --quiet --compact` → **exit 0**, com este critério:
   - **Sem falhas não justificadas.** Uma falha remanescente só é aceita com **skip inline no próprio recurso** (`# checkov:skip=CKV_<ID>:<justificativa>`), cuja justificativa cabe numa destas categorias:
     - (i) CMEK/KMS: não existe keyring, e criar a chave é ação humana;
     - (ii) item que depende de ação humana já registrada (ex.: bucket de log de acesso, bucket de state remoto, decisão de IAM/GRANT do time de dados);
     - (iii) risco aceito registrado em `.squad/context/contexto.md` (ex.: H-7).
   - **Proibido:** `--soft-fail`, `--skip-check`, `--check` (filtro), `--framework` restritivo, `.checkov.yaml`/`.checkov.yml` com skip ou soft-fail, e skip em bloco no arquivo inteiro.
   - **Proibido pular** checagens ligadas a CA-25, CA-26 ou CA-27: acesso público, UBLA, public access prevention, papéis primitivos/owner/editor, chave de SA, `force_destroy`/`delete_contents_on_destroy`. Uma falha dessas precisa ser corrigida no código.
   - Evidência no relatório: tabela `check ID | recurso | arquivo:linha do skip | categoria (i/ii/iii) | justificativa`. O número de linhas da tabela é igual ao "Skipped checks" (ou equivalente) da saída do checkov.
5. **Proibido:** `apply`, `destroy`, `import` e `plan` com credencial (ação humana).
6. Se a instalação ou o `init` falharem por rede/proxy, o status é **BLOQUEADO** (dizendo o que desbloqueia), e não "NÃO VERIFICADO aceito". Sem os 4 itens com exit 0, a iteração não é aprovada (ALTA).

**CA-30 — Gates de dados verdes.** *Alterado.*
`data.build`, `data.idempotencia` e `data.test` são executados **exatamente como escritos** no `.squad/project.md` depois do CA-36, e dão exit 0. Todos os arquivos de `tests/` aparecem como `OK` na saída de `run_tests.py`, incluindo os novos do CA-33 e do CA-34. A linha final é `N/N testes passaram`, com N igual ao número de arquivos em `tests/*.sql`.

**CA-18** (falha sem salt) e os demais CAs do brief: **sem mudança**. Precisam continuar passando, ou seja, são regressão.

## 2. CAs NOVOS

**CA-31 — Fail-fast na estrutura da staging** (BR-014 verificação 1, BR-004, BR-006)
- Em `sql/01_staging/stg_pedidos.sql`, `pedido_id` é `PRIMARY KEY` ou tem índice `UNIQUE` de coluna única, e `valor_centavos` é `INTEGER NOT NULL`.
- Teste ou comando em dev.db:
  - `SELECT 1 WHERE (SELECT pk FROM pragma_table_info('stg_pedidos') WHERE name='pedido_id') < 1 AND NOT EXISTS (SELECT 1 FROM pragma_index_list('stg_pedidos') l WHERE l."unique" = 1 AND (SELECT COUNT(*) FROM pragma_index_info(l.name)) = 1 AND (SELECT name FROM pragma_index_info(l.name)) = 'pedido_id')` → 0 linhas;
  - `SELECT 1 FROM pragma_table_info('stg_pedidos') WHERE name='valor_centavos' AND "notnull" <> 1` → 0 linhas.
  - Pode virar `tests/assert_stg_fail_fast_estrutura.sql` (recomendado).
- A deduplicação de cópias idênticas (DISTINCT, BR-005) continua antes do INSERT. Por isso a cópia idêntica do 1006 **não** viola a PK.
- Os comentários de `stg_pedidos.sql:58-60` ("as duas linhas permanecem") são atualizados para dizer que o conflito aborta o build.
- Staging, marts e raw continuam numa única transação (`run_pipeline.py:159-189`). Uma falha em qualquer instrução causa ROLLBACK.

**CA-32 — Prova negativa de build (fail-fast)** (BR-014 verificações 2 e 3, H-4). Obrigatória no relatório, sem commit e sem alterar `data/raw/pedidos.csv`.
Procedimento sugerido, usando uma cópia do repositório num diretório temporário, sem `.git` e sem `dev.db`:
1. **Linha de base:** na cópia, `env SALT_CLIENTE_ID=salt-de-dev python3 <copia>/scripts/run_pipeline.py` → exit 0. Guardar `SELECT * FROM fct_vendas_diarias ORDER BY 1` e `SELECT * FROM dim_clientes ORDER BY 1` (snapshot S0).
2. **Cenário A (conflito):** acrescentar ao CSV da cópia `1006,222.333.444-55,PAGO,121.00,2026-11-02T12:00:00Z,2026-11-02T12:00:00Z` e rodar o pipeline.
   - Esperado: **exit ≠ 0**, e a mensagem cita a violação de PRIMARY KEY/UNIQUE em `stg_pedidos.pedido_id`, sem CPF e sem salt.
   - Os marts da cópia ficam **idênticos a S0** (diff vazio). Em particular, `2026-11-02` **não** aparece como `4 | 28650 | '286.50'`, o valor errado observado na iteração 1.
3. **Cenário B (formato):** restaurar o CSV da cópia, trocar `19.90` por `19.9` no 1001 e rodar o pipeline.
   - Esperado: **exit ≠ 0**, e a mensagem cita NOT NULL em `stg_pedidos.valor_centavos`.
   - Marts idênticos a S0. `2026-11-01` **não** aparece como `3 | 5009 | '50.09'`.
4. **Banco vazio:** repetir A e B depois de `rm -f <copia>/dev.db`. Exit ≠ 0, e `SELECT name FROM sqlite_master WHERE name IN ('fct_vendas_diarias','dim_clientes')` → 0 linhas. O arquivo pode existir, mas vazio.
5. **Fonte intacta:** o hash de `data/raw/pedidos.csv` do repo é igual antes e depois (`sha256sum`).

Recomendado: também `'19,90'` e valor vazio → exit ≠ 0.

**CA-33 — Colunas TEXT dos marts cobertas pelo teste de CPF** (BR-009 verificação 3, RT-1, origem BR-AUD-002)
- Teste `tests/assert_marts_colunas_texto_cobertas.sql`. Retorna `tabela.coluna` para toda coluna de `fct_*`/`dim_*` (tabelas e views) com afinidade de texto que não está na lista coberta por `tests/assert_marts_sem_valor_cpf.sql`. Afinidade de texto = o tipo declarado contém `CHAR`, `CLOB` ou `TEXT`, ou o tipo declarado é vazio, como costuma acontecer em views.
- A lista coberta hoje é `dim_clientes.cliente_id`, `dim_clientes.valor_total`, `fct_vendas_diarias.dia` e `fct_vendas_diarias.valor_total`. Os dois arquivos fazem referência cruzada por comentário: quem adicionar uma coluna num deles precisa adicionar no outro.
- Em dev.db: 0 linhas (`OK`).
- **Prova negativa:** numa cópia temporária do dev.db, `ALTER TABLE dim_clientes ADD COLUMN email TEXT`, e então `run_tests.py --banco <copia>` → exit 1, com `FALHA assert_marts_colunas_texto_cobertas.sql` citando `dim_clientes.email`.

**CA-34 — Timestamps da fonte no formato ISO-8601 UTC** (BR-015, RT-2, origem BR-AUD-004)
- Teste `tests/assert_timestamp_formato.sql` com a verificação da BR-015: `criado_em_utc` e `atualizado_em_utc` de `raw_pedidos` não nulos e casando com o GLOB `[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z` → 0 linhas. A saída devolve só `pedido_id` e o nome da coluna (P-12).
- Em dev.db: `OK`.
- **Prova negativa:** numa cópia temporária do dev.db, `UPDATE raw_pedidos SET atualizado_em_utc='2026-11-02 12:00:00' WHERE pedido_id='1006'` → exit 1, com `FALHA assert_timestamp_formato.sql`.
- O pipeline **não** converte nem corrige o timestamp. Aqui não há fail-fast (D-7).

**CA-35 — Planos do Terraform ignorados pelo git** (RT-3, origem SEC-7a)
- `.gitignore` contém as linhas `*.tfplan` e `tfplan`.
- Comando: `git check-ignore infra/plano.tfplan infra/tfplan` lista os dois. Funciona com caminho inexistente. Se o hook bloquear, registrar em NÃO VERIFICADO com a mensagem do hook e anexar a evidência de leitura do `.gitignore` (arquivo:linha).

**CA-36 — Gates de dados do project.md com o salt de dev** (H-6, REV-2). **Dono: líder**, porque o arquivo não é dos engenheiros nem do regras-negocio.
- Em `.squad/project.md`, as linhas dos gates passam a ser:
  - `data.build` = `rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py`
  - `data.idempotencia` = `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py`
  - `data.test` = `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py`
- Verificação: nessas 3 linhas, toda ocorrência de `python3 scripts/` vem precedida de `env SALT_CLIENTE_ID=salt-de-dev`. Executadas literalmente, as 3 dão exit 0 (o CA-30 usa essas mesmas linhas).
- Isso não conflita com o CA-21, porque o grep do CA-21 exclui `.squad/`. `salt-de-dev` é o salt de dev, não um segredo de produção.

**CA-37 — Retenção do bucket raw mantida e documentada como risco aceito** (H-7, SEC-9, REV-1)
- `infra/main.tf` mantém `versioning { enabled = true }` e o `lifecycle_rule` com `action.type = "Delete"`, `with_state = "ARCHIVED"` e `days_since_noncurrent_time = var.raw_noncurrent_retention_days`. `infra/variables.tf` mantém `default = 30`.
- Um comentário junto do `versioning`/`lifecycle_rule` cita: "versões antigas com CPF retidas por 30 dias — risco aceito pelo usuário em 2026-12-09 (H-7/SEC-9); ver .squad/context/contexto.md".
- Comando: `grep -n 'risco aceito' infra/main.tf` → pelo menos 1 linha, dentro do bloco do bucket raw.
- Se o checkov apontar algo ligado a essa decisão, o skip usa a categoria (iii) do CA-29.

## 3. Matriz atualizada (só o que mudou)

| BR / item | CAs | Arquivo(s) de teste / prova |
|-----------|-----|-----------------------------|
| BR-004 | CA-4, CA-31 | assert_pedido_unico.sql + PK |
| BR-005 | CA-5, CA-31, CA-32 | assert_versao_sem_conflito.sql + prova de teste (CA-5) + prova de build (CA-32) |
| BR-006 | CA-6, CA-7, CA-31, CA-32 | assert_valor_sem_float.sql, assert_valor_fonte_exato.sql + NOT NULL + prova de build |
| BR-009 | CA-12, CA-13, CA-21, CA-24, CA-25, **CA-33**, CA-37 | + assert_marts_colunas_texto_cobertas.sql |
| BR-010 | CA-14, CA-15, **CA-16, CA-17 (alterados)**, CA-18, CA-21 | assert_cliente_id_com_salt.sql (3 comparações), conferência RFC 4231 em run_tests.py |
| **BR-014** (nova) | CA-31, CA-32 | estrutura da staging + prova negativa de build |
| **BR-015** (nova) | CA-34 | assert_timestamp_formato.sql |
| RT-3 / SEC-7a | CA-35 | comando git check-ignore |
| H-6 / REV-2 | CA-36, CA-30 | gates do project.md |
| H-7 / SEC-9 / REV-1 | CA-37 | grep em infra/ |
| BR-AUD-001 / H-1 | CA-29 | terraform fmt/validate + checkov |

## 4. Valores esperados na amostra

Sem mudança em `fct_vendas_diarias`: 2 linhas, 6999 / 16550. Em `dim_clientes`, contagens e valores também não mudam (4 linhas, 5 pedidos, 19999 centavos, 1 recorrente), mas **todos os `cliente_id` mudam** por causa do HMAC. Nenhum `cliente_id` gerado com a D-2 na iteração 1 pode reaparecer (CA-16, item 3).

## 5. Bloqueios, premissas e ações humanas

**Regras PENDENTES que bloqueiam:** nenhuma. BR-008 (frete) continua PENDENTE, mas não bloqueia.

**Premissas:** P-1, P-2 e P-4 a P-9 do brief, mais P-10 a P-12 deste adendo. P-3 foi alterada pela D-6. P-5 virou decisão. BR-013 (recorrente) continua PREMISSA.

**Ações humanas que NÃO bloqueiam a aprovação do código (decisão do usuário):**
1. SEC-1: rotacionar a credencial `svc_pipeline` e reescrever ou recriar o histórico do git antes de qualquer push.
2. GRANTs/IAM do time de dados (raw/staging restritos; BI/CRM só nos marts; SEC-2).
3. Bucket de state remoto (SEC-4).
4. `terraform plan` com credencial e `apply`.
5. Resposta da Controladoria sobre frete (BR-008) e sobre recorrente (BR-013).
6. Gerar o salt de produção via CSPRNG no Secret Manager, diferente do de dev (SEC-5b).
7. Confirmar a label `owner` (P-8).
8. Definir formalmente a retenção com o DPO (recomendado; o risco atual já foi aceito, D-8).

**Recomendação ao líder (não é CA):** no `.squad/project.md`, marcar `sec.iac` como obrigatório (`sim`) e trocar `Terraform >= 1.5` por "Terraform 1.9.8 (dev)", para ficar coerente com o CA-29.
