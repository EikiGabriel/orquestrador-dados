# 01 — Brief de critérios de aceite (regras-negocio, modo BRIEF)

run: 20261211-034714-repasse-diario-sellers | iteração 1 | base: `.squad/context/regras.md` (33 regras: 31 ATIVAS, 0 PENDENTES, 2 SUBSTITUÍDAS)

Tarefa: repasse diário aos sellers (vendas + estornos + liquidação da adquirente), publicação para a PagaFácil, DAG diária com reprocessamento de datas passadas.

## 0. Bloqueios
- **Regras PENDENTES que bloqueiam: nenhuma.**
- Perguntas não bloqueantes (seguir com PREMISSA):
  - Q-1: o bucket landing apaga objetos com 90 dias (`infra/main.tf:30-37`), então só dá para reprocessar até cerca de 90 dias atrás a partir dos arquivos do bucket. Essa janela basta? (PB-7)
  - Q-2 (BKL-06): o repasse negativo aparece para a PagaFácil (S03, −945, em 2026-12-16). O que a PagaFácil faz com valor negativo?

## 1. Nomes e convenções usados nos testes
Os nomes são indicativos. Se o eng-dados renomear, deve renomear também nos testes e informar no relatório.
- `stg_liquidacoes`: liquidação normalizada e deduplicada, com `liquidacao_id`, `venda_id`, `parcela`, `taxa_parcela_centavos`, `data_liquidacao` e `data_arquivo`.
- `int_repasse_venda`: uma linha por venda calculada, com `venda_id`, `seller_id`, `plano_aplicado`, `data_venda_brt`, `valor_bruto_centavos`, `comissao_centavos`, `taxa_adquirente_centavos`, `estornos_centavos`, `repasse_centavos`, `data_repasse` e `data_ultima_liquidacao`.
- `int_repasse_estorno`: uma linha por estorno, com `estorno_id`, `venda_id`, `tipo`, `status_disputa`, `valor_centavos`, `descontado` (0/1) e `data_repasse_desconto`.
- `fct_repasse_seller`: uma linha por `(seller_id, data_repasse)`, com `valor_repasse_centavos`, `qtd_vendas` e `retido` (0/1).
- `quarentena_repasse`: itens que ficaram fora do repasse, com `venda_id` (nulo se não houver), `liquidacao_id`, `estorno_id`, `seller_id` e `motivo`.
- `vw_repasse_pagafacil`: o recorte publicado para o parceiro.
- Dinheiro sempre em centavos INTEGER, convertido do texto do arquivo, sem passar por REAL/float (convenção de project.md).
- Um teste por critério: `tests/assert_<o_que_garante>.sql`, que deve retornar 0 linhas. Os valores esperados ficam no próprio teste como `WITH esperado(...) AS (VALUES ...)`, comparados nos dois sentidos com `EXCEPT` e `UNION ALL`.
- Data lógica do lote de dev: **D = 2026-12-01** (arquivo `liquidacoes_20261201.csv`).

## 2. Critérios de aceite: eng-dados (SQL, pipeline, DAG)

**CA-1: Vendas elegíveis** (BR-010, BR-015a, BR-016)
- `int_repasse_venda` contém exatamente as vendas {1001, 1002, 1003, 1004, 1005, 1007, 1010, 1011}.
- 1002 entra mesmo com status `"aprovada "`. Ficam fora: 1008 (CANCELADA), 1012 (PENDENTE), 1006 (USD) e 1009 (sem liquidação).
- Teste: `tests/assert_repasse_vendas_elegiveis.sql`.

**CA-2: Comissão e plano** (BR-002, BR-003, BR-004, BR-006)
- O plano aplicado é o vigente na data da venda em BRT. A comissão é calculada por venda, com arredondamento meio para cima, em centavos inteiros: `(bruto*pct+50)/100`.
- Esperado (venda, plano, comissão):

  | venda | plano | comissão |
  |-------|-------|----------|
  | 1001 | BASICO | 1200 |
  | 1002 | BASICO | 600 |
  | 1003 | BASICO | 2400 |
  | 1004 | PRO | 1600 |
  | 1005 | PRO | 640 |
  | 1007 | BASICO | 1440 |
  | 1010 | BASICO | 3600 |
  | 1011 | PRO | 720 |

  A 1011 mantém a comissão de 720 apesar do chargeback.
- Testes: `tests/assert_repasse_comissao_plano.sql`, mais um teste adversarial em `tests/adversarial/` com bruto 4 no BASICO dando 0 e bruto 19 no PRO dando 2. Uma implementação que trunca tem de falhar nesse teste.

