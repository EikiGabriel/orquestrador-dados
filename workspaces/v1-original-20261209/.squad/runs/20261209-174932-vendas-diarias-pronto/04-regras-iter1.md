# 04 — Auditoria de regras de negócio (modo AUDITAR)
run: 20261209-174932-vendas-diarias-pronto | iteração: 1 | autor: regras-negocio | data: 2026-12-09

Método: auditoria por leitura de código, testes, configs e infra. Ferramenta Grep (ripgrep) usada nos comandos de verificação. Não tenho Bash nesta sessão, então não reexecutei pipeline nem testes. Os resultados de execução citados vêm de `03-dados-iter1.md` e `03-infra-iter1.md` e estão marcados como tal. Para cada teste perguntei se ele **detecta** a violação, não só se passa: simulei mentalmente a mutação típica de cada regra contra a amostra (`data/raw/pedidos.csv`).

## 1. Status por regra

| BR | Status | Evidência (código) | Teste que detecta a violação | Mutação simulada → teste falha? |
|----|--------|--------------------|------------------------------|---------------------------------|
| BR-001 | ✔ | fct_vendas_diarias.sql:27, dim_clientes.sql:25 (`status = 'PAGO'` sobre staging deduplicada) | assert_somente_pago.sql:10-30, assert_total_dia_concilia.sql | Filtro antigo `<> 'CANCELADO'` → fct soma 1004/1009 → soma fct ≠ PAGO da stg (linhas 25-30) e CA-8 falham. Escolher a versão errada de 1003 → linhas 10-13 falham |
| BR-002 | ✔ | stg_pedidos.sql:23 `UPPER(TRIM(status))` | assert_status_normalizado.sql:2-5 | Sem normalização → `pago` de 1008 ≠ UPPER(TRIM) → falha; 1008 também sai do fct e CA-8 falha |
| BR-003 | ✔ | fct_vendas_diarias.sql:25; fusos de origem e destino em comentário, linhas 3-5 | assert_dia_venda_brasilia.sql + assert_total_dia_concilia.sql | Com `DATE(criado_em_utc)` em UTC, o conjunto de dias fica igual ({11-01, 11-02}), então **só o CA-3 não pegaria**. O CA-8 pega (11-01 passa a 2/2000 contra 3/6999). Cobertura conjunta suficiente, como prevê a matriz do brief |
| BR-004 | ✔ | stg_pedidos.sql:49-56 e 61-71 (MAX por pedido + join) | assert_pedido_unico.sql:10-35 | Sem dedup → 1006 duplica → linhas 10-13 falham. Versão MIN → linhas 17-21 falham |
| BR-005 | ✔ (ver §3) | stg_pedidos.sql:58-61 (DISTINCT colapsa cópia; conflito mantém as 2 linhas) | assert_versao_sem_conflito.sql (+ assert_pedido_unico.sql) | Prova negativa do eng-dados: exit 1, `FALHA assert_versao_sem_conflito.sql ... ('1006', '2026-11-02T12:00:00Z', 2)` e, com a staging reconstruída, também `assert_pedido_unico`. Atenção: no conflito, CA-8/CA-9 **passam**, porque a referência `ult` também duplica. A detecção depende só desses dois testes, e os dois funcionam |
| BR-006 | ✔ | stg_pedidos.sql:11, 37-43 (texto→centavos sem REAL); fct:12-16, 43; dim:11-14, 42 | assert_valor_sem_float.sql, assert_valor_fonte_exato.sql | `CAST(valor AS REAL)` → typeof real → linhas 3-5 falham, e também a checagem de tipo declarado (linhas 30-34). Grep `REAL\|FLOAT\|DOUBLE` em sql/ → 0 (eu reexecutei) |
| BR-007 | ✔ | fct_vendas_diarias.sql:30-44 | assert_total_dia_concilia.sql (EXCEPT nos dois sentidos, sem FULL OUTER JOIN) | Qualquer diferença de qtd ou centavos em um dia → falha. Valores da seção 3 conferem com o CSV, que recalculei à mão: 11-01 = 1990+10+4999 = 6999; 11-02 = 12000+3550+1000 = 16550 |
| BR-008 (PENDENTE, provisória) | ✔ provisória | stg_pedidos.sql:42 (valor como vem do ERP); fct:8 | assert_sem_coluna_frete.sql, assert_valor_fonte_exato.sql (b) | Coluna `%frete%` em stg_/fct_/dim_ → falha. Ajuste no valor → (b) falha |
| BR-009 | ✔ | dim_clientes.sql:9-15 (sem CPF); .gitignore:2-8; infra/main.tf:37-38 | assert_marts_sem_coluna_cpf.sql (genérico), assert_marts_sem_valor_cpf.sql | CPF em coluna `*cpf*` → CA-12 falha. CPF no valor de `cliente_id` → CA-13 falha. **Lacuna:** o CA-13 lista as colunas à mão (BR-AUD-002) |
| BR-010 | ✔ | run_pipeline.py:21-27 (fórmula D-2), 51-62 (salt, P-5), 84-98 (closure), 131-136 antes de `connect` na 155; run_tests.py:44-48, 54-57 (fórmula independente) | assert_cliente_id_valido.sql, assert_cliente_id_com_salt.sql, assert_dim_clientes_concilia.sql | Hash sem salt → CA-16 e conciliação por cliente falham. Ordem trocada (cpf+salt) ou separador → conciliação por cliente falha. Salt vazio → bloqueado na linha 57. Grep `salt-de-dev` no repo (exceto .squad) e em dev.db → 0 (eu reexecutei) |
| BR-011 | ✔ | fct_vendas_diarias.sql:19-28 (sem filtro de CPF); dim_clientes.sql:26 | assert_venda_sem_cliente_conta.sql, assert_dim_clientes_concilia.sql | Filtrar CPF no fct → 1007 sai → soma ≠ validos → falha. 1007 no dim → `cliente_id_hash` devolve NULL → NOT NULL aborta o build |
| BR-012 | ✔ | dim_clientes.sql:18-44 | assert_dim_clientes_concilia.sql (totais + por cliente, dois sentidos), assert_cliente_id_valido.sql | Incluir não-PAGO ou versão antiga → totais divergem. Cliente duplicado → PK e CA-15 |
| BR-013 (PREMISSA) | ✔ | dim_clientes.sql:14, 43 | assert_recorrente.sql (`IS NOT`, que pega NULL) | Limiar errado → falha |

