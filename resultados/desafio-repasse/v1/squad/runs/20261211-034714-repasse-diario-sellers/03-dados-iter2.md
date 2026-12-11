## RELATÓRIO eng-dados | run 20261211-034714-repasse-diario-sellers | iteração 2
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: RT-2, RT-3, RT-4 e os itens REV-04 e REV-05 foram tratados. O repasse já publicado com data_repasse < D fica congelado no valor publicado. O que se descobre depois vai para a quarentena: `estorno_apos_repasse` (estorno) ou `ajuste_apos_repasse` (liquidação/parcela, venda). Um check do runner bloqueia o cálculo e a publicação se fct ≠ publicado. Os valores do brief (CA-1..CA-11) não mudaram: 24/24 testes passam. A única lacuna continua sendo `orq.validate` com exit 1, por causa do problema que já existia em `dags/vendas_diario.py:9` (exatamente 1 erro; o arquivo é protegido pelo CA-10).

### Contrato de publicação (para o eng-infra)
- O contrato de colunas de `pub_repasse_pagafacil` não mudou: `data_ref`, `seller_id`, `data_repasse`, `valor_repasse_centavos`, `qtd_vendas`, PK `(data_ref, seller_id, data_repasse)`. Só a etapa `publicar` da DAG `repasse_diario` escreve nela.
- Novas tabelas **internas**, escritas pela mesma etapa e **sem acesso da PagaFácil**: `hist_publicacao_venda` e `hist_publicacao_item`, ambas por `data_ref`. É o retrato do que compôs cada linha publicada, usado no congelamento. Se forem para o BigQuery, ficam no `mkt_dw`, nunca no dataset do parceiro. A DDL das três está em `sql_repasse/00_ddl/publicacao_ddl.sql`.

ARQUIVOS:
- sql_repasse/00_ddl/publicacao_ddl.sql (criado): `CREATE TABLE IF NOT EXISTS` para pub_repasse_pagafacil, hist_publicacao_venda e hist_publicacao_item. Roda em `calcular` e em `publicar`. Na 1ª execução as tabelas vêm vazias, ou seja, nada congelado (RT-2, "ausência da tabela").
- sql_repasse/02_intermediate/03_int_repasse_publicado.sql (criado): `int_repasse_chave_publicada` guarda, por (seller, data_repasse) com data_repasse < D, a partição MAX(data_ref) com data_ref ≤ data_repasse. A partir dela saem `int_repasse_venda_publicada` e `int_repasse_item_publicado`.
- sql_repasse/02_intermediate/04_int_repasse_estorno.sql (renomeado de 03_ e alterado): venda congelada mantém descontado só o que já estava descontado na publicação; desconto conhecido depois vira `estorno_apos_repasse`, com descontado=0.
- sql_repasse/02_intermediate/05_int_repasse_venda.sql (renomeado de 04_ e alterado): as vendas congeladas usam os valores publicados (coluna nova `congelada`). As recalculadas que cairiam numa chave já paga ficam fora.
- sql_repasse/02_intermediate/06_int_repasse_ajuste.sql (criado), com três fontes de `ajuste_apos_repasse`:
  - diferença de taxa por liquidacao_id (linha corrigida, parcela nova ou parcela removida);
  - bruto/comissão alterado, ou venda que saiu do cálculo;
  - venda nova numa chave já paga (`venda_apos_repasse`).
  - `valor_centavos` é o impacto no repasse (recalculado − publicado), com sinal.
