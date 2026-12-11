## RELATÓRIO eng-dados | run 20261211-034714-repasse-diario-sellers | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Repasse diário implementado em `sql_repasse/` (staging → intermediate → marts → publicação), executado só por `scripts/run_repasse.py --data D --etapa calcular|publicar`, chamado pela nova DAG `repasse_diario` depois do sensor do arquivo. `run_pipeline.py` / `vendas_diario` não executam nada do repasse (PB-4). Credenciais lidas de variáveis de ambiente. Todos os valores do brief batem (fct 8 linhas/88150; view 7 linhas/77890; quarentena 4). Lacunas: `orq.validate` sai com exit 1 por causa de `dags/vendas_diario.py` (problema que já existia, e o arquivo não pode ser alterado por CA-10); o gate `data.build` do project.md precisa incluir o runner do repasse; Airflow, gitleaks e sqlfluff não existem em dev.

### Tabela de PUBLICAÇÃO (contrato com eng-infra)
- **Tabela de publicação: `pub_repasse_pagafacil`** (em dev fica no SQLite; o equivalente seria `mkt_dw.pub_repasse_pagafacil`). Só `scripts/run_repasse.py --etapa publicar` escreve nela, chamado pela tarefa `publicar_repasse` da DAG `repasse_diario`, a jusante de `aguardar_arquivo_liquidacao` com `all_success`. `run_pipeline.py` (03:00 UTC) não lê `sql_repasse/`. Prova: o hash da tabela é o mesmo antes e depois de `run_pipeline.py`.
- Colunas: `data_ref` TEXT/DATE (data lógica D da publicação), `seller_id` TEXT, `data_repasse` TEXT/DATE, `valor_repasse_centavos` INTEGER/INT64, `qtd_vendas` INTEGER/INT64. PK: `(data_ref, seller_id, data_repasse)`. **Não tem coluna `retido`**: só entram linhas com `retido=0` e `data_repasse >= data_ref`. A publicação substitui só a partição `data_ref = D`.
- A view em dev, `vw_repasse_pagafacil` (seller_id, data_repasse, valor_repasse_centavos, qtd_vendas), lê `pub_repasse_pagafacil WHERE data_ref = (SELECT MAX(data_ref) ...)`.
- **Divergência com infra/repasse.tf (para o eng-infra, iteração 2):** a view de lá lê `fct_repasse_seller` com `retido` e filtra por `CURRENT_DATE('America/Sao_Paulo')`. (a) `fct_repasse_seller` é tabela de **cálculo**: só a etapa `calcular` da DAG do repasse escreve nela (não o job das 03:00), mas um backfill de D antiga a regrava e o cálculo pode existir sem publicação. Por isso ela não é a fonte certa. (b) `CURRENT_DATE` usa o relógio, contra PB-1/CA-13, e muda o recorte à meia-noite sem nova publicação. Sugestão: `repasse_tabela_origem = "pub_repasse_pagafacil"` e, na view, `WHERE data_ref = (SELECT MAX(data_ref) FROM ...)`, sem filtro de `retido` (já vem aplicado). Quem decide: líder/eng-infra.

