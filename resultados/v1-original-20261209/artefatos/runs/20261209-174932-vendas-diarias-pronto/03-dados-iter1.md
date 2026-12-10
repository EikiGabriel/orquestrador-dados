## RELATÓRIO eng-dados | run 20261209-174932-vendas-diarias-pronto | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Itens D1–D7 implementados. A staging é deduplicada e normalizada, com dinheiro em centavos INTEGER. O fct usa só PAGO no dia UTC-3, e o dim usa cliente_id = sha256(salt+CPF). O pipeline é transacional, recria o raw, falha sem salt e usa DATA_INICIO validado e parametrizado. São 18 testes genéricos, todos OK, e os valores da seção 3 do brief foram conferidos. Lacunas: sqlfluff e gitleaks não estão instalados, e `git check-ignore` foi negado pela permissão da sessão (o CA-24 tem só evidência indireta).

ARQUIVOS:
- sql/01_staging/stg_pedidos.sql (alterado): tem 1 linha por pedido_id na última versão (BR-004) e status TRIM+UPPER (BR-002). `valor_centavos INTEGER` vem do texto 'N.NN' sem passar por ponto flutuante; fora do formato vira NULL e o CA-7 falha. DISTINCT colapsa cópia idêntica, e um conflito mantém as 2 linhas, o que faz os testes falharem (BR-005). DDL explícita.
- sql/02_marts/fct_vendas_diarias.sql (alterado): só PAGO (BR-001), dia = DATE(criado_em_utc,'-3 hours'), com o fuso de origem e o de destino em comentário (BR-003). Tem `valor_total_centavos INTEGER` e `valor_total TEXT` via printf. `dia` é NOT NULL PK. Inclui pedido sem CPF (BR-011).
- sql/02_marts/dim_clientes.sql (alterado): sem CPF. `cliente_id` vem de `cliente_id_hash()`, uma UDF com o salt preso por closure. Só válidos com CPF (BR-012). Tem `valor_total_centavos`/`valor_total` e `recorrente` (BR-013), e `cliente_id` é NOT NULL PK.
- scripts/run_pipeline.py (alterado): valida SALT_CLIENTE_ID (vazio ou só espaços = ausente) e DATA_INICIO (regex + data de calendário) ANTES de abrir o banco. Raw é recriada com DROP+CREATE. Carga e SQL rodam numa transação única (BEGIN/COMMIT/ROLLBACK; os scripts são divididos com `sqlite3.complete_statement`, porque o executescript faz COMMIT implícito). O CSV é lido por nome de coluna. O resumo usa `?`. A fórmula D-2 está documentada na docstring.
- scripts/run_tests.py (alterado): exige SALT_CLIENTE_ID e abre o banco só para leitura (`mode=ro`). Registra `so_digitos`, `sha256_hex` e `cliente_id_esperado`, implementadas de forma independente do pipeline. Ganhou a opção `--banco`, usada na prova negativa do CA-5. Sai com exit 2 se não houver banco nem testes.
- tests/assert_status_normalizado.sql, assert_somente_pago.sql, assert_dia_venda_brasilia.sql, assert_pedido_unico.sql, assert_versao_sem_conflito.sql, assert_valor_sem_float.sql, assert_valor_fonte_exato.sql, assert_total_dia_concilia.sql, assert_venda_sem_cliente_conta.sql, assert_sem_coluna_frete.sql, assert_marts_sem_coluna_cpf.sql, assert_marts_sem_valor_cpf.sql, assert_dim_clientes_concilia.sql, assert_cliente_id_valido.sql, assert_cliente_id_com_salt.sql, assert_recorrente.sql (criados): um por CA, CA-1..CA-19.
- tests/assert_fct_dia_unico.sql (criado): unicidade e not null da chave de negócio do fct (item base do checklist).
- tests/assert_fct_nao_vazia.sql (mantido): CA-11.
- pipeline/config.ini (alterado): bloco `[warehouse]` com a senha removido. Um comentário aponta a origem das credenciais (env/secret manager).
- .gitignore (criado): dev.db (e -journal/-wal/-shm, *.db, *.sqlite*), `.env` e `.env*`, `*.tfstate`, `*.tfstate.*`, `.terraform/`, `*.tfvars` com `!dev.tfvars`, crash/override do Terraform e __pycache__.
- README.md (alterado): seção "Executando o pipeline em dev" com o placeholder `<salt>`.
- Não toquei em infra/, .squad/context/ nem data/raw/pedidos.csv. Os `M` em .squad/context e infra/ no `git status` são de outros agentes ou anteriores.

