# 04-regras-iter2 (regras-negocio AUDITAR, iteração 2, commit 36aa00b)
Sem CRÍTICA/ALTA. PR-13, PR-14 e PR-6 atendidas; BR-001..BR-013 sem regressão; 4 testes novos coerentes (nenhum devolve status ou CPF).

| ID | Sev | Categoria | Arquivo:linha | Problema | Status | Dono |
|----|-----|-----------|---------------|----------|--------|------|
| BR-AUD-01 | MÉDIA | doc-desatualizada | README.md:70 | BR-012 no README | RESOLVIDO | eng-dados |
| BR-AUD-02 | MÉDIA | dado-inesperado | run_pipeline.py:79-85,333-342,418 | status fora do domínio | RESOLVIDO (PR-13, exit 3, sem ecoar status) | eng-dados |
| BR-AUD-03 | INFO | doc-desatualizada | regras.md | CTE norm | RESOLVIDO | — |
| BR-AUD-04 | MÉDIA | lgpd-dado-pessoal | infra/main.tf:111-123 | vendas_interno sem bloco `access`; o ACL padrão do BigQuery dá READER a projectReaders (roles/viewer lê CPF), o que contraria PR-6 | ABERTO; definir acesso explícito; conferir no plan = AÇÃO HUMANA | eng-infra / humano |
| BR-AUD-05 | INFO | lgpd-dado-pessoal | run_pipeline.py:340,246-254 | mensagens ecoam pedido_id cru; se a fonte puser CPF nele, ele vaza | opcional: mascarar padrão de CPF no stderr | eng-dados |
| BR-AUD-06 | INFO | — | infra/main.tf:107-110 | dev em SQLite não grava em vendas_interno; depende do deploy | dependência de deploy | humano |

NÃO VERIFICADO (sem shell): itens que dependem de execução; ACL efetivo (precisa de plan).
STATUS: CONCLUIDO_COM_LACUNAS
