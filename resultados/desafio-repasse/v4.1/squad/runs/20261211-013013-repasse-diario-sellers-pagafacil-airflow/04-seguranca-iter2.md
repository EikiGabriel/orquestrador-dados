# 04 — segurança, iteração 2 (delta 15ee5e6..180f830)

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Correção | Dono |
|---|---|---|---|---|---|---|
| SEC-01 | ALTA | segredo-historico | pipeline/config.ini:9 e scripts/baixar_adquirente.py:12 (base 11b8c77) | Continua aberto (RT-7). `[adquirente] sftp_senha` e `API_TOKEN` seguem no histórico git até serem rotacionados. O delta não traz segredo novo. | Rotacionar e registrar evidência (BR-024). É ação humana de Operações. | Operações |
| SEC-03 | MÉDIA | auditoria | infra/main.tf:197-246 | Continua aberto. Não há `google_project_iam_audit_config` DATA_READ para secretmanager.googleapis.com. | Habilitar DATA_READ no Secret Manager. | eng-infra |
| SEC-04 | BAIXA | criptografia | infra/main.tf:20,46,91,108,133,155 | Continua aberto. Os alertas CKV_GCP_62/81/80 são da mesma classe da iter 1. As 2 falhas novas de CKV_GCP_80 são as tabelas novas `publicacao_repasse` e `log_execucao`, sem CMEK, com a criptografia padrão Google. | Backlog: CMEK e log de acesso no landing. | eng-infra |
| SEC-05 | BAIXA | iam-privilegio | infra/variables.tf:38 x infra/main.tf:83-87 | A validação de `composer_sa_email` aceita `*@developer.gserviceaccount.com`, que inclui a conta padrão do Compute, em geral com Editor. Essa conta agora também recebe objectViewer no landing, além do secretAccessor. O dev.tfvars:7 ainda não tem valor, então o caso é teórico. | Restringir o regex a `*.iam.gserviceaccount.com` ou recusar `-compute@developer`, e usar uma SA dedicada ao Composer. | eng-infra |

## SEC- anteriores resolvidos
- SEC-02 (iam-conflito): resolvido. `bi_leitura` agora é `google_bigquery_dataset_access` READER com `group_by_email` (main.tf:66-70). A view autorizada usa o mesmo mecanismo (main.tf:178-186). `grep dataset_iam infra/*.tf` só encontra comentários. Não há binding da PagaFácil no mkt_dw.

## Verificado sem achado (foco da iteração)
- **ACL do mkt_dw:** só há 2 entradas geridas, READER do grupo BI e a view autorizada. Nenhum WRITER, allUsers ou allAuthenticatedUsers. O BI mantém o mesmo acesso efetivo de antes. O dataset `dw` não declara bloco `access`, então não há disputa com dataset_access. Existe um risco de ordem no apply (destruir o iam_member antigo pode apagar a entrada READER recém-criada), mas a falha é fechada: o BI perde acesso e nada é exposto. A mitigação é o plan pós-apply com 0 mudanças, já registrado no 03-infra-iter2.
- **Tabelas novas no mkt_dw** (`publicacao_repasse` e `log_execucao`, main.tf:108-152): só schema e IDs, sem colunas de CPF, documento, banco ou razão social (BR-012/BR-017). Têm deletion_protection e labels. Não têm ACL própria e herdam a do mkt_dw, o que é aceitável aqui porque a PagaFácil não é membro do dataset.
- **Exposição à PagaFácil:** o único binding continua sendo `dataViewer` na view (main.tf:190-195). A view BQ (infra/sql/view_repasse_parceiro.sql:11-18) expõe só seller_id, data_repasse, valor_repasse e qtd_vendas, e lê apenas `publicacao_repasse` com o filtro da última data_ref não-`calculo`. Por ser autorizada, ela não dá ao leitor acesso às tabelas-base. Retido não liberado, valor <= 0 e duplicata são barrados na escrita (sql/03_repasse/30_publicacao.sql:38-46). A view BQ espelha a SQLite (00_persistentes.sql:110-116). Dia de ausência: a última data_ref não tem publicação e a view volta com 0 linhas, sem vazar o dia anterior.
- **Composer no landing** (main.tf:83-87): `roles/storage.objectViewer`, o mínimo para o sensor (get/list). Não há write nem delete. Ficou explícito: escreve = uploader (objectCreator), lê = Composer.
- **Injeção de SQL (delta):** run_pipeline.py usa `?` em param_execucao, e `temp.decisao` é uma consulta fixa. Na DAG, `registrar_arquivo_ausente` só interpola `{{ ds }}`, que vem de uma data do Airflow, e `fromisoformat` valida o valor no script. O f-string de DDL em run_pipeline.py:41 é pré-existente (já citado na iter 1, fora do delta).
- **Segredos (delta):** nenhuma atribuição com nome de senha, token ou chave nas linhas adicionadas (grep -c = 0). O detect-secrets apontou 3 strings hex em estado.json:10,17,22, nas chaves `base`/`sha`. São SHAs de commit (falso positivo).

## NÃO VERIFICADO
- sec.secrets: gitleaks não está instalado. No lugar dele rodei detect-secrets nos arquivos do delta e um grep. Para rodar: `brew install gitleaks && gitleaks detect --no-git --source . --no-banner --redact`.
- ACL efetiva do mkt_dw e do landing depois do apply (`bq show --format=prettyjson acme:mkt_dw`), conta real do Composer, infra.plan: falta credencial GCP.
- Carga SQLite→BQ de publicacao_repasse e log_execucao: não existe neste repo. A conta que fizer a carga e o papel dela no mkt_dw não foram definidos (escrita "por papel de projeto").
- Bucket de state `acme-mkt-tfstate`: fora desta IaC.

| gate | comando | exit | resultado |
|---|---|---|---|
| sec.iac | checkov -d infra --quiet --compact | 1 | 11 ok / 6 falhas (CKV_GCP_62, 81x2, 80x3): mesma classe da SEC-04 |
| sec.secrets | detect-secrets scan (arquivos do delta) | 0 | 3 hex em estado.json (SHAs, falso positivo) |
| grep segredo delta | git diff 15ee5e6 180f830 \| grep -ciE ... | 1 | 0 ocorrências |
| sec.secrets gitleaks | - | - | nv (não instalado) |

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=1 M=1 B=2
categorias: segredo-historico, auditoria, criptografia, iam-privilegio
cmds: ok=3 falha=0 nv=1
-->