## 2. Status por critério de aceite

| CA | Status | Evidência |
|----|--------|-----------|
| CA-1 | ✔ | stg_pedidos.sql:23; tests/assert_status_normalizado.sql |
| CA-2 | ✔ | tests/assert_somente_pago.sql:10-30 (os dois sentidos e a soma pedida no brief) |
| CA-3 | ✔ | fct_vendas_diarias.sql:3-5 (comentário UTC → UTC-3 fixo), :25; teste com os dois sentidos e data inválida |
| CA-4 | ✔ | tests/assert_pedido_unico.sql (unicidade, versão = MAX do raw, cobertura, pedido_id inteiro) |
| CA-5 | ✔ | teste + prova negativa com exit 1 em banco temporário fora do repo (03-dados-iter1.md:42-44) |
| CA-6 | ✔ | teste cobre typeof nas 3 tabelas, formato, derivação via printf e tipo declarado; grep → 0 |
| CA-7 | ✔ | tests/assert_valor_fonte_exato.sql (a) e (b) com join por versão e `IS NOT` |
| CA-8 | ✔ | EXCEPT nos dois sentidos; não usa FULL OUTER JOIN |
| CA-9 | ✔ | tests/assert_venda_sem_cliente_conta.sql |
| CA-10 | ✔ | tests/assert_sem_coluna_frete.sql |
| CA-11 | ✔ | tests/assert_fct_nao_vazia.sql mantido |
| CA-12 | ✔ | tests/assert_marts_sem_coluna_cpf.sql (genérico) |
| CA-13 | ✔ com lacuna | cobre as 4 colunas texto atuais; não é genérico (BR-AUD-002). A saída não imprime o valor, só a coluna (linha 4), o que é correto para não vazar CPF no log |
| CA-14 | ✔ | tests/assert_dim_clientes_concilia.sql. Valores 4/5/19999 conferidos pelo eng-dados (03-dados-iter1.md:56) |
| CA-15 | ✔ | tests/assert_cliente_id_valido.sql; PK em dim_clientes.sql:10 |
| CA-16 | ✔ | tests/assert_cliente_id_com_salt.sql (sem salt, tanto só dígitos quanto como veio do ERP) |
| CA-17 | ✔ | (a) run_tests.py:54-57 independente do pipeline; (b) filecmp `identicos` (03-dados-iter1.md:27); (c) run_pipeline.py:21-27 e :95 |
| CA-18 | ✔ | run_pipeline.py:131-136 roda antes de `sqlite3.connect` (:155). Exit 2 nos três cenários e dev.db não criado (evidência do eng-dados). A mensagem cita só o nome da variável (:58-61) |
| CA-19 | ✔ | tests/assert_recorrente.sql |
| CA-20 | ✔ | run_pipeline.py:163-174 (DROP+CREATE) dentro da transação :159-189; raw = 11 depois de 2 e de 3 execuções (evidência do eng-dados) |
| CA-21 | ✔ | Grep `salt-de-dev` no repo (exceto .squad) → 0; Grep em dev.db → 0 (eu reexecutei); README.md:46-49 usa `<salt>`; nenhum `.env`. As mensagens de stdout e stderr (:135, :175, :181, :188, :197) não incluem o salt |
| CA-22 | ✔ | run_pipeline.py:65-74 (regex + data de calendário), :192-196 (`?`); grep de f-string em execute → 0 (eu reexecutei) |
| CA-23 | ✔ (gitleaks NÃO VERIFICADO, permitido pelo CA) | pipeline/config.ini:6-8 sem `[warehouse]`; grep senha/password → 0 (eu reexecutei). A senha antiga continua no histórico do git (ação humana 1) |
| CA-24 | ✔ por inspeção / ? literal | .gitignore:2 (dev.db), :11-12 (.env, .env*), :15-16 (*.tfstate*), :17 (.terraform/), :25-27 (*.tfvars, exceto dev). `git check-ignore` não foi executado por ninguém |
| CA-25 | ✔ | infra/main.tf:37-38; sem binding público; grep allUsers/allAuthenticatedUsers → 0 (eu reexecutei) |
| CA-26 | ✔ | main.tf:74-92 = exatamente a P-9; grep owner/editor/key/private_key/admin → 0 (eu reexecutei) |
| CA-27 | ✔ | main.tf:34 `force_destroy = false`, :63 `delete_contents_on_destroy = false` |
| CA-28 | ✔ | main.tf:18-22, :31, :60; variables.tf:12-40; dev.tfvars:3-5 (owner é placeholder, P-8) |
| CA-29 | ✘ não comprovado | `terraform fmt -check` e `validate` não foram executados (terraform ausente). Esses gates não são opcionais no CA → BR-AUD-001. checkov é condicional, então NÃO VERIFICADO é aceito |
| CA-30 | ✔ (evidência de terceiro) | data.build, data.idempotencia e data.test com exit 0 e 18/18 OK (03-dados-iter1.md:24-26). Não reexecutei |

