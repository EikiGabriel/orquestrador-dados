# Auditoria de segurança — run 20261211-034714-repasse-diario-sellers — iteração 2

(Resposta do agente `seguranca`, salva pelo líder.)

Nenhum ALTA corrigível por agente. Resolvidos: SEC-01, SEC-02, SEC-05, SEC-08. Único ALTA aberto: SEC-03 (dono humano, condição de deploy). Sem dado pessoal em pub_, hist_, quarentena e view; nenhuma tabela interna acessível à PagaFácil; WRITER da SA do pipeline só no `mkt_repasse_pub`; o cenário não toca dev.db nem data/ (hash antes/depois).

## Status dos achados anteriores
| ID | Sev | Status | Evidência |
|----|-----|--------|-----------|
| SEC-01 | ALTA | RESOLVIDO | View lê `pub_repasse_pagafacil` pelo recurso, `WHERE p.data_ref = (SELECT MAX(data_ref) ...)` (infra/repasse.tf:70-83); grep de fct/retido/repasse_tabela_origem vazio; backfill não muda a view |
| SEC-02 | MÉDIA | RESOLVIDO | grep CURRENT_DATE/CURRENT_TIMESTAMP em infra/*.tf vazio |
| SEC-03 | ALTA | ABERTO (humano, condição de deploy) | 0 arquivos na árvore; 2 commits (`master`, tag `benchmark-inicio`); rotação antes do Secret Manager e do deploy |
| SEC-04 | MÉDIA | ABERTO (backlog) | exportar_financeiro.py:18 inalterado (CA-10) |
| SEC-05 | MÉDIA | RESOLVIDO | authorized view só no `mkt_repasse_pub` (repasse.tf:88-96); nada no mkt_dw; variável removida |
| SEC-06 | BAIXA | ABERTO (recomendação) | dataViewer no nível do dataset (repasse.tf:107-111); hoje só a view |
| SEC-07 | MÉDIA | ABERTO (backlog) | landing sem access log (CKV_GCP_62) |
| SEC-08 | MÉDIA | RESOLVIDO | `git check-ignore -v dev.db` → `.gitignore:2:dev.db` |
| SEC-09 | INFO | ABERTO (backlog) | 6 falhas CMEK/access log no checkov |
| SEC-10 | INFO | ABERTO | injeção de `ADQUIRENTE_*` no Composer indefinida |

## Achados novos
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| SEC-11 | BAIXA | contrato-acesso | sql_repasse/00_ddl/publicacao_ddl.sql:16-42; infra/repasse.tf:100-104 | `hist_publicacao_venda`/`hist_publicacao_item` escritas pela etapa `publicar`, sem destino declarado na IaC; quem portar tende a criá-las no `mkt_repasse_pub` (mesmo dataset da authorized view). Sem PII; sem exposição hoje. | Schema sem PII; grep `hist_publicacao` em infra vazio | Declarar destino interno (mkt_dw ou outro), nunca mkt_repasse_pub/parceiro; escrita mínima da SA; registrar no contrato | eng-infra / eng-dados |
| SEC-12 | INFO | iam-privilegio | infra/repasse.tf:16-22, 100-104 | `mkt_repasse_parceiro` sem bloco `access`: editores do projeto são WRITER. Se a SA do Composer tiver `roles/editor` (padrão da SA de Compute), pode reescrever a view. | Papéis de projeto fora da IaC | Confirmar no primeiro plan / `gcloud projects get-iam-policy`; se tiver editor/owner, trocar por papéis mínimos | humano / eng-infra |

## RELATÓRIO seguranca | run 20261211-034714-repasse-diario-sellers | iteração 2
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: SEC-01/02/05/08 resolvidos e verificados. Único ALTA aberto: SEC-03 (humano, deploy). Novos: SEC-11 (BAIXA), SEC-12 (INFO).

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| sec.iac | checkov -d infra --quiet --compact | 1 | Passed 9 / Failed 6 (só CMEK e CKV_GCP_62) |
| sec.secrets | gitleaks | — | ausente |
| segredos (árvore) | grep -rlF valores de HEAD | 1 | 0 arquivos |
| segredos (histórico) | git grep -qF em rev-list --all | — | 2 commits |
| IAM | grep em infra/*.tf | 0 | PagaFácil :110; adquirente :119; SA pipeline :103, :153, :159; bi_leitura sem diff |
| PII | pragma_table_info (mode=ro) | 0 | só raw_sellers, raw_vendas, stg_vendas |
| cenário | python3 -I tests/cenarios/cenario_ajuste_tardio.py + hash | 0 | OK; hashes iguais; tmp removido |
| SEC-08 | git check-ignore -v dev.db | 0 | .gitignore:2 |
| SEC-04 | git diff --stat exportar_financeiro.py | 0 | vazio |

NÃO VERIFICADO: gitleaks; infra.plan e BigQuery real; papéis de projeto da SA do pipeline (SEC-12).

PENDÊNCIAS / RISCOS: SEC-03 bloqueia deploy; backlog SEC-04, 06, 07, 09, 10, 11; SEC-12 no primeiro plan/apply.