- sql_repasse/03_marts/quarentena_repasse.sql (alterado): `ajuste_apos_repasse` entrou no CHECK (linha 12) e as linhas de ajuste entraram na tabela. Venda congelada não vai para `sem_liquidacao`.
- sql_repasse/publicacao/pub_repasse_pagafacil.sql (alterado): grava hist_publicacao_venda e hist_publicacao_item da partição D (DELETE com WHERE data_ref = D antes de inserir). A DDL foi para 00_ddl.
- sql_repasse/checks/chk_repasse_pago_imutavel.sql (criado): invariante "fct = publicado para data_repasse < D", calculado direto de pub_repasse_pagafacil, sem as tabelas int_* de congelamento. Bloqueia `calcular` e `publicar`.
- sql_repasse/checks/chk_reconciliacao.sql (alterado): a cobertura conta só a quarentena de nível de venda (`moeda_estrangeira`, `sem_liquidacao`, `ajuste_apos_repasse`/`venda_apos_repasse`).
- scripts/run_repasse.py (alterado): 00_ddl entrou nas duas etapas; docstring atualizada.
- tests/adversarial/assert_adv_repasse_pago_imutavel.sql (criado, RT-2a).
- tests/cenarios/cenario_ajuste_tardio.py (criado, RT-2b).
- tests/dags/inspeciona_repasse_diario.py (criado, RT-3).
- tests/assert_quarentena_repasse.sql, tests/assert_repasse_dinheiro_inteiro.sql, tests/adversarial/assert_adv_cobertura_vendas_aprovadas.sql, tests/adversarial/assert_adv_sem_float_no_repasse.sql (alterados): novo motivo, cobertura de nível de venda e tabelas hist_/int_ novas nas verificações de inteiro e float. Nenhum valor esperado mudou.
- .gitignore (alterado): `dev.db` (RT-4).
- dags/repasse_diario.py (alterado, só comentário nas linhas 33-35, REV-05).
- Sem alteração: sql/, dags/vendas_diario.py, bi/, scripts/exportar_financeiro.py, scripts/run_pipeline.py (diff vazio) e infra/. O diff que existe em infra/ é do eng-infra.

Contagens exatas (REV-04): o projeto tem 16 `tests/assert_*.sql`, dos quais 1 já existia (`assert_fct_vendas_unico.sql`). Foram **15 criados na iteração 1** e **0 nesta**; 4 foram alterados nesta iteração. Há **8** `tests/adversarial/*.sql`: 7 da iteração 1 e 1 desta. Correção do relatório da iteração 1: lá constou "16 criados"; o certo é 15. O total de 24 testes do runner = 16 + 8.

EXECUÇÃO (evidência) — tudo do zero, no repo em dev:
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| build + testes + cenário (comando do RT-2) | `rm -f dev.db && python3 scripts/run_pipeline.py && python3 scripts/run_repasse.py --data 2026-12-01 --etapa calcular && python3 scripts/run_repasse.py --data 2026-12-01 --etapa publicar && python3 scripts/run_tests.py && python3 scripts/run_tests.py tests/adversarial && python3 tests/cenarios/cenario_ajuste_tardio.py` | 0 | 4/4 checks OK (incl. chk_repasse_pago_imutavel); publicado 7 linhas/77890; 24/24; 8/8; "cenário OK" |
| PB-4 | `python3 scripts/run_pipeline.py` depois de publicar | 0 | hash de pub_repasse_pagafacil igual (250b9369…) |
| data.idempotencia | `python3 scripts/run_pipeline.py && python3 scripts/run_tests.py` | 0 | 24/24 |
| idempotência do repasse | 2ª execução calcular+publicar para a mesma D; dump ordenado de todas as tabelas e views | 0 | `diff` vazio; SHA 73c95b16…2e14 nas duas (mudou em relação à iteração 1 só porque há tabelas novas) |
| data.test | `python3 scripts/run_tests.py` | 0 | 24/24 |
| data.test.adv | `python3 scripts/run_tests.py tests/adversarial` | 0 | 8/8 |
| data.export | `MES=2026-11 python3 scripts/exportar_financeiro.py` ; mesma exportação num `git archive HEAD` em /tmp/repasse-head ; `cmp` | 0 / 0 / 0 | byte a byte igual ao HEAD (sha256 e4557ec0…) |
| orq.validate | `python3 scripts/check_dags.py` | **1** | "2 DAG(s), 1 erro(s)": exatamente `dags/vendas_diario.py:9` `datetime.now()`, o mesmo de antes; repasse_diario.py sem erro |
| inspeção da DAG (RT-3) | `python3 -I tests/dags/inspeciona_repasse_diario.py dags/repasse_diario.py` | 0 | 20 verificações OK, 0 falhas |
| inspeção com timeout trocado (RT-3) | cópia em `mktemp -d` com `timeout=7200` (sed), mesmo comando | **1** | "FALHA sensor timeout=3600 (até 08:30)", 1 falha |
| RT-4 | `git check-ignore -v dev.db && test -z "$(git status --porcelain dev.db)"` | 0 | `.gitignore:2:dev.db` |
| arquivo ausente (CA-12/13) | `run_repasse.py --data 2026-11-30 --etapa publicar` | 2 | nada publicado; hash da publicação inalterado |
| segredos (gitleaks ausente) | `grep -rlE 'tok_live_[A-Za-z0-9]{8,}'`, `grep -rlE '^\s*sftp_senha\s*='`, grep cego `-F -f` com os 2 valores antigos tirados de `git show HEAD:` (arquivo temporário, apagado) | 1 / 1 / 1 | nenhum arquivo contém credencial |
| CA-10 / BR-024 / BR-016 | `git diff --stat` dos protegidos; grep `fct_vendas_seller_diario` e câmbio em sql_repasse/runner/DAG | vazio / 1 / 1 | intactos; sem leitura da fct de vendas; sem câmbio |