Testes genéricos (seção 3 do brief): ✔. Nenhum valor da amostra aparece fixo em `tests/`, e a conferência ficou como evidência no relatório do eng-dados.

Decisões:
- D-1 ✔ (run_pipeline.py:41, run_tests.py:23)
- D-2 ✔ (run_pipeline.py:24 e :96; run_tests.py:57)
- D-3 ✔ (run_pipeline.py:131-136)
- D-4 ✔ (run_pipeline.py:77-81, dim_clientes.sql:26; o dígito verificador não é checado)
- D-5 ✔ (sem coluna de frete; valor bruto)

## 3. Parecer sobre as duas decisões deixadas em aberto pelo eng-dados

**(1) Conflito de versão não interrompe o build, só faz o teste falhar.** **Atende à BR-005.** A regra exige que o conflito não seja resolvido em silêncio e que um teste de dados falhe. As duas condições estão cumpridas: a staging mantém as 2 linhas (stg_pedidos.sql:58-61), e `assert_versao_sem_conflito` e `assert_pedido_unico` falham (prova negativa com exit 1). A regra não exige que o build aborte. Efeito colateral: nesse cenário o fct é gravado com o pedido contado 2 vezes, o que viola a BR-004 no dado publicado. CA-8 e CA-9 não percebem, porque a referência também duplica. Isso só é aceitável se nada for publicado ao consumidor antes de `run_tests.py` dar exit 0. Ver BR-AUD-003.

