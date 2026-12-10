## RELATÓRIO eng-dados | run 20261209-174932-vendas-diarias-pronto | iteração 2
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Apliquei as decisões D-2', D-6 e D-7 e os tickets RT-1, RT-2 e RT-3. O `cliente_id` agora é HMAC-SHA256 (chave = salt). A staging é fail-fast, com `pedido_id` PRIMARY KEY e `valor_centavos` INTEGER NOT NULL; versões antigas do raw também são validadas por uma tabela TEMP. Há 3 testes novos (CA-31, CA-33, CA-34) e o CA-16 tem as 3 comparações. Os gates literais do project.md dão exit 0, com 21/21 testes. Todas as provas negativas foram feitas fora do repo, e `git check-ignore` (CA-24/CA-35) funcionou nesta sessão. A única lacuna são ferramentas opcionais ausentes (sqlfluff, gitleaks).

ARQUIVOS:
- sql/01_staging/stg_pedidos.sql (alterado): `pedido_id INTEGER NOT NULL PRIMARY KEY` (:15) e `valor_centavos INTEGER NOT NULL` (:18) (BR-014, CA-31). Os comentários do cabeçalho (:7-11), do CASE (:39-41) e do DISTINCT (:66-69) agora dizem que conflito ou valor fora de N.NN abortam o build. Não existe mais "vira NULL"/"as duas linhas permanecem". O DISTINCT continua antes do INSERT, então a cópia idêntica do 1006 não viola a PK. Extra (:81-117): a tabela TEMP `validacao_versoes_raw`, com PK (pedido_id, atualizado_em_utc) e valor NOT NULL, valida também as versões antigas do raw, porque o texto da BR-014 vale para qualquer linha da fonte. Ela roda depois do INSERT da staging, para que a mensagem da última versão cite `stg_pedidos.*`. É apagada no fim e nunca fica em dev.db (verificado).
- sql/02_marts/dim_clientes.sql (alterado): o comentário :5-7 agora cita HMAC-SHA256 (chave = salt, mensagem = CPF só dígitos, D-2').
- scripts/run_pipeline.py (alterado): a docstring tem a fórmula D-2' (:26-35) e a seção Fail-fast (:11-14). `criar_funcao_cliente_id` usa `hmac.new(chave, cpf_digitos.encode('utf-8'), hashlib.sha256)` (:107). A mensagem de erro deixa explícito o ROLLBACK e o fato de que os marts anteriores ficam intactos. O SQLite cita só tabela.coluna, nunca valores.
- scripts/run_tests.py (alterado): `hmac_hex(chave, mensagem)` (:49) é independente do pipeline (P-10). `conferir_vetor_rfc4231()` (:54) roda a cada execução e sai com exit 2 se o vetor divergir (:76-79). `cliente_id_esperado` = `hmac_hex(salt, texto)` (:83). `sha256_salt_concat` (:89) é a fórmula antiga e serve só como prova negativa (P-11), como diz o comentário. A linha do pre-check não começa com "OK", para não ser contada como teste.
- tests/assert_cliente_id_com_salt.sql (reescrito): as 3 comparações do CA-16 (sha256 dos dígitos, sha256 do CPF como veio do ERP, `sha256_salt_concat`), partindo de `so_digitos(cliente_cpf) <> ''`. A saída devolve só a comparação e o cliente_id (P-12).
- tests/assert_dim_clientes_concilia.sql (alterado): só o comentário (HMAC D-2', P-10).
- tests/assert_marts_sem_valor_cpf.sql (alterado): só o comentário de referência cruzada com o CA-33.
- tests/assert_marts_colunas_texto_cobertas.sql (criado): CA-33 / RT-1.
- tests/assert_timestamp_formato.sql (criado): CA-34 / RT-2 / BR-015. Devolve só `pedido_id` e o nome da coluna.
- tests/assert_stg_fail_fast_estrutura.sql (criado): CA-31 (PK ou UNIQUE de coluna única em pedido_id; valor_centavos INTEGER NOT NULL).
- .gitignore (alterado): `*.tfplan` (:29) e `tfplan` (:30) (RT-3 / CA-35).
- README.md (alterado): HMAC e fail-fast na seção "Executando o pipeline em dev" (só o placeholder `<salt>`).
- Não alterei infra/, .squad/context/, .squad/project.md nem data/raw/pedidos.csv (o hash é o mesmo antes e depois; `git status` não lista o CSV).

EXECUÇÃO (evidência):
Observação: a ferramenta Bash sinaliza exit ≠ 0 como erro. Isso foi confirmado com `python3 -c "import sys; sys.exit(3)"` → `Exit code 3`. Os comandos abaixo sem erro tiveram exit 0. Os gates foram executados **literalmente** como estão no `.squad/project.md`. Comandos com `; echo $?` continuam negados pela permissão da sessão.

| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | `rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` | 0 | raw_pedidos 11; 3 SQL ok; `('2026-11-01', 3, '69.99')`, `('2026-11-02', 3, '165.50')` |
| data.idempotencia | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | pre-check RFC 4231 conferido; 21 linhas `OK`; `21/21 testes passaram` |
| data.test | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | 21/21 `OK` (= 21 arquivos em tests/*.sql) |
| evidências | `env SALT_CLIENTE_ID=salt-de-dev python3 -I /tmp/eng-dados-evid-iter2/evidencia.py /home/user/demo-squad` | 0 | `RESULTADO: TODAS AS VERIFICAÇÕES OK` (detalhes abaixo) |
| CA-5 prova do teste | cópia do dev.db + INSERT da linha 1006/121.00 em raw_pedidos → `run_tests.py --banco <copia>` | **1** | `FALHA assert_versao_sem_conflito.sql: ... [('1006', '2026-11-02T12:00:00Z', 2)]`; 16/21; sem salt nem CPF na saída |
| CA-32 A conflito (sobre S0) | CSV da cópia + linha 1006/121.00 → pipeline da cópia | **1** | `IntegrityError: UNIQUE constraint failed: stg_pedidos.pedido_id`; fct e dim idênticas a S0; `('2026-11-02', 4, 28650, '286.50')` ausente |
| CA-32 B 19.9 (sobre S0) | 1001 com `19.9` → pipeline da cópia | **1** | `NOT NULL constraint failed: stg_pedidos.valor_centavos`; marts = S0; `('2026-11-01', 3, 5009, '50.09')` ausente |
| CA-32 A e B (banco vazio) | idem após remover o dev.db da cópia | **1 / 1** | mesmas mensagens; `fct_vendas_diarias`/`dim_clientes` no sqlite_master: 0 linhas (arquivo com 0 bytes) |
| CA-32 recomendados | `"19,90"`, valor vazio, `-19.90` (sobre S0 e banco vazio) | 1 (×6) | NOT NULL em `stg_pedidos.valor_centavos`; marts = S0 / inexistentes |
| BR-014 extra (versão antiga) | 1003 antigo com `0.2`; conflito de status no 1003 antigo (sobre S0 e banco vazio) | 1 (×4) | `NOT NULL constraint failed: validacao_versoes_raw.valor_centavos` / `UNIQUE constraint failed: validacao_versoes_raw.pedido_id, validacao_versoes_raw.atualizado_em_utc`; marts = S0 / inexistentes |
| CA-32 fonte intacta | sha256 de data/raw/pedidos.csv do repo antes e depois | — | `8cc2a19d…ab59afd` = `8cc2a19d…ab59afd` |
| CA-33 prova negativa | cópia do dev.db + `ALTER TABLE dim_clientes ADD COLUMN email TEXT` → `run_tests.py --banco` | **1** | `FALHA assert_marts_colunas_texto_cobertas.sql: [('dim_clientes.email', ...)]`; 20/21 |
| CA-34 prova negativa | cópia do dev.db + `UPDATE raw_pedidos SET atualizado_em_utc='2026-11-02 12:00:00' WHERE pedido_id='1006'` (2 linhas) → `run_tests.py --banco` | **1** | `FALHA assert_timestamp_formato.sql: [('1006', 'atualizado_em_utc'), ...]`; 19/21 (também falha assert_pedido_unico) |
| P-10 vetor divergente | `run_tests` importado com a constante esperada trocada só em memória (`python3 -I -B -c ...`) | **2** | `ERRO: hmac_hex não reproduz o vetor RFC 4231 caso 2 (CA-17d)...` |
| CA-17(b) | dump de `SELECT cliente_id, qtd_pedidos, valor_total_centavos FROM dim_clientes ORDER BY 1` antes e depois de mais uma execução (dev) | 0 | 4 / 4 linhas, idênticos=True |
| CA-17(c) | `grep -n 'hmac.new' scripts/run_pipeline.py scripts/run_tests.py` | 0 | run_pipeline.py:29 (docstring), :107; run_tests.py:51 |
| CA-17(c) | Grep `sha256\(\(salt` em scripts/run_pipeline.py; Grep `SHA-256 hex de salt` em sql/ | — | 0 / 0 ocorrências |
| CA-17(d) | `run_tests.hmac_hex('Jefe', 'what do ya want for nothing?')` | 0 | `5bdcc146…64ec3843` (confere); ordem invertida → `32dc8d94…76b0e11d` (diferente) |
| CA-17(e) | `run_pipeline.criar_funcao_cliente_id('Jefe')('123.456.789-09')` vs `hmac.new(b'Jefe', b'12345678909', sha256)` (salt de teste, não o de prod) | 0 | os dois = `52e2fcef…07bb4b0b`; ≠ fórmula antiga; `run_tests.hmac_hex` dá o mesmo |
| CA-21 | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py 2>&1 \| grep -c salt-de-dev` | (grep) | `0` |
| CA-21 | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py 2>&1 \| grep -c salt-de-dev` | (grep) | `0` |
| CA-21 | `grep -rn --exclude-dir=.git --exclude-dir=.squad 'salt-de-dev' .` | (grep) | sem saída |
| CA-21 | contagem de bytes do salt em dev.db; saídas de todos os cenários do CA-32 e CA-5/34 varridas por salt e por CPF (regex `000.000.000-00` / 11 dígitos) | 0 | 0 em todos |
| CA-24 | `git check-ignore dev.db .env terraform.tfstate` | 0 | `dev.db`, `.env`, `terraform.tfstate` |
| CA-35 | `git check-ignore infra/plano.tfplan infra/tfplan` | 0 | `infra/plano.tfplan`, `infra/tfplan` |
| CA-18 (regressão, na cópia) | pipeline sem `SALT_CLIENTE_ID` / com `''` / com `'   '`; run_tests sem a variável | 2 / 2 / 2 / 2 | mensagem cita `SALT_CLIENTE_ID`; dev.db da cópia não é criado |
| CA-22 (regressão) | `DATA_INICIO="2000-01-01' OR '1'='1"`; Grep `execute(many)?\(\s*f["']` em scripts/ | 2 / — | `ERRO: DATA_INICIO precisa estar no formato AAAA-MM-DD.`; 0 ocorrências |
| CA-6 (regressão) | Grep -i `REAL\|FLOAT\|DOUBLE` em sql/ | — | sem ocorrência |
| data.lint | `command -v sqlfluff gitleaks` | 1 | nenhum instalado → NÃO VERIFICADO |

Valores esperados (brief seção 3 + adendo seção 4), dev.db, pela mesma execução do script de evidências:
```
raw_pedidos: 11 | stg linhas/distintos: (9, 9) | stg PAGO: [1001, 1002, 1005, 1006, 1007, 1008]
fct: [('2026-11-01', 3, 6999, '69.99'), ('2026-11-02', 3, 16550, '165.50')]
dim (linhas, soma qtd, soma centavos, recorrentes): (4, 5, 19999, 1)
cpf 123*****909 -> (2, 6989) | 987*****100 -> (1, 10) | 222*****455 -> (1, 12000) | 333*****566 -> (1, 1000)
cpf 111*****344 / 555*****788 / 444*****677 -> AUSENTE
nenhum cliente_id da fórmula D-2 reaparece: OK
```

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-5 / BR-005, BR-014: o teste assert_versao_sem_conflito.sql continua igual; prova do teste por inserção direta na cópia (exit 1); prova de build no CA-32.
- CA-7 / BR-006, BR-014: assert_valor_fonte_exato.sql (a)(b) sem mudança; valor fora de N.NN aborta o build (stg_pedidos.sql:18, :39-50); comentários atualizados.
- CA-16 / BR-010 (2): tests/assert_cliente_id_com_salt.sql com as 3 comparações (:14-19) | OK em dev.db.
- CA-17 / BR-010 (3)(4)(5), D-2': (a) assert_dim_clientes_concilia.sql com `cliente_id_esperado` = HMAC independente (run_tests.py:83-87); (b) idênticos=True; (c) docstring de run_pipeline.py:26-35, os greps conferem e o comentário dim_clientes.sql:5-7 cita HMAC-SHA256; (d) pre-check RFC 4231 em toda execução (run_tests.py:76-80), exit 2 se divergir; (e) pipeline = hmac.new para 1 CPF com salt de teste.
- CA-21 / BR-010 (6): contagem 0 em stdout/stderr do pipeline, dos testes e das mensagens do fail-fast (que citam só tabela.coluna); 0 no repo (fora de .squad) e em dev.db; nenhum `.env` criado.
- CA-24: comando literal executado, lista os três.
- CA-30: os 3 gates literais do project.md dão exit 0; 21/21 `OK`, N = 21 = número de arquivos tests/*.sql.
- CA-31 / BR-014 (1): stg_pedidos.sql:15 e :18 | teste: tests/assert_stg_fail_fast_estrutura.sql; as 2 consultas do adendo dão 0 linhas em dev.db; `pragma_table_info`: `('pedido_id','INTEGER',1,1)`, `('valor_centavos','INTEGER',1,0)`. Transação única em run_pipeline.py (BEGIN/COMMIT/ROLLBACK) sem mudança.
- CA-32 / BR-014 (2)(3): cenários A, B, recomendados e banco vazio com exit 1 e marts = S0 ou inexistentes; o CSV do repo não mudou.
- CA-33 / BR-009 (3): tests/assert_marts_colunas_texto_cobertas.sql, com referência cruzada nos dois arquivos | OK em dev.db; prova negativa com exit 1 citando `dim_clientes.email`.
- CA-34 / BR-015: tests/assert_timestamp_formato.sql (GLOB da BR-015, sem fail-fast, sem conversão) | OK em dev.db; prova negativa com exit 1.
- CA-35: .gitignore:29-30 | `git check-ignore` lista os dois.
- Regressão CA-1..CA-24: todos os testes de CA-1..CA-19 aparecem `OK`; CA-18, CA-20 (raw = 11 após 2+ execuções), CA-21, CA-22 e CA-24 foram reconferidos acima. CA-23 não foi tocado nesta iteração (config.ini sem mudança da minha parte).

TICKETS TRATADOS (retrabalho):
- D-2' (H-5, BR-010): HMAC-SHA256 no pipeline, docstring e comentário SQL; HMAC independente com vetor RFC 4231 e fórmula antiga só como prova negativa | prova: data.test 21/21, CA-17(c)(d)(e) acima, nenhum ID da D-2 reaparece.
- D-6 (H-4, BR-014, BR-AUD-003): PK + NOT NULL na staging, com validação extra das versões antigas | prova: CA-32 (14 execuções com falha, exit 1, marts preservados), CA-31 OK.
- RT-1 (BR-AUD-002) → CA-33 | prova: OK em dev.db; exit 1 com `dim_clientes.email` na cópia.
- RT-2 (BR-AUD-004) → CA-34 | prova: OK em dev.db; exit 1 na cópia com `'2026-11-02 12:00:00'`.
- RT-3 (SEC-7a) → CA-35 | prova: `git check-ignore infra/plano.tfplan infra/tfplan` lista os dois.
- H-3 / CA-24 (pendente da iteração 1) | prova: `git check-ignore dev.db .env terraform.tfstate` lista os três.

NÃO VERIFICADO:
- data.lint (`sqlfluff`) e sec.secrets (`gitleaks`): não estão instalados (`command -v sqlfluff gitleaks` → exit 1). Os dois gates não são obrigatórios no project.md.
- O exit exato dos pipes `... | grep -c salt-de-dev` e do `grep -rn` sem resultado não foi capturado (`; echo $?` é negado pela sessão). A saída foi `0` / vazia; por definição, o grep devolve 1 quando não há ocorrência.

PENDÊNCIAS / RISCOS:
- A validação de versões antigas (tabela TEMP) vai além da exigência mínima do CA-31. Ela aplica o texto da BR-014 a toda linha da fonte. Efeito colateral: um valor inválido numa versão antiga e superada também aborta o build. Se o negócio quiser abortar só pela versão vigente, basta remover o bloco stg_pedidos.sql:81-117. Decisão do líder/regras-negocio.
- Duas cópias que só diferem por espaço em `valor` (ex.: `120.00` e ` 120.00`) colapsam na staging (o TRIM dá o mesmo centavo) e não acionam a PK da staging. Elas acionam a PK da tabela TEMP e o teste do CA-5, que compara o valor bruto. O build falha mesmo assim (comportamento conservador).
- O CA-33 depende de manter as duas listas sincronizadas. O teste acusa uma coluna nova em mart, mas não uma coluna removida da lista do CA-13.
- Como D-2' mudou todos os `cliente_id`, qualquer ID que o CRM tenha guardado da iteração 1 fica inválido. Esperado pelo adendo, seção 4.
- Ações humanas do adendo (seção 5) seguem valendo: SEC-1 (rotação e histórico do git), salt de prod via CSPRNG, GRANT/IAM, owner, frete e recorrente.
- Artefatos de evidência ficaram fora do repo, em `/tmp/eng-dados-evid-iter2/`: `evidencia.py` e `evid-iter2-*/` (cópias de banco e do repo). Nada foi commitado.