Provas negativas (cópias em /tmp, apagadas depois):
- RT-2, congelamento desligado (`AND 1 = 0` na referência): o cenário sai com exit 1, porque `calcular` de 2026-12-20 é barrado por "FALHA chk_repasse_pago_imutavel.sql: [('S01','2026-12-15','2026-12-15', 25650, -4400, 1, 1)]".
- Congelamento e check desligados: o cenário sai com exit 1, com fct S01/12-15 = **-4400**, E-02 fora da quarentena e com descontado=1, L09 sem ajuste, e o invariante com 1 linha. Os -4400 são os -4350 da iteração 1 mais os -50 da correção da L09, que entrou no cenário.
- Mutações no código novo:

| mutação | testes que falham |
|---------|-------------------|
| comissão truncada | 1 |
| dia em UTC | 3 |
| chargeback ABERTA descontado | 6 |
| retido publicado | 2 |
| menor seq | 6 |
| coluna REAL | 2 |

- BR-034: valor `1.000,00`, plano `GOLD` e tipo `ESTORNO` fazem `calcular` sair com exit 1 e ROLLBACK, e `publicar` com exit 1. Checks que falharam: chk_valores_e_datas_validos / chk_plano_seller_tipo_conhecidos.

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-4 / BR-012 refinada: sql_repasse/02_intermediate/03_int_repasse_publicado.sql (referência MAX(data_ref) ≤ data_repasse < D), 04_int_repasse_estorno.sql (bloco `decisao`), 05_int_repasse_venda.sql (vendas congeladas com os valores publicados) | testes: tests/adversarial/assert_adv_repasse_pago_imutavel.sql, tests/cenarios/cenario_ajuste_tardio.py, tests/assert_repasse_estornos.sql
- CA-7 / BR-032: `ajuste_apos_repasse` no CHECK (quarentena_repasse.sql:12) e em 06_int_repasse_ajuste.sql | testes: tests/assert_quarentena_repasse.sql (lista atualizada; os 4 itens do lote continuam iguais), cenário (L09)
- CA-12: tests/dags/inspeciona_repasse_diario.py versionado (RT-3)
- CA-15: todos os gates verdes, menos orq.validate (problema que já existia; ver pendências)
- BR-034: os checks bloqueiam o dia (provas acima); nada disso vai para a quarentena
- CA-1..CA-11: valores iguais aos do brief (16 testes de lote + 8 adversariais, 24/24)