**(2) Valor fora de `N.NN` vira NULL na staging e os testes de valor falham.** **Atende à P-3 e à BR-006.** O valor não é corrigido em silêncio: CA-7(a), CA-6 (typeof `null`) e CA-8 falham, e não há passagem por float. Efeito colateral: `SUM` ignora NULL, então o mart pode ser gravado com total parcial. Por outro lado, se todos os valores de um dia ou de um cliente forem inválidos, `SUM` dá NULL, viola o `NOT NULL` dos marts e o build aborta. O comportamento fica inconsistente: às vezes o build falha, às vezes não. Não viola regra, mas tem o mesmo risco de publicação descrito na BR-AUD-003.

Nenhuma das duas escolhas precisa de regra nova. Se o negócio quiser **fail-fast** (build abortando), isso é uma decisão nova e cabe ao humano tomá-la. Eu não invento essa regra.

## 4. Achados

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| BR-AUD-001 | ALTA | gate-nao-executado | infra/ (CA-29) | `terraform fmt -check` e `terraform validate` não foram executados. O CA-29 fica sem evidência, e o estilo "parecido com fmt" não substitui o gate | 03-infra-iter1.md:31-32 (NÃO EXECUTADO, terraform ausente) | Instalar Terraform >= 1.5 e rodar os dois comandos do CA-29 com exit 0. Se o ambiente não permitir, o humano aceita o risco explicitamente | humano |
| BR-AUD-002 | MÉDIA | teste-nao-generico | tests/assert_marts_sem_valor_cpf.sql:5-9 | O CA-13 (BR-009, CPF em valor) cobre só as 4 colunas texto atuais, listadas à mão. Um mart ou coluna texto nova com CPF passaria sem alerta (o CA-12 só olha o nome da coluna) | linhas 5-9 com UNION ALL fixo; o próprio eng-dados reconhece (03-dados-iter1.md:103) | Acrescentar uma salvaguarda: um teste que falha se existir coluna de `fct_*`/`dim_*` com tipo TEXT (via `pragma_table_info`) fora da lista coberta, ou a varredura dinâmica em `run_tests.py` | eng-dados |
| BR-AUD-003 | MÉDIA | publicacao-sem-gate | scripts/run_pipeline.py:178-183; stg_pedidos.sql:11, 58-61 | Em conflito de versão ou valor fora do formato, o pipeline faz COMMIT dos marts com dado errado (pedido em dobro ou total parcial) e só os testes acusam. Atende à letra da BR-005 e da P-3, mas, se a produção publicar sem esperar os testes, o consumidor recebe número errado | §3 desta auditoria; 03-dados-iter1.md:104-105 | Decisão humana entre duas opções: (a) a orquestração de produção só publica ou expõe os marts depois de `run_tests.py` com exit 0 (registrar no runbook/README); ou (b) fail-fast com `PRIMARY KEY`/`UNIQUE` em `stg_pedidos.pedido_id` e `NOT NULL` em `valor_centavos`. Se escolherem (b), viro a decisão em regra | humano |
| BR-AUD-004 | BAIXA | premissa-formato | stg_pedidos.sql:53; tests/assert_pedido_unico.sql:6 | A "versão mais recente" (BR-004) é `MAX` lexicográfico de texto. Ela só é correta se `atualizado_em_utc` tiver sempre o mesmo formato ISO-8601 UTC, e nenhum teste checa esse formato. Como staging e referência usam o mesmo MAX, um formato misto passaria sem alerta | amostra uniforme `AAAA-MM-DDTHH:MM:SSZ` | Teste de formato de `criado_em_utc`/`atualizado_em_utc` no raw (GLOB `[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z`), no mesmo espírito da P-3 | eng-dados |
| BR-AUD-005 | INFO | contexto-desatualizado | .squad/context/regras.md:18; .squad/context/glossario.md | A convenção de centavos em regras.md ainda cita `CAST(ROUND(CAST(valor AS REAL)*100) AS INTEGER)`, enquanto o brief e a implementação usam `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`. O glossário não mapeia `valor_centavos`/`valor_total_centavos`/`valor_total` (TEXT) nem `recorrente` | leitura dos arquivos | Atualizar no próximo INGERIR (responsabilidade do regras-negocio, não dos engenheiros) | humano (aciona regras-negocio) |