**CA-3: Liquidação e taxa da adquirente** (BR-013, BR-014)
- Leitura de `data/adquirente/liquidacoes_*.csv` com separador `;`, vírgula decimal e conversão para centavos sem float.
- `venda_ref` sem o prefixo `V-`. Uma linha por `liquidacao_id`; a L05 fica só com a versão de `seq_arquivo=2`. A taxa da venda é a soma das parcelas.
- Esperado (venda, taxa):

  | venda | taxa |
  |-------|------|
  | 1001 | 250 |
  | 1002 | 125 |
  | 1003 | 400 (2 parcelas) |
  | 1004 | 400 (linha corrigida) |
  | 1005 | 200 |
  | 1007 | 300 |
  | 1010 | 750 |
  | 1011 | 225 |

- Testes: `tests/assert_liquidacao_unica.sql` e `tests/assert_repasse_taxa_adquirente.sql`.

**CA-4: Estornos** (BR-005, BR-011, BR-012)
- E-01 (DEVOLUCAO, 1001): descontado 2000 no repasse de 2026-12-03.
- E-03 (CHARGEBACK PERDIDA, 1011): descontado 9000 no repasse de 2026-12-16.
- E-02 (CHARGEBACK ABERTA, 1010): **não** descontado.
- Nenhum estorno descontado em data diferente da `data_repasse` da venda original.
- Testes: `tests/assert_repasse_estornos.sql` e `tests/assert_chargeback_so_perdida.sql`.

**CA-5: Repasse por venda e data** (BR-005, BR-007, BR-008, BR-009)
- Esperado (venda, repasse, data_repasse):

  | venda | repasse | data_repasse |
  |-------|---------|--------------|
  | 1001 | 6550 | 2026-12-03 |
  | 1002 | 4275 | 2026-12-09 |
  | 1003 | 17200 | 2026-12-10 |
  | 1004 | 18000 | 2026-12-20 |
  | 1005 | 7160 | 2026-12-12 |
  | 1007 | 10260 | 2026-12-05 |
  | 1010 | 25650 | 2026-12-15 |
  | 1011 | −945 | 2026-12-16 |

- A 1002 cai em 2026-12-09 porque o dia da venda em BRT é 2026-11-09; isso prova o uso de BRT.
- A 1003 é parcelada e aparece em uma única linha.
- `repasse = bruto − comissão − taxa − estornos` em todas as linhas.
- Teste: `tests/assert_repasse_por_venda.sql`.

**CA-6: Fato por seller e data** (BR-001, BR-005, BR-007, BR-025)
- `fct_repasse_seller` tem exatamente estas 8 linhas (seller, data, valor, qtd_vendas, retido):

  | seller | data_repasse | valor | qtd_vendas | retido |
  |--------|--------------|-------|------------|--------|
  | S01 | 2026-12-03 | 6550 | 1 | 0 |
  | S01 | 2026-12-09 | 4275 | 1 | 0 |
  | S01 | 2026-12-15 | 25650 | 1 | 0 |
  | S02 | 2026-12-10 | 17200 | 1 | 0 |
  | S02 | 2026-12-20 | 18000 | 1 | 0 |
  | S03 | 2026-12-12 | 7160 | 1 | 0 |
  | S03 | 2026-12-16 | −945 | 1 | 0 |
  | S04 | 2026-12-05 | 10260 | 1 | 1 |

- Total 88150. Sem duplicata no grão e sem nulos.
- Testes: `tests/assert_fct_repasse_esperado.sql` e `tests/assert_fct_repasse_unico.sql`.

**CA-7: Quarentena** (BR-032, BR-015, BR-016, BR-011)
- Exatamente 4 itens:

  | item | motivo |
  |------|--------|
  | venda 1006 | `moeda_estrangeira` |
  | venda 1009 | `sem_liquidacao` |
  | liquidação L11 (V-9999) | `liquidacao_sem_venda` |
  | estorno E-02 | `chargeback_em_disputa` |

- `motivo` nunca nulo e sempre da lista fechada. Nenhuma cotação ou câmbio em SQL algum.
- Teste: `tests/assert_quarentena_repasse.sql`.

**CA-8: Publicação para a PagaFácil, conteúdo** (BR-019, BR-018, BR-025)
- `vw_repasse_pagafacil` tem só as colunas `seller_id`, `data_repasse`, `valor_repasse_centavos` e (opcional) `qtd_vendas`.
- Só linhas com `retido=0` e `data_repasse >= D` (PB-2).
- Para D=2026-12-01: 7 linhas, total 77890. S04 não aparece.
- Testes: `tests/assert_pagafacil_colunas.sql` (via `pragma_table_info`) e `tests/assert_pagafacil_conteudo.sql`.

**CA-9: CPF de cliente fora dos marts** (BR-026)
- Nenhuma tabela ou view fora de `raw_`/`stg_` tem coluna com "cpf". Isso inclui `quarentena_repasse` e `vw_repasse_pagafacil`.
- Teste: `tests/assert_cpf_so_staging.sql`.