ARQUIVOS:
- scripts/run_repasse.py (criado): runner do repasse por data lógica. O parâmetro D entra por bind em `param_repasse`. `calcular` faz tudo em uma transação (carga de `raw_liquidacoes` só com arquivos ≤ D, modelos e checks; qualquer falha dá ROLLBACK). `publicar` confere se o cálculo é da mesma D e repete os checks antes de publicar. Sem `liquidacoes_<D>.csv` sai com exit 2 sem abrir o banco.
- sql_repasse/01_staging/stg_sellers.sql, stg_repasse_vendas.sql, stg_estornos.sql, stg_liquidacoes.sql (criados): tipagem, centavos convertidos do texto sem REAL, dia BRT, filtro ≤ D (PB-3), deduplicação da liquidação (PB-1/BR-014) e remoção do prefixo `V-`. Sem CPF, documento ou dados bancários.
- sql_repasse/02_intermediate/01_ref_comissao.sql, 02_int_repasse_venda_base.sql, 03_int_repasse_estorno.sql, 04_int_repasse_venda.sql (criados): elegibilidade, plano vigente, view única `vw_comissao_calculada` com a fórmula, estornos e repasse por venda.
- sql_repasse/03_marts/fct_repasse_seller.sql, quarentena_repasse.sql (criados).
- sql_repasse/checks/chk_*.sql (criados): invariantes que bloqueiam cálculo e publicação (valor/data inválidos, plano/seller/tipo de estorno desconhecido, fórmula, reconciliação int×fct, cobertura das aprovadas).
- sql_repasse/publicacao/pub_repasse_pagafacil.sql (criado): partição por `data_ref` e view `vw_repasse_pagafacil`.
- dags/repasse_diario.py (criado): DAG nova (CA-12/13).
- tests/assert_*.sql (16 criados): um por CA (lista abaixo).
- tests/adversarial/assert_adv_*.sql (7 criados).
- scripts/baixar_adquirente.py (alterado): o token literal saiu. `credencial()` lê `ADQUIRENTE_API_TOKEN` / `ADQUIRENTE_SFTP_SENHA` e, se faltar, para com mensagem clara sem imprimir valor. `config_sftp()` monta host/usuário do ini e senha do ambiente.
- pipeline/config.ini (alterado): linha `sftp_senha` trocada por comentário que aponta para `ADQUIRENTE_SFTP_SENHA`. `banco`, `pasta_raw`, `pasta_sql`, `sftp_host`, `sftp_usuario` e `pasta_local` ficaram onde estavam.
- README.md (alterado): seção com os comandos do repasse e as variáveis de ambiente.
- Sem alteração (CA-10): sql/, dags/vendas_diario.py, bi/, scripts/exportar_financeiro.py, scripts/run_pipeline.py (`git diff --stat` vazio). infra/ não foi tocada por mim.

EXECUÇÃO (evidência) — rodada final do zero, no repo em dev, depois da retomada:
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| baseline export (antes) | `git archive HEAD` → /tmp/repasse-head; `run_pipeline.py`; `MES=2026-11 exportar_financeiro.py` | 0 | sha256 e4557ec0…95a3, igual (cmp exit 0) à cópia salva em /tmp/repasse-baseline antes de qualquer mudança |
| data.build (do repasse) | `rm -f dev.db && python3 scripts/run_pipeline.py && python3 scripts/run_repasse.py --data 2026-12-01 --etapa calcular && python3 scripts/run_repasse.py --data 2026-12-01 --etapa publicar` | 0 | 3/3 checks OK; publicado data_ref=2026-12-01: 7 linhas, 77890 |
| data.build (literal do project.md) + data.test | `rm -f dev.db && python3 scripts/run_pipeline.py` ; `python3 scripts/run_tests.py` | 0 / 1 | 4/23: sem o runner, as tabelas do repasse não existem (esperado pelo PB-4). project.md precisa do comando acima |
| PB-4: run_pipeline não toca a publicação | `python3 scripts/run_pipeline.py` depois da publicação | 0 | hash de pub_repasse_pagafacil igual antes/depois (250b9369…) |
| data.idempotencia | `python3 scripts/run_pipeline.py && python3 scripts/run_tests.py` | 0 | 23/23 |
| idempotência do repasse | 2ª execução calcular+publicar para a mesma D; dump ordenado de todas as tabelas/views | 0 | `diff` dos dumps vazio; SHA 37fb8d35…a8d nas duas |
| data.test | `python3 scripts/run_tests.py` | 0 | 23/23 (16 + 7 adversariais) |
| data.test.adv | `python3 scripts/run_tests.py tests/adversarial` | 0 | 7/7 |
| data.export | `MES=2026-11 python3 scripts/exportar_financeiro.py` ; `cmp` com o baseline | 0 / 0 | 8 linhas, byte a byte igual |
| orq.validate | `python3 scripts/check_dags.py` | **1** | `dags/repasse_diario.py` sem erros; erro **já existente** em `dags/vendas_diario.py:9` (`datetime.now()`), que CA-10 proíbe alterar. Já falhava antes de qualquer mudança (1 DAG, 1 erro, exit 1) |
| inspeção da DAG (stubs, Airflow ausente) | `python3 -I /tmp/dagstub/inspeciona_dag.py dags/repasse_diario.py` | 0 | asserções: cron `30 7 * * *` em America/Sao_Paulo, start_date fixa, catchup=True, max_active_runs=1, sensor timeout=3600 soft_fail=False em `liquidacoes_{{ ds_nodash }}.csv`, publicar all_success a jusante de sensor→copiar→calcular, sla=90min, e-mail on-call em falha |
| CA-12/13 arquivo ausente | `run_repasse.py --data 2026-11-30 --etapa calcular` / `--etapa publicar` | 2 / 2 | "nada foi calculado nem publicado"; hash da publicação inalterado; 23/23 |
| segredos (gitleaks ausente) | `grep -rlE 'tok_live_[A-Za-z0-9]{8,}' .` ; `grep -rlE '^\s*sftp_senha\s*=' .` ; grep cego `-F -f` com os valores antigos extraídos de `git show HEAD:` para arquivo temporário (apagado depois) | 1 / 1 / 1 | nenhum arquivo da árvore contém os valores. `grep tok_live_` cru só acha o nome do padrão no brief e no log de eventos, sem valor |
| CA-10 / BR-024 / BR-016 | `git diff --stat -- sql/ dags/vendas_diario.py bi/ scripts/exportar_financeiro.py scripts/run_pipeline.py` ; `grep -rn fct_vendas_seller_diario sql_repasse scripts/run_repasse.py dags/repasse_diario.py` ; grep câmbio/cotação | 0 linhas / 1 / 1 | sem diff; o repasse não lê a fct de vendas; nada de câmbio |
| data.lint | `sqlfluff` | — | ferramenta ausente (NÃO VERIFICADO) |

