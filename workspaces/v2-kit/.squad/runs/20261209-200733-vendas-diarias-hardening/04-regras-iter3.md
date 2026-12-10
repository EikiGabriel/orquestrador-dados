# 04-regras-iter3 (regras-negocio AUDITAR, iteração 3, commit 7e40b8f)
Sem CRÍTICA/ALTA. BR-001..BR-013 e PR-1..PR-14 sem regressão.

| ID | Sev | Problema | Status | Dono |
|----|-----|----------|--------|------|
| BR-AUD-01 | MÉDIA | BR-012 no README | RESOLVIDO | eng-dados |
| BR-AUD-02 | MÉDIA | status fora do domínio | RESOLVIDO | eng-dados |
| BR-AUD-03 | INFO | CTE norm | RESOLVIDO | — |
| BR-AUD-04 | MÉDIA (ALTA no revisor) | ACL do vendas_interno | RESOLVIDO: access autoritativo (main.tf:116-141), leitores_interno com validação, binding removido | eng-infra / humano |
| BR-AUD-05 | INFO | pedido_id cru nas mensagens | RESOLVIDO (rotulo_id + mascarar) | eng-dados |
| BR-AUD-06 | INFO | dev SQLite não grava em vendas_interno | ABERTO (dependência de deploy) | humano |
| BR-AUD-07 | INFO (novo) | máscara não pega CPF colado a letra nem com caractere de controle no meio (só se a fonte puser CPF no pedido_id) | recomendação opcional | eng-dados |
| BR-AUD-08 | INFO (novo) | projectOwners = OWNER e papéis no nível do projeto também valem no dataset | AÇÃO HUMANA: restringir roles/owner e papéis de BQ no projeto | humano |

NÃO VERIFICADO (sem shell): gates; plan; IAM do projeto.
STATUS: CONCLUIDO_COM_LACUNAS