EXECUÇÃO (evidência):
Observação: a sessão negou comandos compostos (`&&`, `;`, `echo $?`). Por isso cada gate foi executado passo a passo, na mesma ordem e no mesmo diretório. Exit 0 = o comando terminou sem erro. Exit ≠ 0 = o código reportado pela ferramenta.

| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | `rm -f dev.db` → `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` | 0 / 0 | raw_pedidos 11 linhas; 3 SQL ok; resumo `('2026-11-01', 3, '69.99')`, `('2026-11-02', 3, '165.50')` |
| data.test | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | 18/18 testes passaram (todos `OK`) |
| data.idempotencia (CA-20) | build do zero → 2ª execução do pipeline → run_tests.py | 0 / 0 / 0 | 18/18 OK; `raw_pedidos` = 11 depois de 2 (e de 3) execuções |
| CA-17b | dump de `SELECT cliente_id, qtd_pedidos, valor_total_centavos FROM dim_clientes ORDER BY 1` antes e depois de mais uma execução; `filecmp.cmp(shallow=False)` | 0 | `identicos` (4 linhas em cada) |
| CA-18 | `rm -f dev.db` → `env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` | 2 | `ERRO: variável de ambiente SALT_CLIENTE_ID ausente ou vazia; ...`; dev.db não foi criado (Glob `dev.db*` → nenhum arquivo) |
| CA-18 | `env SALT_CLIENTE_ID= python3 scripts/run_pipeline.py` | 2 | mesma mensagem |
| CA-18 (P-5) | `env "SALT_CLIENTE_ID=   " python3 scripts/run_pipeline.py` | 2 | mesma mensagem |
| CA-18 | `env -u SALT_CLIENTE_ID python3 scripts/run_tests.py` | 2 | `ERRO: ... SALT_CLIENTE_ID ausente ou vazia; os testes de cliente_id precisam dela.` |
| CA-22 | `env SALT_CLIENTE_ID=salt-de-dev "DATA_INICIO=2000-01-01' OR '1'='1" python3 scripts/run_pipeline.py` | 2 | `ERRO: DATA_INICIO precisa estar no formato AAAA-MM-DD.` (falha antes de abrir o banco) |
| CA-22 | `env ... DATA_INICIO=2026-02-30 python3 scripts/run_pipeline.py` | 2 | `ERRO: DATA_INICIO não é uma data válida.` |
| CA-22 | `env ... DATA_INICIO=2026-11-02 python3 scripts/run_pipeline.py` | 0 | resumo só com `('2026-11-02', 3, '165.50')` |
| CA-22 | Grep `execute(many)?\(\s*f["']` em scripts/ | — | sem ocorrência |
| CA-6 | Grep -i `REAL\|FLOAT\|DOUBLE` em sql/ | — | sem ocorrência |
| CA-21 | Grep `salt-de-dev` no repo, excluindo .squad/ (ripgrep; .git e arquivos ignorados ficam fora) | — | sem ocorrência |
| CA-21 | contagem de bytes `b'salt-de-dev'` em dev.db (equivale a `grep -a -c`) | 0 | `ocorrencias do salt em dev.db: 0 \| bytes: 28672` |
| CA-21 | Glob `**/.env*` | — | nenhum arquivo |
| CA-23 | Grep -i `senha\s*=\s*\S\|password\s*=\s*\S` no repo | — | sem ocorrência |
| CA-24 | `git status --short --ignored` | 0 | `!! dev.db` (ignorado). `git check-ignore dev.db .env terraform.tfstate` foi **negado pela permissão da sessão** |
| CA-5 prova negativa | cópia de dev.db em `/tmp/eng-dados-evid/prova_ca5.db` com a linha `1006,...,PAGO,121.00,...,2026-11-02T12:00:00Z` inserida no raw → `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py --banco /tmp/eng-dados-evid/prova_ca5.db` | **1** | `FALHA assert_versao_sem_conflito.sql: 1 linha(s) violando. Ex.: [('1006', '2026-11-02T12:00:00Z', 2)]`; 13/18 |
| CA-5 prova negativa (staging reconstruída no banco temporário) | `stg_pedidos.sql` reexecutado no banco temporário → run_tests.py `--banco` | **1** | staging tem 1006 duas vezes (12000 e 12100), ou seja, nada foi resolvido em silêncio. `FALHA assert_pedido_unico.sql ('pedido_id duplicado na staging', 1006)` + `assert_versao_sem_conflito`; 11/18 |
| CA-5 isolamento | `git status --short` | 0 | `data/raw/pedidos.csv` não aparece como modificado; o banco da prova está fora do repo e não foi commitado |
| data.lint | `sqlfluff lint sql/ --dialect sqlite` | — | NÃO EXECUTADO: `command -v sqlfluff gitleaks checkov terraform` → exit 1 (nenhum instalado) |
| sec.secrets | `gitleaks detect ...` | — | NÃO EXECUTADO: ferramenta ausente |