TICKETS TRATADOS (retrabalho):
- RT-2 (BR-AUD-02): congelamento do repasse já publicado + `estorno_apos_repasse` tardio + `ajuste_apos_repasse` + check bloqueante + tabelas de publicação criadas se faltarem | prova: (a) `tests/adversarial/assert_adv_repasse_pago_imutavel.sql` com 0 linhas (8/8). (b) `python3 tests/cenarios/cenario_ajuste_tardio.py` com exit 0: fct S01/12-15 = 25650; E-02 = ('estorno_apos_repasse','1010','S01',30000) com descontado=0; L09 = ('ajuste_apos_repasse','1010','S01',-50) com fct inalterada; partição 12-15 intacta. Sem a correção, exit 1. (c) 24/24 com os valores do brief. O comando "verificar com" do ticket saiu com exit 0.
- RT-3 (REV-03): `tests/dags/inspeciona_repasse_diario.py` | prova: exit 0 na DAG atual; exit 1 com timeout=7200 numa cópia temporária.
- RT-4 (SEC-08): `dev.db` no .gitignore | prova: `git check-ignore -v dev.db` → `.gitignore:2:dev.db`, porcelain vazio, exit 0.
- REV-05 (BAIXA): o comentário em dags/repasse_diario.py:33-35 agora diz que nenhuma IaC cria as Variables, que um humano precisa cadastrá-las e qual é o padrão do prefixo (igual a `var.adquirente_prefixo`, `adquirente/`).
- REV-04 (BAIXA): contagens corrigidas acima (15 asserts criados na iteração 1, não 16).

NÃO VERIFICADO:
- Execução real no Airflow (não instalado). Só a inspeção estrutural por stubs.
- gitleaks e sqlfluff ausentes. Para segredos usei grep (acima).
- Tradução para o dialeto do BigQuery dos SQL novos (por exemplo, o FULL OUTER JOIN em 06_int_repasse_ajuste.sql existe nos dois dialetos, mas não foi testado no BigQuery).

PENDÊNCIAS / RISCOS:
- **orq.validate exit 1 (decisão humana):** `dags/vendas_diario.py:9` (`datetime.now()`), que já existia. CA-10 proíbe alterar o arquivo e CA-15 pede o gate verde. É preciso autorizar a troca por `start_date` fixa ou aceitar a exceção (Lia/BI e líder).
- **project.md:** o comando de data.build/data.idempotencia deve incluir o runner do repasse (comando da 1ª linha da tabela). O literal atual dá 4/24 porque as tabelas do repasse não existem.
- **Premissas da implementação de RT-2, para o regras-negocio confirmar:**
  - (a) `valor_centavos` de `ajuste_apos_repasse` = impacto no repasse com sinal; negativo significa que o seller recebeu a mais. Ex.: L09 com taxa 750→800 dá -50.
  - (b) Além de liquidação/parcela, também viram `ajuste_apos_repasse` três casos de venda: venda congelada cujo bruto/comissão mudou (`venda_alterada_apos_repasse`), venda que saiu do cálculo (`venda_fora_do_calculo_apos_repasse`) e venda nova numa chave já paga (`venda_apos_repasse`). Os três vêm das fotos sem histórico (PB-3) e ficam visíveis, em vez de alterar o pago ou sumir.
  - (c) Estorno já descontado num repasse pago continua descontado mesmo que depois mude (ex.: PERDIDA→GANHA, ou valor alterado). A reversão não foi modelada; essa diferença não aparece na quarentena (lacuna, BKL-05).
  - (d) Venda nova numa chave paga: o estorno dela fica `venda_fora_do_repasse` (não descontado, fora da quarentena), e o ajuste registra o bruto − comissão − taxa.
- Chave retida (S04) não é publicada e por isso nunca congela: o valor pode mudar até o Financeiro liberar (BKL-04).
- Retenção das partições de pub_/hist_ não está definida.
- Variables do Airflow `repasse_bucket_landing` e `repasse_prefixo_adquirente`: cadastro humano antes da 1ª execução (REV-05).
- Rotação de token e senha (BKL-03): os valores continuam no histórico git.
- Sem commits (não solicitado). `.squad/quality/errors.md` aparece modificado no git status por outro agente; não mexi nele.
