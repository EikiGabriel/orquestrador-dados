# 06-docs (documentador)
STATUS: CONCLUIDO. Criada a pasta docs/squad/:
- README.md (índice), CHANGELOG.md (quebras BI/CRM, 8 ações humanas, itens abertos)
- modelos/: raw_pedidos, ctl_carga_raw, stg_pedidos, fct_vendas_diarias, dim_clientes
- infra/gcp-vendas.md; runbooks/pipeline-vendas-diarias.md (códigos 0/1/2/3/4/5/120)
- decisoes/ADR-001..ADR-006 (centavos + valor_total TEXT; BR-012 estrita; fail-fast; HMAC; vendas_interno com ACL autoritativa; publicação atômica com lock)
NÃO VERIFICADO: plan real; custo do audit config; gitleaks/sqlfluff; totais de dev vêm da revisão iter3.