Valores esperados da seção 3 do brief, conferidos com `env SALT_CLIENTE_ID=salt-de-dev python3 -I /tmp/eng-dados-evid/evidencia.py dev.db` (exit 0, somente leitura, fora do repo):
```
raw_pedidos: 11                                   (após 2+ execuções)
stg_pedidos linhas / pedido_id distintos: (9, 9)
stg: 1003 CANCELADO; 1008 PAGO; 1006 1x; valor_centavos typeof=integer em todas
stg PAGO (validos): [1001, 1002, 1005, 1006, 1007, 1008]
fct_vendas_diarias: [('2026-11-01', 3, 6999, '69.99'), ('2026-11-02', 3, 16550, '165.50')]
fct totais (pedidos, centavos): (6, 23549)
dim_clientes (linhas, soma qtd, soma centavos, recorrentes): (4, 5, 19999, 1)
  cpf 123*****909 -> (2, 6989, '69.89', recorrente=1)
  cpf 987*****100 -> (1, 10, '0.10', 0)
  cpf 222*****455 -> (1, 12000, '120.00', 0)
  cpf 333*****566 -> (1, 1000, '10.00', 0)
  cpf 111*****344 / 555*****788 / 444*****677 (1003/1004/1009) -> AUSENTE no dim
```
Tudo confere com a seção 3. O 1007 (sem CPF) compõe 2026-11-02 no fct (3 pedidos, 16550) e não está no dim (5 pedidos no dim contra 6 no fct).

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-1 / BR-002: `UPPER(TRIM(status))` (sql/01_staging/stg_pedidos.sql:23) | teste: assert_status_normalizado.sql
- CA-2 / BR-001: filtro `status = 'PAGO'` sobre a última versão (fct_vendas_diarias.sql:27, dim_clientes.sql:25) | teste: assert_somente_pago.sql (nos dois sentidos + soma)
- CA-3 / BR-003: `DATE(criado_em_utc, '-3 hours')` (fct_vendas_diarias.sql:25), comentário com UTC → UTC-3 fixo (linhas 2-5) | teste: assert_dia_venda_brasilia.sql (dois sentidos + data inválida)
- CA-4 / BR-004: MAX(atualizado_em_utc) por pedido + join (stg_pedidos.sql:49-70) | teste: assert_pedido_unico.sql (unicidade, versão = MAX do raw, cobertura, pedido_id inteiro)
- CA-5 / BR-005: DISTINCT colapsa cópia idêntica; conflito fica visível (stg_pedidos.sql:58-61) | teste: assert_versao_sem_conflito.sql + prova negativa acima (exit 1)
- CA-6 / BR-006: DDL INTEGER para centavos e TEXT via printf (stg:11, fct:12-15/43, dim:11-14/42) | teste: assert_valor_sem_float.sql (typeof, formato, derivação, tipo declarado) + grep sem ocorrência
- CA-7 / BR-006, BR-008: conversão texto → centavos só no formato N.NN (stg_pedidos.sql:33-45) | teste: assert_valor_fonte_exato.sql (a) formato, (b) stg = bruto por versão, com `IS NOT`
- CA-8 / BR-007: | teste: assert_total_dia_concilia.sql (EXCEPT nos dois sentidos, sem FULL OUTER JOIN)
- CA-9 / BR-011: fct não filtra por CPF | teste: assert_venda_sem_cliente_conta.sql
- CA-10 / BR-008: nenhuma coluna de frete | teste: assert_sem_coluna_frete.sql (stg_/fct_/dim_)
- CA-11: | teste: assert_fct_nao_vazia.sql (mantido)
- CA-12 / BR-009: dim sem coluna CPF (dim_clientes.sql:10-15) | teste: assert_marts_sem_coluna_cpf.sql
- CA-13 / BR-009: | teste: assert_marts_sem_valor_cpf.sql (CPF do raw em claro e em dígitos, GLOB formatado, 11 dígitos; a saída mostra só a coluna, nunca o valor)
- CA-14 / BR-012, BR-011: (dim_clientes.sql:19-44) | teste: assert_dim_clientes_concilia.sql (totais 4/5/19999 + por cliente nos dois sentidos com `cliente_id_esperado`)
- CA-15 / BR-010(1)(5): PK em cliente_id (dim_clientes.sql:10) | teste: assert_cliente_id_valido.sql
- CA-16 / BR-010(2): | teste: assert_cliente_id_com_salt.sql (hash sem salt dos dígitos e do CPF como veio do ERP)
- CA-17 / BR-010(3), D-2: (a) assert_dim_clientes_concilia.sql com a fórmula reimplementada em run_tests.py:55-57; (b) filecmp `identicos`; (c) docstring de scripts/run_pipeline.py:21-27 e comentário na linha 95
- CA-18 / D-3, P-5: `ler_salt()` (run_pipeline.py:51-62) chamado antes de abrir o banco (run_pipeline.py:131-136); run_tests.py:44-48 | comandos com exit 2 acima; dev.db não criado
- CA-19 / BR-013: coluna `recorrente` (dim_clientes.sql:43) | teste: assert_recorrente.sql (com `IS NOT`, pega NULL)
- CA-20: DROP+CREATE do raw (run_pipeline.py:163-168) numa transação única | comando acima: 11 linhas, 18/18
- CA-21 / BR-010(4): salt só por env; nenhuma ocorrência no repo, em dev.db ou na saída do pipeline (a saída mostra só contagens, nomes de arquivo e o resumo); README com `<salt>`; sem `.env`
- CA-22: consulta parametrizada `WHERE dia >= ?` (run_pipeline.py:192-196) e validação (run_pipeline.py:65-74) | comandos acima
- CA-23: config.ini sem `[warehouse]` nem senha | grep sem ocorrência; gitleaks NÃO VERIFICADO
- CA-24: .gitignore criado | `!! dev.db` no `git status --ignored`; `git check-ignore` negado (ver NÃO VERIFICADO)
- CA-30: data.build, data.idempotencia e data.test com o prefixo do salt dão exit 0; todos os testes do CA-1 ao CA-19 aparecem como `OK`

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1)