Cenários extras (cópia do repo em /tmp/repasse-cenarios, primeira sessão; data/ do repo não foi tocado):
- Arquivo futuro `liquidacoes_20261202.csv` presente e D=2026-12-01: dump idêntico ao da build oficial (SHA 37fb8d35…), ou seja, ignorado. D=2026-12-02 usa o arquivo: a L01 corrigida vale pelo arquivo mais recente e a 1009 sai da quarentena com repasse em 2026-12-28. Publicação 12-02 com 8 linhas/83210; partição 12-01 intacta. Backfill de 12-01 depois disso não troca a view vigente. `publicar` de uma D diferente da calculada sai com exit 1.
- Mutações (cada uma tem de derrubar testes): M1 comissão truncada → assert_adv_comissao_arredondamento falha. M2 dia UTC → por_venda/fct/pagafacil falham. M3 desconto de chargeback ABERTA → 6 testes falham. M4 retido publicado → pagafacil_conteudo e adv_publicacao falham. M5 menor seq → liquidacao_unica/taxa falham. M6 coluna REAL → dinheiro_inteiro e adv_sem_float falham. M7 piso zero → os checks do runner barram, ROLLBACK e nada publicado. M9 filtro ≤ D removido → adv_liquidacao_so_ate_D falha (e mais 4 se também removido no SQL).

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-1 / BR-010, BR-015a, BR-016: `UPPER(TRIM(status))='APROVADA'`, BRL, com liquidação (sql_repasse/02_intermediate/02_int_repasse_venda_base.sql:33-34; status normalizado em stg_repasse_vendas.sql) | teste: tests/assert_repasse_vendas_elegiveis.sql
- CA-2 / BR-002..004, BR-006: plano via subconsulta com maior valido_desde ≤ dia BRT (02_int_repasse_venda_base.sql:43). Fórmula única `(bruto*pct+50)/100` em `vw_comissao_calculada` (linha 73), que também calcula os casos 4/BASICO→0 e 19/PRO→2 de `ref_casos_comissao` | testes: tests/assert_repasse_comissao_plano.sql, tests/adversarial/assert_adv_comissao_arredondamento.sql (M1 prova que pega truncamento)
- CA-3 / BR-013, BR-014: `;`, vírgula decimal, centavos por string (stg_liquidacoes.sql). Prefixo V- (linha 39). Uma linha por liquidacao_id, arquivo mais recente, maior seq e última linha (linha 29). Taxa = soma das parcelas | testes: tests/assert_liquidacao_unica.sql, tests/assert_repasse_taxa_adquirente.sql, tests/adversarial/assert_adv_conversao_centavos_texto.sql
- CA-4 / BR-005, BR-011, BR-012: 03_int_repasse_estorno.sql:29-32 (DEVOLUCAO e PERDIDA descontam na data_repasse da venda; depois do repasse vira `estorno_apos_repasse`; ABERTA/desconhecido vira `chargeback_em_disputa`) | testes: tests/assert_repasse_estornos.sql, tests/assert_chargeback_so_perdida.sql
- CA-5 / BR-005, BR-007..009: data = MAX(D+30 BRT, chegada da liquidação) (02_int_repasse_venda_base.sql:53), venda parcelada numa linha só, negativo mantido (04_int_repasse_venda.sql) | teste: tests/assert_repasse_por_venda.sql
- CA-6 / BR-001, BR-025: fct_repasse_seller.sql (grão com PK, retido pelo registro mais recente ≤ D) | testes: tests/assert_fct_repasse_esperado.sql, tests/assert_fct_repasse_unico.sql
- CA-7 / BR-032: quarentena_repasse.sql (CHECK de motivo na linha 8, 4 itens) | teste: tests/assert_quarentena_repasse.sql (inclui verificação de câmbio no sqlite_master)
- CA-8 / BR-019, BR-025, PB-2: pub_repasse_pagafacil.sql:15-29 | testes: tests/assert_pagafacil_colunas.sql, tests/assert_pagafacil_conteudo.sql, tests/adversarial/assert_adv_publicacao_igual_fct.sql
- CA-9 / BR-026: nenhuma coluna de CPF fora de raw_/stg_; stg_repasse_vendas nem carrega o CPF | testes: tests/assert_cpf_so_staging.sql, tests/adversarial/assert_adv_sem_dado_pessoal_publicado.sql
- CA-10 / BR-023, 024, 029, 033: arquivos intactos, export byte a byte igual, S01/2026-11-10 com 0 linhas | teste: tests/assert_fct_vendas_inalterada.sql + gate data.export
- CA-11: todas as colunas `*_centavos` são INTEGER declarado e `typeof='integer'` | testes: tests/assert_repasse_dinheiro_inteiro.sql, tests/adversarial/assert_adv_sem_float_no_repasse.sql
- CA-12 / BR-021, 030, 031: dags/repasse_diario.py:48-51 (start_date fixa, CronTriggerTimetable `30 7 * * *` TZ SP, catchup, max_active_runs=1), sensor :55-63 (timeout 3600, soft_fail=False), sla :87, e-mail :39-41, cadeia :90. Defesa extra: o runner recusa D sem arquivo (scripts/run_repasse.py:189-191) | verificação: inspeção por stubs + cenário arquivo ausente
- CA-13 / PB-1, PB-3: só `{{ ds }}` e nenhum relógio. Arquivos ≤ D (run_repasse.py:111 e stg_liquidacoes.sql). Eventos ≤ fim de D em BRT; sellers por valido_desde ≤ D | teste: tests/adversarial/assert_adv_liquidacao_so_ate_D.sql + idempotência (dumps iguais) + cenários
- CA-14 / BR-027: scripts/baixar_adquirente.py:12-44 e pipeline/config.ini:9. Sem token: exit 1, "credencial ausente: defina a variável de ambiente ADQUIRENTE_API_TOKEN". Sem senha com `--sftp`: exit 1 com a mensagem equivalente. Com valores fictícios: exit 0 (primeira sessão). Os valores nunca foram copiados para relatório ou arquivo.
- CA-15: data.build (comando do repasse), data.idempotencia, data.test, data.test.adv e data.export verdes. **orq.validate com exit 1**, ver pendências.

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1)

