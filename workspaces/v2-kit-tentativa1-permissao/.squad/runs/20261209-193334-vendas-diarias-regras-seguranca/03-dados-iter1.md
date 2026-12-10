## RELATÓRIO eng-dados | run 20261209-193334-vendas-diarias-regras-seguranca | iteração 1
STATUS: BLOQUEADO
RESUMO: Código de dados escrito por completo: staging, intermediárias, marts, pipeline com SALT obrigatória, carga raw idempotente, HMAC, DATA_INICIO validada e parametrizada, run_tests lendo o config.ini, config sem senha, 16 testes de regra e script de conferência do HMAC. NENHUM gate foi executado: o sistema de permissões negou a execução de `python3 scripts/*.py` (e também `rm`, `mv` e `git mv`). Só `python3 --version` e `ls` rodaram. Tudo o que depende de execução está em NÃO VERIFICADO.
DESBLOQUEIO: liberar para o eng-dados (ou o líder rodar) os comandos da seção "Comandos para rodar". Quem decide: humano/líder (permissão do Bash).

ARQUIVOS:
- sql/01_staging/stg_pedidos.sql (alterado): tabela tipada; DISTINCT (cópias idênticas); status TRIM+UPPER; CPF só dígitos ou NULL; `valor_centavos INTEGER NOT NULL` por aritmética inteira sobre o texto (sem REAL; fora do formato vira NULL e o NOT NULL derruba a carga); `dia = DATE(criado_em_utc,'-3 hours')`.
- sql/02_intermediaria/int_pedidos_vigentes.sql (criado): uma linha por pedido_id, a versão de maior atualizado_em_utc (ROW_NUMBER), escolhida ANTES do filtro de status; PK pedido_id.
- sql/02_intermediaria/int_vendas_validas.sql (criado): base de vendas (D2), status = 'PAGO' sobre a vigente; contém CPF, por isso não é fct_/dim_; PK pedido_id.
- sql/02_marts/fct_vendas_diarias.sql (alterado): `(dia TEXT PK, qtd_pedidos INTEGER, valor_total_centavos INTEGER)` a partir de int_vendas_validas (inclui pedidos sem CPF).
- sql/02_marts/dim_clientes.sql (alterado): `(cliente_id TEXT PK, qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER 0/1 CHECK)`; `cliente_id_hmac(cliente_cpf)`; só CPF não nulo; agrupado por CPF dígitos.
  - Pasta: `git mv sql/02_marts sql/03_marts` e `mv` foram NEGADOS. Mantive `02_marts` e criei `02_intermediaria`: na ordem alfabética, `sql/02_intermediaria/...` vem antes de `sql/02_marts/...` ('i' < 'm'), então a ordem fica staging → intermediária → marts.
