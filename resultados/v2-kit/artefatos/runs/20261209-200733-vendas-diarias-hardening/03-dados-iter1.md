## RELATÓRIO eng-dados | run 20261209-200733-vendas-diarias-hardening | iteração 1
STATUS: CONCLUIDO
RESUMO: Itens D1–D7 entregues conforme o Contrato. Staging normalizada e deduplicada; fct só PAGO, em UTC-3, em centavos INTEGER e com valor_total TEXT exato; dim com cliente_id HMAC e sem CPF. Pipeline valida tudo antes de tocar no banco, faz build atômico (arquivo temporário + os.replace) e aborta em valor inválido e em empate conflitante. 16 testes novos em tests/ (um por regra). Gates data.build, data.idempotencia, data.test e data.test.adv com exit 0 (28/28). Mutações provam que os testes de BR-001/002/003/004/005/006/008/009/010/011/012 falham quando a regra é revertida.

ARQUIVOS:
- sql/01_staging/stg_pedidos.sql (alterado): status UPPER(TRIM) (:34); cpf_digitos tira todo caractere fora de 0-9 com CTE recursiva (PR-4); valor_centavos convertido por texto, sem ponto flutuante (:41-42); última versão via MAX() OVER + DISTINCT (:53-55); pedido_id TEXT; tipos declarados.
- sql/02_marts/fct_vendas_diarias.sql (alterado): `WHERE status='PAGO'` (:25); dia = DATE(criado_em_utc,'-3 hours') (:21); valor_total_centavos INTEGER + valor_total TEXT = printf('%d.%02d') (:17); schema explícito com dia PK.
- sql/02_marts/dim_clientes.sql (alterado): cliente_id = hmac_cliente(cpf_digitos) (:15); só PAGO e cpf_digitos<>'' (:20-21); cliente_recorrente = COUNT>=2 (:18); cliente_id PK; CHECK 0/1; sem coluna de CPF.
- scripts/run_pipeline.py (alterado, reescrito): SALT_CLIENTE_ID obrigatória e sem default (:133); DATA_INICIO validada como ISO (:141); cabeçalho, nº de colunas, pedido_id, valor (^[0-9]+\.[0-9]{2}$) e timestamps validados antes de abrir o banco (:164); build em arquivo temporário copiado do banco atual e publicação por os.replace (:229, :274); raw por DROP+CREATE (:48); barreira de empate ESTRITA no raw logo após a carga, em qualquer atualizado_em_utc, comparando conteúdo normalizado com valor em centavos (SQL_EMPATES_RAW :59, verificar_empates :219, chamada :253), mais a defesa extra de unicidade da stg (:262) e de valor nulo; hmac_cliente registrada (:106, :246); resumo com bind `?` usando valor_total_centavos; PIPELINE_DB/PIPELINE_CSV. Códigos de saída: 2 ambiente, 3 dados, 4 empate, 5 erro SQLite.
- scripts/run_tests.py (alterado): exige SALT_CLIENTE_ID (:63); respeita PIPELINE_DB; abre o banco em modo somente leitura (:72); registra hmac_cliente (implementação independente, hmac.digest) e sha256_hex (:45); mascara padrões de CPF na saída (:32); aceita um arquivo .sql isolado; exit≠0 quando não acha nenhum teste.
- tests/assert_so_pago_conta_como_venda.sql (criado): BR-001, qtd por dia, raw × fct.
- tests/assert_dia_venda_utc_menos_3.sql (criado): BR-002, stg pagos por dia UTC-3 × fct + formato do dia.
- tests/assert_uma_versao_por_pedido.sql (criado): BR-003, unicidade + última versão + nenhum pedido perdido.
- tests/assert_total_dia_bate_centavo.sql (criado): BR-004/007/008, centavos raw × fct + valor_total = centavos formatados.
- tests/assert_valor_centavos_inteiro.sql (criado): BR-004, typeof integer em stg/fct/dim.
- tests/assert_valor_formato_valido.sql (criado): PR-2/PB-1, formato do valor no raw.
- tests/assert_consumo_sem_cpf.sql (criado): BR-005, coluna %cpf%, cliente_id = CPF, cliente_id = sha256 sem chave (não devolve o CPF ao falhar).
- tests/assert_cliente_id_hmac.sql (criado): BR-006, formato 64 hex + igualdade de conjunto com o HMAC independente.
- tests/assert_dim_sem_cliente_vazio.sql (criado): BR-008, NULL, '' e hmac_cliente('').
- tests/assert_status_normalizado.sql (criado): BR-009.
- tests/assert_dim_clientes_grao.sql, tests/assert_dim_clientes_metricas.sql (criados): BR-010/PR-3, diferença zero nos dois sentidos.
- tests/assert_cliente_recorrente.sql (criado): BR-011/PR-7.
- tests/assert_sem_empate_conflitante.sql (criado): BR-012/PR-1 na leitura ESTRITA (qualquer timestamp, decisão do líder em 02-plano.md), a partir do raw normalizado.
- tests/assert_schema_consumo.sql (criado): CA-23, pragma_table_info nos dois sentidos.
- pipeline/config.ini (alterado): senha removida; `senha_variavel_ambiente = WAREHOUSE_SENHA`.
- README.md (alterado): seção "Executando o pipeline" com as variáveis, o comportamento de falha e o novo schema.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | `env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py'` | 0 | raw 11 linhas; resumo ('2026-11-01',3,6999,'69.99'), ('2026-11-02',3,16550,'165.50') |
| (todos os gates foram re-executados depois do ajuste de BR-012, com os mesmos resultados) | | | |
| data.idempotencia | `env SALT_CLIENTE_ID=salt-de-dev sh -c 'python3 scripts/run_pipeline.py && python3 scripts/run_tests.py'` | 0 | 28/28 |
| data.test | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | 28/28 (16 tests/ + 12 tests/adversarial) |
| data.test.adv | `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial` | 0 | 12/12 |
| CA-3 | snapshot fct+dim+COUNT(raw)+stg → 2ª execução → diff | 0 / diff vazio | COUNT(raw)=11; stg 9 linhas. Banco do HEAD antigo com raw acumulado (22) → pipeline novo → raw 11, 28/28 |
| CA-18 | `Q "SELECT dia,qtd_pedidos,valor_total_centavos FROM fct_vendas_diarias ORDER BY dia"` | 0 | [('2026-11-01',3,6999),('2026-11-02',3,16550)] |
| CA-19 | COUNT/SUM da dim + lookup por HMAC | 0 | (4,5,19999); 12345678909=(2,6989,rec=1); 98765432100=(1,10); 22233344455=(1,12000); 33344455566=(1,1000); 11122233344/55566677788/44455566677/'' ausentes; 1 recorrente |
| CA-23 | pragma_table_info fct/dim | 0 | fct(dia TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, valor_total TEXT); dim(cliente_id TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER); typeof ok; cliente_id len 64, sem não-hex |
| CA-16a | `env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` (sem dev.db; também com PIPELINE_DB em tmp) | 2 | dev.db não criado; diretório tmp vazio |
| CA-16b | `env SALT_CLIENTE_ID= python3 scripts/run_pipeline.py` | 2 | dev.db não criado |
| CA-16c | sha256sum dev.db antes/depois de execuções sem salt e com salt vazio | 2, 2 | hash IGUAL |
| CA-16 run_tests | `env -u SALT_CLIENTE_ID python3 scripts/run_tests.py` | 2 | "testes não executados" |
| CA-16d | `grep -rn "salt-de-dev" sql/ scripts/ pipeline/` | 1 | 0 ocorrências |
| CA-16e | `grep -rnE "(getenv\|environ\.get)\([^)]*SALT[^)]*," scripts/` | 1 | só `os.environ.get("SALT_CLIENTE_ID")` sem default (run_pipeline.py:135, run_tests.py:63) |
| CA-16f | grep do salt no stdout/stderr e no dev.db (bytes + varredura de todas as tabelas) | — | 0 / 0 / 0 linhas |
| CA-9c | grep de padrão de CPF no stdout do pipeline | — | 0 |
| CA-7c | `grep -rnE "AS REAL\|REAL\)\|float\(" sql/ scripts/run_pipeline.py` | 1 | 0 ocorrências |
| CA-7d | CSV tmp com 0.10 + 0.20 PAGO no mesmo dia | 0 | ('2026-11-01',2,30,'0.30') |
| CA-8 pipeline | CSV tmp + 1 linha com valor `10.999`, `''`, `abc`, `1,50`, `19.9`, `-5.00` (um por vez) | 3 (x6) | stderr "linha 13: pedido_id=2001: valor fora do formato 0.00 (PR-2)"; stdout vazio; banco intacto (sha igual) |
| CA-8 SQL | os 6 valores inseridos no raw de uma cópia do banco → `run_tests.py tests/assert_valor_formato_valido.sql` | 1 | 6 linhas com pedido_id 300..305 |
| CA-12 | CSV tmp + `2002,..., Pago ,5.00,...` | 0 | stg status 'PAGO'; 2026-11-02 = (4,17050); 28/28 |
| CA-15 pipeline | CSV tmp + linha conflitante de 1002 (CANCELADO, mesmo ts) | 4 | "empate conflitante ... pedido_id: 1002 (BR-012); nada foi publicado"; banco intacto; nenhum temporário sobrando |
| CA-15 run_tests | mesma linha inserida no raw de uma cópia do banco | 1 | assert_sem_empate_conflitante: [('1002','2026-11-01T14:00:00Z',2)]; suíte 25/28 |
| CA-15 controle negativo | ` pago ` no mesmo ts (via pipeline e via raw injetado) | 0 / 0 | pipeline ok com valores iguais ao dev; 28/28 nos dois casos |
| CA-15 estrito (após decisão do líder) | CSV + `1003,...,ESTORNADO,0.20,...15:00Z,...15:00Z` (empate em ts não máximo) | 4 | "empate conflitante ... pedido_id: 1003 (BR-012); nada foi publicado"; raw injetado → assert_sem_empate_conflitante [('1003','2026-11-01T15:00:00Z',2)] exit 1 |
| CA-15 controles negativos estritos | `010.00` x `10.00` em 1008 (mesmos centavos); cópia antiga equivalente `pago` de 1003 | 0 / 0 | sem falso conflito |
| CA-10 | build com salt-A e salt-B | 0 | 4 ids cada, 0 em comum; run_tests com salt-B num banco feito com salt-A → exit 1 (assert_cliente_id_hmac, assert_dim_clientes_metricas + 2 adversariais) |
| CA-20a | grep de f-string com SQL em scripts/*.py | 1 | 0; resumo usa `WHERE dia >= ?` (run_pipeline.py:96) |
| CA-20b | `DATA_INICIO=2026-11-02 ...run_pipeline.py` | 0 | só ('2026-11-02', 3, 16550, '165.50') |
| CA-20c | `DATA_INICIO="2000-01-01' OR '1'='1"`, `2026-13-45` e `""` | 2, 2, 2 | sem resumo; sha256 do dev.db IGUAL antes/depois |
| CA-20d | sem DATA_INICIO | 0 | 2 linhas |
| CA-20e | resumo seleciona `dia, qtd_pedidos, valor_total_centavos, valor_total` | — | run_pipeline.py:91,95 |
| CA-21 | `grep -rniE "^\s*senha\s*=\s*\S" pipeline/` | 1 | 0 ocorrências |
| CA-17 | `grep -rni frete sql/` | 1 | 0 ocorrências |
| extra | cabeçalho errado / timestamp `2026-11-02 01:00:00` / CSV ausente | 3 / 3 / 2 | banco não criado |

Prova de que os testes falham (testes reais de tests/ contra bancos gerados por código antigo ou mutado; mutações feitas numa cópia em /tmp, árvore de trabalho intacta: `grep -c "CANCELADO'\|if False\|AS REAL"` nos arquivos reais = 0):
| regra | código / mutação | resultado |
|-------|------------------|-----------|
| HEAD antigo | `git archive HEAD` → build antigo → suíte nova | exit 1; FALHA so_pago [('2026-11-01',3,4),('2026-11-02',3,6)], status_normalizado (1008 'pago'), uma_versao (1003, 1006), schema_consumo (14); ERRO de schema nos demais; OK só em fct_nao_vazia, sem_empate e valor_formato (CSV de dev limpo; esses dois foram provados por injeção acima) |
| BR-001 | fct `WHERE status <> 'CANCELADO'` | FALHA so_pago [('2026-11-01',3,4),('2026-11-02',3,4)] + total + dia |
| BR-002 | fct `DATE(criado_em_utc)` (UTC) | FALHA dia_venda_utc_menos_3 (2 dias) + so_pago [('2026-11-01',3,2),...] + total (6999 x 2000) |
| BR-003 | stg sem filtro de última versão (barreira ativa) | pipeline exit 4 (1003) |
| BR-003 | stg sem filtro + sem DISTINCT + barreira removida | FALHA uma_versao (1003, 1006, versão antiga de 1003), so_pago, total, métricas da dim |
| BR-004 | stg `CAST(CAST(valor AS REAL)*100 AS INTEGER)` | FALHA total_dia_bate_centavo ('2026-11-01', 6999 x 6998) + métricas da dim (6989 x 6988) |
| BR-004 | fct `SUM(valor_centavos/100.0)*100` | FALHA valor_centavos_inteiro (typeof 'real') + total (6998.999999999999) |
| BR-012 | barreiras removidas (`if empates` → `if False`) + CSV com conflito em 1002 (maior ts) | pipeline exit 0 (publica); FALHA sem_empate_conflitante [('1002','2026-11-01T14:00:00Z',2)] + uma_versao (1002). Com as barreiras: exit 4 |
| BR-012 estrita | barreiras removidas + CSV com conflito em ts ANTIGO de 1003 (ESTORNADO x PAGO em 15:00; CANCELADO em 18:30) | pipeline exit 0; FALHA sem_empate_conflitante [('1003','2026-11-01T15:00:00Z',2)]. Com as barreiras: exit 4 com pedido_id 1003 |
| BR-012 estrita (teste) | versão do teste filtrada só pelo maior ts, contra raw com o conflito antigo de 1003 | 0 linhas, ou seja, o bug passaria; a versão entregue retorna 1 linha (exit 1) |
| BR-005 | dim `cliente_id = cpf_digitos` | FALHA consumo_sem_cpf ('cliente_id igual a CPF', rowid) + cliente_id_hmac (saída mascarada `***CPF***`) |
| BR-005/006 | hmac_cliente trocada por sha256 sem chave | FALHA consumo_sem_cpf ('hash sem segredo') + cliente_id_hmac + métricas |
| BR-008 | dim sem `cpf_digitos <> ''` | FALHA dim_sem_cliente_vazio (hmac de '') + cliente_id_hmac + métricas |
| BR-009 | stg sem UPPER(TRIM) | FALHA status_normalizado (1008) + so_pago + total |
| BR-010 | dim com todos os status | FALHA dim_clientes_metricas + cliente_id_hmac |
| BR-011 | recorrente `>= 3` | FALHA cliente_recorrente |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-1: data.build exit 0 | teste: gate.
- CA-2: data.test exit 0, 28/28 | prova de falha: tabela acima.
- CA-3: raw por DROP+CREATE (run_pipeline.py:47-54); diff vazio entre execuções; COUNT=11 | teste: comando + gate data.idempotencia.
- CA-4 / BR-001: stg→fct `status='PAGO'` (fct:25) | teste: assert_so_pago_conta_como_venda.
- CA-5 / BR-002: fct:21 | teste: assert_dia_venda_utc_menos_3 (1005 → 2026-11-01, verificado em CA-18).
- CA-6 / BR-003: stg:53-55 | teste: assert_uma_versao_por_pedido.
- CA-7 / BR-004: stg:41-42, fct:17 | testes: assert_total_dia_bate_centavo, assert_valor_centavos_inteiro; grep CA-7c = 0; 0.10+0.20 = 30.
- CA-8 / PR-2: run_pipeline.py:37,164 | teste: assert_valor_formato_valido + injeções.
- CA-9 / BR-005: dim sem CPF; saída sem CPF | teste: assert_consumo_sem_cpf (inclui sha256 sem chave).
- CA-10 / BR-006 / PR-4: dim:15, run_pipeline.py:106 | teste: assert_cliente_id_hmac (HMAC independente em run_tests.py:45); salt diferente → 0 ids em comum.
- CA-11 / BR-008: dim:21; 1007 entra no total de 2026-11-02 (16550) | testes: assert_dim_sem_cliente_vazio, assert_total_dia_bate_centavo.
- CA-12 / BR-009: stg:34 | teste: assert_status_normalizado; ` Pago ` injetado conta.
- CA-13 / BR-010 / PR-3 | testes: assert_dim_clientes_grao, assert_dim_clientes_metricas.
- CA-14 / BR-011 | teste: assert_cliente_recorrente.
- CA-15 / BR-012 / PR-1 / PB-4 (leitura ESTRITA): barreira no raw em qualquer timestamp (run_pipeline.py:59, :253) mais a da stg (:262), ambas antes do os.replace | teste: assert_sem_empate_conflitante + injeção + controle negativo.
- CA-16 / BR-013: run_pipeline.py:133 roda antes de qualquer acesso ao banco | comandos a–f acima.
- CA-17 / BR-007: valor usado como veio; grep frete = 0.
- CA-18, CA-19: valores exatos acima.
- CA-20: comandos a–e acima.
- CA-21: config.ini sem senha.
- CA-23: schema explícito | teste: assert_schema_consumo.

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1).

PEDIDO DE MUDANÇA DE CONTRATO: nenhum. Acréscimos compatíveis com o contrato: (1) run_tests.py também registra `sha256_hex(texto)` (usada só pelo teste de BR-005); (2) run_tests.py aceita um arquivo .sql isolado como argumento; (3) códigos de saída do pipeline 2/3/4/5 (o contrato só exige ≠0).

NÃO VERIFICADO:
- sec.secrets (gitleaks): não instalado.
- data.lint (sqlfluff): não instalado.
- A senha removida do config.ini continua no histórico do git: a rotação é AÇÃO HUMANA.

PENDÊNCIAS / RISCOS:
- Premissas minhas, sem regra registrada: (a) o pipeline exige timestamps `YYYY-MM-DDTHH:MM:SSZ`; qualquer outro formato aborta (exit 3), porque o MAX textual de BR-003 e o DATE de BR-002 só são confiáveis com formato uniforme. (b) pedido_id vazio ou com espaços nas bordas aborta. (c) linhas totalmente em branco do CSV são ignoradas (não são registros). (d) SALT_CLIENTE_ID só com espaços é tratada como vazia. (e) DATA_INICIO definida mas vazia é inválida (exit 2). Peço ao líder que confirme ou leve ao regras-negocio.
- BR-012: ajustado para a leitura ESTRITA conforme a decisão do líder (02-plano.md, "Decisões do líder"). Um empate conflitante em qualquer atualizado_em_utc aborta o pipeline (exit 4) e faz o teste retornar linhas. O adversarial (adv_sem_empate_conflitante.sql/P03e) precisa estar alinhado com isso.
- Os testes de tests/ são de reconciliação com o raw, não têm valores fixos, para continuarem válidos em bancos mutados pelo adversarial. Os valores de CA-18/19 estão provados por comando, e o adversarial tem adv_valores_exatos_dev/adv_dim_valores_exatos_dev.
- Valor com parte inteira enorme (>~9,2e16 reais) satura o CAST AS INTEGER do SQLite. Não há regra de limite; risco teórico.
- O BR-009 usa TRIM do SQLite, que remove só espaços. Tab e NBSP no status não são removidos (leitura literal da regra).
- O dev.db publicado sai com permissão 0600 (vem do mkstemp). É mais restritivo, o que é intencional para um banco com CPF.
- AÇÕES HUMANAS: rotacionar a senha do warehouse; provisionar SALT_CLIENTE_ID e WAREHOUSE_SENHA no secret manager; avisar o BI (semântica de fct + valor_total_centavos) e o CRM (cliente_id no lugar do CPF).
- Os arquivos alterados em .squad/context/ aparecem no git status, mas não são meus (não toquei neles).