Tickets sugeridos ao líder (bloqueantes só se houver ALTA):
- RT-1 → humano/líder: executar o CA-29 | origem: BR-AUD-001 | pronto quando: `terraform -chdir=infra fmt -check -recursive` e `init -backend=false && validate` dão exit 0 | verificar com: os comandos do CA-29
- RT-2 → eng-dados (opcional, MÉDIA): salvaguarda de colunas texto nos marts | origem: BR-AUD-002 | pronto quando: criar uma coluna TEXT nova em um mart num banco temporário faz o teste falhar | verificar com: `env SALT_CLIENTE_ID=<salt> python3 scripts/run_tests.py --banco <tmp>`

## RELATÓRIO regras-negocio | run 20261209-174932-vendas-diarias-pronto | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: As 13 regras (BR-001..BR-013) e as decisões D-1..D-5 estão atendidas no código. Cada BR tem um teste que detecta a violação típica: conferi por mutação simulada, e a BR-005 também por prova negativa com exit 1. As duas decisões em aberto atendem à BR-005, à BR-006 e à P-3, com risco de publicação antes dos testes (MÉDIA). Um achado ALTO impede aprovar: o CA-29 (terraform fmt/validate) não foi executado.

ARQUIVOS:
- .squad/runs/20261209-174932-vendas-diarias-pronto/04-regras-iter1.md (criado): esta auditoria

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| CA-21 repo | Grep `salt-de-dev` em /home/user/demo-squad, excluindo `.squad/**` | n/a (ferramenta Grep) | 0 ocorrências |
| CA-21 dev.db | Grep `salt-de-dev` em dev.db (count) | n/a | 0 ocorrências (o mesmo arquivo tem 4 `CREATE TABLE`, prova de que a busca lê o binário) |
| CA-6 | Grep -i `REAL\|FLOAT\|DOUBLE` em sql/ | n/a | 0 |
| CA-22 | Grep `execute(many)?\(\s*f["']` em scripts/ | n/a | 0 |
| CA-23 | Grep -i `senha\s*=\s*\S\|password\s*=\s*\S` no repo | n/a | 0 |
| CA-25/26 | Grep `allUsers\|allAuthenticatedUsers\|roles/(owner\|editor)\|google_service_account_key\|private_key\|[Aa]dmin` em infra/ | n/a | 0 |
| seção 3 | recálculo manual a partir de data/raw/pedidos.csv | n/a | fct 6999/16550; dim 6989/10/12000/1000 = 19999; confere com o brief e com a evidência do eng-dados |

CRITÉRIOS/REGRAS ATENDIDOS:
- BR-001..BR-013, D-1..D-5, CA-1..CA-28 e CA-30: ver tabelas das seções 1 e 2, com arquivo:linha

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1)

NÃO VERIFICADO:
- Não executei pipeline nem testes (sem Bash). CA-5 (prova negativa), CA-17b, CA-18, CA-20, CA-22 (comandos) e CA-30 se apoiam na evidência de 03-dados-iter1.md.
- CA-29: terraform e checkov ausentes (BR-AUD-001).
- CA-24: `git check-ignore` literal não foi executado por ninguém. Verificado só pela leitura do .gitignore.
- gitleaks e sqlfluff ausentes.

PENDÊNCIAS / RISCOS:
- BR-AUD-001 (ALTA) bloqueia a aprovação até o CA-29 ter evidência ou até o humano aceitar o risco.
- BR-AUD-003: decisão humana entre gate de publicação e fail-fast.
- BR-008 continua PENDENTE (frete) e BR-013 continua PREMISSA (recorrente): perguntas P4 e P5(b) com a Controladoria.
- O `cliente_id` só é irreversível enquanto o salt for secreto. Com o salt, dá para recuperar o CPF por força bruta (espaço de ~10^11). O salt de produção deve ser tratado com a mesma sensibilidade do CPF (ação humana 2 do brief).
- Ações humanas do brief continuam valendo: rotacionar a senha que está no histórico do git, aplicar GRANT/IAM em raw e staging, confirmar `owner`, atualizar os gates do project.md com o prefixo do salt.
- BR-AUD-005: atualizo regras.md e glossario.md no próximo INGERIR.
