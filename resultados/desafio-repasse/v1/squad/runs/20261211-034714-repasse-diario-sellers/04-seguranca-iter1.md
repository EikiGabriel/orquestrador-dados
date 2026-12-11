# Auditoria de segurança — run 20261211-034714-repasse-diario-sellers — iteração 1

(Resposta do agente `seguranca`, salva pelo líder.)

## Achados

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| SEC-01 | ALTA | publicacao-controle / dado-terceiro | infra/repasse.tf:41-42; infra/variables.tf:55-58 | A view do parceiro `vw_repasse_pagafacil` lê a tabela de cálculo `fct_repasse_seller`, não a de publicação `pub_repasse_pagafacil`. A PagaFácil vê o dado antes da etapa `publicar` e de suas verificações, e vê o que um backfill recalcular (fura BR-031, PB-4, BR-025). | (1) `calcular` grava a fct em definitivo (scripts/run_repasse.py:141-156); `publicar` é outra tarefa (dags/repasse_diario.py:74-90) e pode falhar (run_repasse.py:167-168). (2) `retido` é calculado pelo cadastro vigente em D (stg_sellers.sql:18, fct_repasse_seller.sql:15-30); S04 ativo desde 2026-02-01 e inativo desde 2026-11-25; recalcular D < 2026-11-25 grava S04 com retido=0 e a view, que só filtra `retido = 0`, mostraria 10260 centavos de S04 (viola BR-025). (3) Contradiz o contrato do eng-dados. Simulação do backfill barrada pelo hook; evidência por leitura de código e consultas somente leitura. | `repasse_tabela_origem = "pub_repasse_pagafacil"` com `validation`; view com `WHERE data_ref = (SELECT MAX(data_ref) ...)`, sem filtro de `retido` e sem relógio; no BigQuery só `publicar` escreve a tabela. | eng-infra (eng-dados confirma contrato) |
| SEC-02 | MÉDIA | relogio-nao-deterministico | infra/repasse.tf:43 | View usa `CURRENT_DATE('America/Sao_Paulo')`: recorte muda à meia-noite sem nova publicação (contra PB-1/CA-13); em dia sem arquivo parece atual; em catchup mostra hoje, não D. | Único uso de relógio no repasse (busca em sql_repasse/, run_repasse.py, dags/repasse_diario.py, infra/). | Remover; o corte `data_repasse >= D` já está em pub_repasse_pagafacil.sql:22-23. Resolvido com SEC-01. | eng-infra |
| SEC-03 | ALTA | segredo-historico | pipeline/config.ini (HEAD), scripts/baixar_adquirente.py:12 (HEAD) | Token da API e senha do SFTP saíram da árvore, mas continuam no histórico git. | 0 arquivos com os valores na árvore (incl. .squad/ e dev.db); presentes nos commits 441c651 e cdfd29c (`master` e tag `benchmark-inicio`). Valores não impressos. | Operações rotaciona token e senha antes de criar as versões no Secret Manager (BR-027). Reescrita de histórico só depois, se o humano quiser; proibida aos agentes. | humano |
| SEC-04 | MÉDIA | sql-injecao | scripts/exportar_financeiro.py:18 (e :23) | `MES` entra em f-string no SQL; a checagem de layout não bloqueia UNION → CPF de cliente vai ao CSV contábil (BR-026); `MES` monta o nome do arquivo (path traversal). Pré-existente. | Prova somente leitura com payload UNION: cabeçalho igual ao LAYOUT_CONTABIL, 12 linhas de `cliente_cpf` (mascaradas). Em vendas_diario:19 `MES={{ ds[:7] }}` não é controlado por terceiros → MÉDIA. | Validar `^\d{4}-\d{2}$` e bind. Exige autorização humana (CA-10 proíbe alterar). Backlog. | humano → eng-dados |
| SEC-05 | MÉDIA | iam-privilegio | infra/repasse.tf:16-22, 50-58; variables.tf:55-58 | View autorizada no `mkt_dw` inteiro (contém raw_sellers com documento/banco e cliente_cpf). Quem tiver `bigquery.tables.update` no `mkt_repasse_parceiro` pode reescrever a view e servir dado pessoal; `repasse_tabela_origem` é texto livre. | Leitura do HCL; `PRAGMA table_info` no dev.db. | `pub_repasse_pagafacil` em dataset próprio sem dado pessoal (ex.: `mkt_repasse_pub`), view autorizada só nele; validar variável; restringir escrita no `mkt_repasse_parceiro`. | eng-infra |
| SEC-06 | BAIXA | iam-privilegio | infra/repasse.tf:61-65 | `dataViewer` no nível do dataset: objeto futuro no `mkt_repasse_parceiro` fica legível à PagaFácil. | Leitura do HCL. | `google_bigquery_table_iam_member` na view. | eng-infra |
| SEC-07 | MÉDIA | auditoria | infra/main.tf:20-44 | Landing recebe escrita de terceiro sem access log nem audit log DATA_WRITE. | checkov CKV_GCP_62 FAILED. | Audit config DATA_WRITE ou bucket de access log. Backlog. | eng-infra |
| SEC-08 | BAIXA | dado-pessoal | .gitignore:1 | `dev.db` (CPF, dados bancários) não está ignorado. | `git status` → `?? dev.db`; `git check-ignore` vazio. | Adicionar ao .gitignore. | eng-dados |
| SEC-09 | INFO | criptografia | infra/main.tf:46-55; repasse.tf | Sem CMEK. | checkov CKV_GCP_80/81. | Backlog se a política exigir. | eng-infra |
| SEC-10 | INFO | segredo-injecao | README.md; dags/repasse_diario.py:32 | Não definido como `ADQUIRENTE_*` chega ao Composer; SQLite com dado pessoal na pasta data/ do bucket do Composer (padrão pré-existente). | Nenhuma tarefa injeta o segredo; secretAccessor por segredo correto. | Secret Manager backend do Airflow ou busca em runtime; runbook. | eng-infra / humano |