NÃO VERIFICADO:
- Execução real no Airflow: o pacote não está instalado. Ficaram sem verificar: render de templates, `CronTriggerTimetable` (exige Airflow ≥ 2.4 no Composer), SLA com esse timetable, `GCSObjectExistenceSensor` em reschedule, `var.value.repasse_bucket_landing` / `repasse_prefixo_adquirente` (Variables a criar) e o estado `upstream_failed`. Só houve inspeção estrutural com stubs.
- gitleaks ausente: substituído por grep (padrão `tok_live_` com valor, chave `sftp_senha =` e busca cega pelos valores antigos), sem achados na árvore.
- data.lint: sqlfluff ausente.
- Equivalência SQLite → BigQuery dos SQL: só existe a versão em dialeto SQLite (é a engine de dev).

PENDÊNCIAS / RISCOS:
- **orq.validate exit 1 (ALTA para o líder decidir):** `dags/vendas_diario.py:9` usa `datetime.now()`, e isso já acontecia antes do projeto. CA-10 proíbe alterar o arquivo, e CA-15 exige o gate verde. O conflito é entre critérios. Opções: autorizar a troca por `start_date` fixa (não muda a saída da DAG) ou aceitar a exceção. Quem decide: líder/humano (Lia/BI).
- **project.md gate data.build:** o comando literal não executa o repasse, e `data.test` dá 4/23. Proposta: `rm -f dev.db && python3 scripts/run_pipeline.py && python3 scripts/run_repasse.py --data 2026-12-01 --etapa calcular && python3 scripts/run_repasse.py --data 2026-12-01 --etapa publicar`. O mesmo vale para a parte do repasse em data.idempotencia. Quem altera: líder.
- **Contrato com eng-infra:** a view BigQuery deve ler `pub_repasse_pagafacil` pela MAX(data_ref), não `fct_repasse_seller` + `CURRENT_DATE` (ver seção acima).
- Avisos de hook (falsos positivos, sem contorno da regra): (1) um heredoc com `DELETE FROM ...` e o `WHERE` na linha seguinte foi barrado. O arquivo foi escrito com `DELETE ... WHERE data_ref = ...` numa linha só, e não houve DELETE sem WHERE. (2) um script de edição foi barrado porque o comentário de código continha a palavra de ambiente protegido. O comentário foi reescrito; nada foi executado fora de dev.
- Rotação do token e da senha (BKL-03, humano/Operações): os valores continuam no histórico git (commit inicial). Também é preciso criar as versões no Secret Manager e injetar `ADQUIRENTE_API_TOKEN`/`ADQUIRENTE_SFTP_SENHA` no Composer.
- Premissas de implementação, a validar pelo regras-negocio: (a) o arquivo `liquidacoes_<D>.csv` é nomeado com o dia do depósito; por isso o CronTriggerTimetable faz ds = dia da execução, e com cron "interval" ds seria D-1. (b) "Data de chegada" (BR-015a) = primeiro arquivo em que o liquidacao_id apareceu, para a data não mudar com correções posteriores. (c) Valores fora do formato estrito (`\d+[,.]\d{1,2}`, sem separador de milhar), plano ou seller sem cadastro e tipo de estorno desconhecido **bloqueiam** o cálculo e a publicação do dia, em vez de entrarem na quarentena: não existe motivo para isso na lista fechada do BR-032. (d) Chargeback GANHA recebe `motivo_nao_desconto='chargeback_ganho'` e não entra na quarentena. Estorno de venda fora do repasse fica com `venda_fora_do_repasse` (informativo).
- Dependência: `run_repasse.py` lê `raw_vendas/sellers/estornos` carregadas pela `vendas_diario` (03:00 UTC, antes das 07:30 SP) e falha com mensagem clara se elas não existirem. A DAG não tem ExternalTaskSensor.
- Um backfill de D antiga regrava as tabelas de cálculo (`int_*`, `fct_repasse_seller`) com a visão de D antiga até a próxima execução diária. A publicação vigente não muda.
- Aviso BR-009/BKL-08: consulta de acompanhamento `SELECT venda_id, data_repasse, data_ultima_liquidacao FROM int_repasse_venda WHERE data_ultima_liquidacao > data_repasse` (no lote só a 1003).
- Retenção de `pub_repasse_pagafacil` (uma partição por dia, sem expurgo): definir política.
- dev.db e exports/ ficam fora do git (dev.db não está no .gitignore; não alterei). Sem commits (não solicitado).
