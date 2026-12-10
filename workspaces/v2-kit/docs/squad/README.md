# Documentação do squad: pipeline de vendas diárias

Pipeline que lê pedidos do ERP (CSV em UTC) e publica vendas diárias (BI) e clientes (CRM). Dev em SQLite; infra GCP em Terraform (nada aplicado).

| Área | Documento |
|---|---|
| Mudanças e quebras por run | [CHANGELOG.md](CHANGELOG.md) |
| Dados brutos (CPF) | [modelos/raw_pedidos.md](modelos/raw_pedidos.md), [modelos/ctl_carga_raw.md](modelos/ctl_carga_raw.md) |
| Staging (CPF) | [modelos/stg_pedidos.md](modelos/stg_pedidos.md) |
| Consumo BI | [modelos/fct_vendas_diarias.md](modelos/fct_vendas_diarias.md) |
| Consumo CRM | [modelos/dim_clientes.md](modelos/dim_clientes.md) |
| Infra GCP | [infra/gcp-vendas.md](infra/gcp-vendas.md) |
| Operação | [runbooks/pipeline-vendas-diarias.md](runbooks/pipeline-vendas-diarias.md) |
| Decisões | [ADR-001](decisoes/ADR-001-dinheiro-em-centavos-com-valor-total-texto.md), [002](decisoes/ADR-002-br012-estrita-falha-imediata.md), [003](decisoes/ADR-003-fail-fast-dado-de-entrada.md), [004](decisoes/ADR-004-cliente-id-hmac-sha256.md), [005](decisoes/ADR-005-vendas-interno-acl-autoritativa.md), [006](decisoes/ADR-006-publicacao-atomica-com-lock.md) |

Regras de negócio: `.squad/context/regras.md` (BR-001 a BR-013, PR-1 a PR-14). Uso rápido e variáveis: `README.md` da raiz.