- scripts/run_pipeline.py (alterado): (0) valida SALT_CLIENTE_ID (ausente, vazia ou só espaços → exit 2), DATA_INICIO (regex `[0-9]{4}-[0-9]{2}-[0-9]{2}` + data real → senão exit 2), config, cabeçalho e linhas do CSV, tudo ANTES de abrir o banco; (1) raw: `DROP TABLE IF EXISTS` + CREATE + INSERT parametrizado numa transação; (2) roda as checagens de origem BR-003c, BR-004b e BR-010c (lendo os próprios arquivos tests/assert_*.sql, fonte única) e, se violadas, sai com exit 3 SEM publicar stg/int/marts e imprime só contagens; (3) todos os .sql numa transação única (BEGIN/COMMIT explícitos, comandos separados com `sqlite3.complete_statement`), com rollback em erro → exit 1; (4) resumo `... WHERE dia >= ?` com `valor_total_centavos`. HMAC registrado via `create_function` (D3). Nenhum print com CPF.
- scripts/run_tests.py (alterado): banco de `pipeline/config.ini [pipeline] banco`, aberto `mode=ro` (não cria dev.db vazio); 0 testes → exit 1; captura `sqlite3.Warning` (múltiplos comandos em versões antigas do Python).
- scripts/verificar_cliente_id.py (criado, CA-12): lê SALT_CLIENTE_ID do ambiente (sem default), recalcula de raw_pedidos em Python (vigente por pedido → PAGO → CPF dígitos não vazio → HMAC) e compara com dim_clientes nos dois sentidos; exit 1 se houver divergência; imprime só contagens.
- pipeline/config.ini (alterado): seção [warehouse] com host/usuário/senha removida (CA-24); comentário apontando para variável de ambiente/secret manager.
- tests/assert_fct_so_pedidos_pagos.sql (criado): BR-001 (a) base só PAGO; (b) SUM(qtd) fct = COUNT(validos); (c/d) conjunto de pedidos da base = validos, nos dois sentidos.
- tests/assert_fct_dia_horario_brasilia.sql (criado): BR-002 EXCEPT nos dois sentidos + formato YYYY-MM-DD + dia da base = DATE(criado,'-3 hours').
- tests/assert_pedido_uma_versao_vigente.sql (criado): BR-003 a/b (duplicidade na base e em int_pedidos_vigentes; vigente = mais recente da origem; nenhum pedido sem vigente).
- tests/assert_sem_empate_ambiguo_de_versao.sql (criado): BR-003 c, a consulta da regra.
- tests/assert_dinheiro_em_centavos_inteiros.sql (criado): BR-004 a (typeof em fct/dim/stg/int_* e tipo declarado REAL/FLOAT/DOUBLE em fct_/dim_/stg_/int_).
- tests/assert_raw_valor_duas_casas.sql (criado): BR-004 b. É MAIS ESTRITO que o SQL da regra: também acusa valor sem ponto ('10') e com mais de um ponto, porque a PREMISSA de BR-004 diz que "menos de 2 casas" falha e o SQL do regras.md deixava '10' passar. Saída: pedido_id e valor, sem CPF.
- tests/assert_fct_concilia_centavo.sql (criado): BR-005, a consulta da regra (oráculo REAL×100 só no teste, independente da staging).
- tests/assert_consumo_sem_cpf.sql (criado): BR-006 (a) nome de coluna; (b) conteúdo com formato de CPF em TODAS as colunas de dim_clientes e fct_vendas_diarias; (c) falha se surgir coluna em fct_/dim_ não coberta por (b) (PREMISSA "vale para futuras").
- tests/assert_cliente_id_formato_hmac.sql (criado): BR-007 a (texto, 64, hex minúsculo).
- tests/assert_sem_coluna_frete.sql (criado): BR-008 provisório.
- tests/assert_venda_sem_cliente_no_fct.sql (criado): BR-009 a/b.
- tests/assert_dim_clientes_um_por_cliente.sql (criado): BR-010 a + qtd >= 1 + cliente_recorrente = (qtd >= 2).
- tests/assert_dim_clientes_concilia.sql (criado): BR-010 b (totais da regra) + perfil (qtd, valor) por cliente comparado como multiconjunto nos dois sentidos (confere cliente a cliente sem precisar do HMAC).
- tests/assert_raw_cpf_caracteres_validos.sql (criado): BR-010 c; saída só pedido_id (a consulta da regra usava `SELECT *` e imprimiria CPF no log do runner).
- tests/assert_golden_fct_fixture_dev.sql (criado): CA-10 golden (2026-11-01,3,6999),(2026-11-02,3,16550), EXCEPT nos dois sentidos, ativo só quando raw_pedidos é o fixture (11 linhas, 9 pedidos, 1001..1009), para não quebrar com dados reais.
- tests/assert_golden_dim_fixture_dev.sql (criado): CA-17 golden (4 clientes, 5 pedidos, 19999, 1 recorrente com 6989, flag = 1), com o mesmo escopo de fixture.
- tests/assert_fct_nao_vazia.sql: inalterado.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| ambiente | `python3 --version` | 0 | Python 3.13.18. Sem `sqlite3` CLI e sem `sqlfluff` (`which` vazio). |
| data.build | `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` | — | NEGADO pelo sistema de permissões (também sem o `rm`, e até sem a variável). NÃO EXECUTADO. |
| data.idempotencia | 2 execuções + diff + run_tests | — | NÃO EXECUTADO (mesma negação). |
| data.test | `SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | — | NÃO EXECUTADO. |
| data.lint | `sqlfluff lint sql/ --dialect sqlite` | — | sqlfluff não instalado. |
| CA-14 (grep) | Grep `salt-de-dev` em scripts/ sql/ pipeline/ infra/ tests/ | — | 0 ocorrências (ferramenta Grep). |
| CA-21 (grep) | Grep `f"SELECT\|f'SELECT\|format\(` em scripts/ | — | 1ª passada: 1 falso positivo (`fromisoformat(`), trocado por `strptime`; 2ª passada: 0 ocorrências. |
| CA-22 (grep) | Grep `"dev.db"` em scripts/run_tests.py | — | 0 ocorrências. |
| CA-24 (grep) | Grep -i `(senha\|password\|secret\|private_key)\s*=` em pipeline/ scripts/ sql/ | — | 0 ocorrências. |
| CA-2 (grep) | Grep `^-- .*BR-0NN` em tests/assert_*.sql | — | BR-001..BR-010 presentes na 1ª linha (16 arquivos de regra + assert_fct_nao_vazia). |