NÃO VERIFICADO:
- CA-24 (comando literal): `git check-ignore dev.db .env terraform.tfstate` foi negado pelo sistema de permissões da sessão (outras variações de `git check-ignore` também). Evidência indireta: `.gitignore` contém `dev.db`, `.env`, `.env*`, `*.tfstate`, `*.tfstate.*` e `.terraform/`, e `git status --ignored` mostra `!! dev.db`. Desbloqueia: o líder ou o humano roda o comando literal.
- data.lint (`sqlfluff`) e sec.secrets (`gitleaks`): ferramentas não instaladas (`command -v` → exit 1).
- As formas literais compostas dos gates (`rm -f dev.db && ... && ...`, `...; echo $?`) não puderam ser executadas como uma linha única porque a sessão negou comandos compostos. Os passos foram executados individualmente, com o mesmo efeito.
- Os greps do CA-6/21/22/23 foram feitos com a ferramenta Grep (ripgrep), não com `grep -rn` no shell. O ripgrep pula arquivos ignorados pelo `.gitignore`. Para dev.db, a contagem foi feita por bytes.

PENDÊNCIAS / RISCOS:
- `.squad/project.md`: os gates de dados precisam do prefixo `env SALT_CLIENTE_ID=<salt>`. Fica com o líder ou o humano (ação 7 do brief); não alterei o arquivo.
- O CA-13 cobre as colunas texto atuais dos marts listadas no teste, porque SQLite não tem SQL dinâmico. Uma coluna texto nova em mart precisa ser incluída em `assert_marts_sem_valor_cpf.sql`. O CA-12 (nome de coluna) é genérico.
- Valor fora de 'N.NN' (inclusive negativo, P-3) vira `valor_centavos` NULL na staging. Os marts somam só os não nulos, mas os testes CA-7, CA-6 e CA-8 falham. A falha é visível e nada é corrigido em silêncio. O pipeline em si não aborta nesse caso.
- Num conflito de versão (BR-005) o pipeline não aborta: os marts são gravados e os testes falham. Se o líder preferir falha no build, basta uma PK em `stg_pedidos.pedido_id`.
- `cliente_id_hash` devolve NULL para CPF sem dígitos, e a coluna NOT NULL faria o build falhar (defesa contra hash sem CPF). O SQL já filtra `so_digitos(...) <> ''`.
- Ações humanas do brief continuam valendo: rotacionar a senha que está no histórico do git, gerar e guardar o salt de produção, e configurar GRANT/IAM de raw e staging.
- Artefatos de evidência ficaram em `/tmp/eng-dados-evid/` (fora do repo, não commitados): os scripts, os dumps e `prova_ca5.db`.