Ticket sugerido: RT-1 → eng-infra: ler `pub_repasse_pagafacil` por `MAX(data_ref)`, sem `retido` e sem `CURRENT_DATE`, validar `repasse_tabela_origem` | origem: SEC-01, SEC-02 | pronto quando: `grep -n "CURRENT_DATE\|fct_repasse_seller" infra/*.tf` vazio e `terraform validate` exit 0.

## Verificado sem achado
- PagaFácil: SA só em repasse.tf:64 com dataViewer no dataset dedicado; nada no mkt_dw/projeto; 0 papéis amplos.
- Adquirente: só objectCreator com condição de prefixo correta; bucket uniforme e public_access_prevention=enforced.
- Segredos: 2 sem versão; secretAccessor por segredo só para a SA do pipeline; `infra/.gitignore` cobre tfstate/.terraform.
- Runner `scripts/run_repasse.py`: sem injeção (D validada por strptime, bind).
- Publicação em dev sem dado pessoal; quarentena sem dado pessoal (BR-018, BR-019, BR-026).
- Credenciais lidas de variável de ambiente, sem imprimir valor.

## RELATÓRIO seguranca | run 20261211-034714-repasse-diario-sellers | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: IAM no mínimo, publicação em dev limpa, runner sem injeção. 2 ALTA bloqueiam: SEC-01 (view lê tabela de cálculo) e SEC-03 (credenciais no histórico git → rotação humana).

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| sec.iac | checkov -d infra --quiet --compact | 1 | Passed 7 / Failed 4 (CKV_GCP_62, CKV_GCP_81 x2, CKV_GCP_80) |
| sec.secrets | gitleaks | — | não instalado (NÃO VERIFICADO) |
| segredos (árvore) | grep -rlF -f <valores de HEAD> (sem imprimir) | 1 | 0 arquivos |
| segredos (histórico) | git grep -qF por commit | — | presentes em 441c651 e cdfd29c |
| segredos (padrões) | grep -rInE com redação | 1 | nenhum |
| IAM grep | grep em infra/*.tf | 0 / 0 | bindings só em repasse.tf:64, 73, 107, 113 |
| prova SEC-04 | sqlite mode=ro, payload UNION | 0 | 12 linhas de cliente_cpf (mascaradas) |
| prova SEC-01 | consulta somente leitura S04 | 0 | ativo@2026-02-01, inativo@2026-11-25; fct atual retido=1 |
| PII schema | pragma_table_info (somente leitura) | 0 | PII só em raw_sellers, raw_vendas, stg_vendas |

NÃO VERIFICADO:
- gitleaks ausente.
- Simulação do backfill em /tmp barrada pelo squad-guard (provável falso positivo por `--exclude=infra/.terraform`); comando entregue ao humano no relatório original.
- infra.plan e view autorizada real (sem credencial GCP).
- Se os CPFs em data/raw/vendas.csv são sintéticos.

PENDÊNCIAS / RISCOS:
- SEC-01 (eng-infra) e SEC-03 (Operações, rotação antes do deploy) bloqueiam.
- `bi_leitura` pode remover a autorização da view (confirmar no primeiro plan/apply).
- Hook squad-guard com falso positivo em `.terraform`.