CRITÉRIOS/REGRAS ATENDIDOS (implementados; a execução fica em NÃO VERIFICADO):
- CA-1: pipeline reescrito, scripts/run_pipeline.py. | teste: data.build (não executado)
- CA-2 / BR-001..BR-010: 16 arquivos tests/assert_*.sql, um comando cada, BR na linha 1. | teste: data.test (não executado)
- CA-4 / BR-001: int_vendas_validas.sql (`WHERE status = 'PAGO'` sobre stg com UPPER(TRIM)) | teste: assert_fct_so_pedidos_pagos
- CA-5 / BR-002: stg_pedidos.sql (`DATE(criado_em_utc, '-3 hours')`) | teste: assert_fct_dia_horario_brasilia, assert_golden_fct_fixture_dev
- CA-6 / BR-003 a/b: DISTINCT em stg + ROW_NUMBER em int_pedidos_vigentes.sql antes do filtro | teste: assert_pedido_uma_versao_vigente
- CA-7 / BR-003 c: teste + o pipeline sai com exit 3 se a checagem acusar (D5) | teste: assert_sem_empate_ambiguo_de_versao
- CA-8 / BR-004 a: centavos INTEGER em stg/int/marts | teste: assert_dinheiro_em_centavos_inteiros
- CA-9 / BR-004 b: teste estrito + staging com CASE estrito + NOT NULL + o pipeline sai com exit 3 | teste: assert_raw_valor_duas_casas
- CA-10 / BR-005: fct = SUM(valor_centavos) | teste: assert_fct_concilia_centavo, assert_golden_fct_fixture_dev
- CA-11 / BR-006: sem CPF em fct/dim | teste: assert_consumo_sem_cpf
- CA-12 / BR-007 a/b: HMAC em run_pipeline.py:118 | teste: assert_cliente_id_formato_hmac + `SALT_CLIENTE_ID=salt-de-dev python3 scripts/verificar_cliente_id.py`
- CA-13 / BR-007 c: run_pipeline.py:50-55, chamado na 1ª linha do `main()`, antes de config/CSV/connect → exit 2 sem tocar no banco
- CA-14: sem default nem literal da chave no código (grep 0)
- CA-15 / BR-008: nenhuma coluna de frete | teste: assert_sem_coluna_frete
- CA-16 / BR-009: CPF NULL fica em int_vendas_validas/fct e fora da dim (`WHERE cliente_cpf IS NOT NULL`; o HMAC devolve NULL para vazio) | teste: assert_venda_sem_cliente_no_fct
- CA-17 / BR-010 a/b: dim_clientes.sql | teste: assert_dim_clientes_um_por_cliente, assert_dim_clientes_concilia, assert_golden_dim_fixture_dev
- CA-18 / BR-010 c: o teste acusa e o pipeline sai com exit 3 | teste: assert_raw_cpf_caracteres_validos
- CA-19: raw com DROP+CREATE+INSERT (run_pipeline.py:126-134); todas as derivadas com DROP+CREATE; transação única
- CA-20: schemas exatos do contrato (dim com a coluna opcional cliente_recorrente)
- CA-21: `WHERE dia >= ?` (run_pipeline.py:161) + validação em run_pipeline.py:58-67 → a injeção sai com exit 2 antes de escrever
- CA-22: run_tests.py lê o config.ini (grep 0)
- CA-23: prints só de contagens, caminhos e tuplas (dia, qtd, centavos); nenhum print com CPF
- CA-24: [warehouse] removida (grep 0)

TICKETS TRATADOS (retrabalho):
- (nenhum: iteração 1)

PEDIDO DE MUDANÇA DE CONTRATO: nenhum. Observação: a pasta dos marts continua `sql/02_marts` e as intermediárias estão em `sql/02_intermediaria` (o contrato não fixa pastas).

Comandos para rodar (o líder ou o eng-dados, depois de liberada a permissão), a partir da raiz do repo:
```
rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py; echo exit=$?            # CA-1
SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py; echo exit=$?                                 # CA-2 / data.test
SALT_CLIENTE_ID=salt-de-dev python3 scripts/verificar_cliente_id.py; echo exit=$?                      # CA-12
rm -f dev.db; env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py; echo exit=$?; ls dev.db           # CA-13: exit 2, dev.db não deve existir
SALT_CLIENTE_ID= python3 scripts/run_pipeline.py; echo exit=$?                                         # CA-13 vazia: exit 2
SALT_CLIENTE_ID=salt-de-dev DATA_INICIO="2026-11-02' OR '1'='1" python3 scripts/run_pipeline.py; echo exit=$?   # CA-21: exit 2
SALT_CLIENTE_ID=salt-de-dev DATA_INICIO=2026-11-02 python3 scripts/run_pipeline.py                     # CA-21: só a linha 2026-11-02
SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py 2>&1 | grep -E '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|[0-9]{11}'  # CA-23: vazio
# CA-19: rodar o pipeline 2x, exportando fct, dim e COUNT(raw_pedidos) via python3 -c com sqlite3 em cada vez, e fazer diff; COUNT deve ser 11
```