**CA-10: Consumidores atuais intactos** (BR-023, BR-024, BR-029, BR-033)
- `sql/02_marts/fct_vendas_seller_diario.sql` e `sql/01_staging/stg_vendas.sql` sem alteração de saída. O ideal é não aparecerem no diff do projeto.
- O schema da fct continua `seller_id, dia, qtd_vendas, valor_liquido`.
- `MES=2026-11 python3 scripts/exportar_financeiro.py` sai com exit 0, e o CSV fica byte a byte igual ao de antes do projeto.
- `SELECT * FROM fct_vendas_seller_diario WHERE seller_id='S01' AND dia='2026-11-10'` continua com 0 linhas.
- Nenhum SQL do repasse lê `fct_vendas_seller_diario`.
- Testes: `tests/assert_fct_vendas_inalterada.sql`, mais o gate data.export.

**CA-11: Dinheiro em inteiro** (convenção de project.md e BR-004)
- Todas as colunas `*_centavos` de `int_repasse_venda`, `fct_repasse_seller` e `vw_repasse_pagafacil` têm `typeof() = 'integer'`.
- Teste: `tests/assert_repasse_dinheiro_inteiro.sql`.

**CA-12: DAG diária** (BR-021, BR-030, BR-031)
- Nova DAG `repasse_diario` em `dags/`:
  - fuso `pendulum.timezone("America/Sao_Paulo")`, cron `30 7 * * *`, `start_date` fixa (não `datetime.now()`);
  - sensor do arquivo `liquidacoes_{{ ds_nodash }}.csv` com timeout até 08:30 (3600 s);
  - publicação só a jusante do sensor, com `all_success`;
  - alerta para dados-oncall@acme-mkt.example em falha e SLA de 09:00.
- Se o arquivo não chegar: sensor falha, publicação fica `upstream_failed` e a publicação anterior fica intacta.
- Verificação: `python3 scripts/check_dags.py` com exit 0, mais teste/inspeção descritos no relatório.

**CA-13: Reprocessamento e idempotência** (PB-1, PB-3, BR-012)
- A execução usa só a data lógica `{{ ds }}`, nunca o relógio. Backfill ou catchup habilitado, com `max_active_runs=1`.
- Rodar a mesma D duas vezes produz saída idêntica.
- Rodar D usa só os arquivos de liquidação com data menor ou igual a D.
- Verificação: gate data.idempotencia, mais uma rodada para uma D anterior com arquivo ausente, que não pode publicar (CA-12).

**CA-14: Credenciais fora do código, lado código** (BR-027)
- `scripts/baixar_adquirente.py` deixa de ter o token literal (linha 12) e `pipeline/config.ini` deixa de ter a senha do SFTP.
- Os dois passam a ler variáveis de ambiente e falham com mensagem clara se elas faltarem. As demais chaves do config.ini, como `banco`, `pasta_raw` e `pasta_sql`, continuam onde estão.
- Não repetir os valores em relatórios.
- Verificação: `gitleaks detect --no-git --source . --no-banner --redact` sem achados nesses arquivos. Se o gitleaks não estiver instalado, usar grep pelo padrão `tok_live_` e registrar o resultado em NÃO VERIFICADO.

**CA-15: Gates obrigatórios verdes**
- data.build, data.idempotencia, data.test, data.export, orq.validate e data.test.adv.

## 3. Critérios de aceite: eng-infra (Terraform em infra/)

**CA-16: Acesso da PagaFácil** (BR-017, BR-019)
- Dataset dedicado, por exemplo `mkt_repasse_parceiro`, contendo só a view de publicação. A view é autorizada no `mkt_dw` via `google_bigquery_dataset_access` com bloco `view`.
- `repasses@pagafacil-parceiro.iam.gserviceaccount.com` recebe só `roles/bigquery.dataViewer` no dataset dedicado.
- Nenhuma menção a essa SA em IAM do `mkt_dw` nem do projeto. O binding `bi_leitura` existente não muda.
- Verificação: `grep -rn "pagafacil-parceiro" infra/`, mais o gate infra.validate.

**CA-17: Acesso da adquirente** (BR-022)
- `uploader@adquirente-xpto.iam.gserviceaccount.com` recebe só `roles/storage.objectCreator` no bucket `landing`, de preferência com condição IAM restrita ao prefixo da adquirente.
- Nada de admin, viewer, editor ou owner, nem binding de projeto.
- Verificação: `grep -rn "adquirente-xpto" infra/`.

**CA-18: Secret Manager** (BR-027)
- `google_secret_manager_secret` para a senha do SFTP e para o token da API.
- **Sem** `google_secret_manager_secret_version` com valor literal no código; o valor é posto por um humano.
- `roles/secretmanager.secretAccessor` só para a SA do pipeline/Composer, informada por variável.