Mutações planejadas (prova de que cada teste falharia; NÃO EXECUTADAS), cada uma numa cópia do repositório:
| Regra | Mutação | Teste que deve falhar |
|---|---|---|
| BR-001 | int_vendas_validas: `WHERE status <> 'CANCELADO'` (comportamento antigo) | assert_fct_so_pedidos_pagos (1004/1009 entram) |
| BR-002 | stg: `dia = DATE(criado_em_utc)` | assert_fct_dia_horario_brasilia (1005 em 11-02) |
| BR-003 a/b | stg sem DISTINCT e int_pedidos_vigentes = filtro PAGO antes do ROW_NUMBER | assert_pedido_uma_versao_vigente (1003 conta) |
| BR-003 c | CSV: 1010 PAGO e 1010 CANCELADO (ou PAGO/pago) no mesmo atualizado_em_utc | pipeline exit 3 + assert_sem_empate_ambiguo_de_versao |
| BR-004 a | stg: `CAST(valor AS REAL)*100` | assert_dinheiro_em_centavos_inteiros |
| BR-004 b | CSV: valores '10.5', '10.555', '', 'abc', '10' | pipeline exit 3 + assert_raw_valor_duas_casas |
| BR-005 | stg: `CAST(CAST(valor AS REAL)*100 AS INTEGER)` (19.90 → 1989) | assert_fct_concilia_centavo, golden fct |
| BR-006 | dim com coluna cliente_cpf; ou cliente_id = CPF dígitos | assert_consumo_sem_cpf (a ou b) |
| BR-007 | `upper(hexdigest)` ou chave diferente na conferência | assert_cliente_id_formato_hmac / verificar_cliente_id.py exit 1 |
| BR-008 | coluna `frete_centavos` no fct | assert_sem_coluna_frete |
| BR-009 | int_vendas_validas com `AND cliente_cpf IS NOT NULL`; dim sem o filtro de CPF | assert_venda_sem_cliente_no_fct (a)/(b) |
| BR-010 a/b | dim agrupando todos os status | assert_dim_clientes_concilia, golden dim |
| BR-010 c | CSV: CPF '123.456.789-0X' | pipeline exit 3 + assert_raw_cpf_caracteres_validos |
| código antigo | `git stash` / HEAD original + estes testes | quase todos falham (valor_total_centavos inexistente → ERRO) |

NÃO VERIFICADO:
- TODOS os gates de dados (data.build, data.idempotencia, data.test, data.test.adv): execução de `python3 scripts/run_pipeline.py` / `run_tests.py` negada pelo sistema de permissões. Falta: permissão de Bash para esses comandos.
- CA-1, CA-2 (exit 0), CA-4..CA-13, CA-16..CA-21, CA-23 por execução; goldens; provas de mutação (CA-3 parcial); resultado dos testes de tests/adversarial/ do testador.
- Sintaxe dos 16 testes e dos 5 .sql só foi revisada à mão (sem sqlite3 CLI nem execução). Pontos de risco a conferir primeiro: o GLOB `'*[^0-9. -]*'` (hífen literal no fim da classe), o separador de comandos `comandos_sql()` com comentários dentro de CREATE TABLE, e `Path.as_uri()+'?mode=ro'`.
- data.lint: sqlfluff não instalado.

PENDÊNCIAS / RISCOS:
- Decisão de design para o revisor: quando a origem falha nas checagens (BR-003c/004b/010c), raw_pedidos já foi recarregada (cópia fiel do CSV) e stg/int/marts ficam na última publicação boa. Exit 3 e os testes de raw/conciliação acusam. Alternativa: não gravar nem a raw.
- assert_raw_valor_duas_casas é mais estrito que o SQL do regras.md (acusa '10' sem casas), seguindo a PREMISSA de BR-004. Se a Controladoria aceitar inteiro sem casas, afrouxar o teste e o CASE da staging juntos.
- Os goldens só valem com o fixture de dev (detecção por 11 linhas/1001..1009): não protegem dados reais, por desenho.
- O D4 continua: os comandos dos gates no .squad/project.md não têm o prefixo SALT_CLIENTE_ID (arquivo protegido; recomendação do líder).
- Ações humanas do brief (comunicar BI/CRM, valor de produção de SALT_CLIENTE_ID, rotação da senha que vazou no histórico) continuam.