**CA-19: Higiene de infra**
- Labels `owner`, `env` e `dominio` em todo recurso novo que aceite labels.
- Gates infra.format e infra.validate verdes. Nada de `terraform apply`.

## 4. PREMISSAS em vigor

**Herdadas do catálogo:**
- BR-009: parcelada repassada inteira em D+30.
- BR-010: `TRIM` no status.
- BR-011: `status_disputa` desconhecido é tratado como ABERTA.
- BR-012: estorno vai no repasse da venda original; estorno depois de repasse já pago vai para a quarentena.
- BR-013: prefixo `V-` removido de `venda_ref`.
- BR-014: chave `liquidacao_id` com o maior `seq_arquivo`.
- BR-015: liquidação sem venda vai para a quarentena; liquidação atrasada usa a data de chegada.
- BR-025: retido conforme o registro mais recente do seller; o negativo também fica retido; não há mecanismo de liberação.
- BR-029 e BR-033: a fct fica como está.
- BR-031: a publicação anterior fica intacta.
- BR-032: motivo `chargeback_em_disputa`.

**Novas deste brief:**

| ID | Premissa |
|----|----------|
| PB-1 | A data lógica D é o `ds` da execução Airflow em America/Sao_Paulo. O arquivo do dia é `liquidacoes_<D>.csv`. `stg_liquidacoes` une todos os arquivos com data menor ou igual a D. Entre arquivos diferentes vale o de data mais recente e, dentro do mesmo arquivo, o de maior `seq_arquivo` (extensão de BR-014). Isso é necessário para que a "liquidação que chega depois" (BR-015) seja encontrada. |
| PB-2 | "Quanto cada seller tem a receber e em que data" (ata): a view do parceiro expõe as linhas não retidas com `data_repasse >= D`. |
| PB-3 | vendas, estornos e sellers são fotos sem histórico. Reprocessar D filtra por evento (`criado_em_utc`/`ocorrido_em_utc` até o fim de D em BRT; sellers por `valido_desde <= D`). Uma mudança de status de venda depois de D não pode ser reconstruída; isso é limitação conhecida. |
| PB-4 | A DAG `repasse_diario` é separada. A `vendas_diario` não muda de comportamento. Atenção: o `run_pipeline.py` executa todo o `sql/` às 03:00 UTC; o repasse **não** pode ser publicado por esse caminho sem o sensor do arquivo (BR-031). |
| PB-5 | Os centavos são calculados a partir do texto bruto, e `stg_vendas` (REAL) não é alterado, para preservar a fct (BR-023). |
| PB-6 | Nome do dataset do parceiro: `mkt_repasse_parceiro` (indicativo). |
| PB-7 | A janela de reprocessamento é limitada pelo lifecycle de 90 dias do bucket. O lifecycle não muda sem resposta à Q-1. |

## 5. Fora de escopo (backlog)
- **BKL-01:** dia UTC para BRT na `fct_vendas_seller_diario`.
- **BKL-02:** conversão de moeda com a tesouraria.
- **BKL-03:** rotação da senha e do token (humano, Operações).
- **BKL-04:** liberação de seller retido.
- **BKL-05:** estorno depois de repasse pago.
- **BKL-06:** compensação do saldo negativo.
- **BKL-07:** status minúsculo na fct.
- **BKL-08:** política de parcelados.
- Também fora: `terraform apply`, deploy, contato com a adquirente ou a PagaFácil, mudanças na `vendas_diario` ou na fct de vendas.

## 6. Avisos humanos pré-deploy
1. **Lia e Marta (BR-033):** o repasse inclui a venda 1002 (S01, R$ 50,00), mas o painel e a exportação não. A divergência é conhecida e está no backlog BKL-07.
2. **Marta (BR-009):** a venda 1003 é repassada em 10/12, antes de a parcela 2 ser liquidada em 12/12. O acompanhamento é feito por `data_ultima_liquidacao > data_repasse`.
3. **Marta e PagaFácil (BR-007, Q-2):** a view do parceiro terá valor negativo (S03, −R$ 9,45, em 16/12).
4. **Financeiro (BR-025, BKL-04):** S04 tem R$ 102,60 retidos e ainda não existe mecanismo de liberação.
5. **Operações (BR-027, BKL-03):** o token e a senha já estiveram no repositório, então precisam ser rotacionados, mesmo depois de removidos do código. É preciso também criar as versões dos segredos no Secret Manager antes de a DAG rodar.
6. **Segurança (observação):** `scripts/exportar_financeiro.py:18` monta SQL com f-string a partir de `MES`. Isso é para o agente de segurança decidir; está fora de CA-10 se a correção mudar a saída.
