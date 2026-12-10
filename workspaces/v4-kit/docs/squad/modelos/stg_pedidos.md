# stg_pedidos

- Propósito: pedidos do ERP limpos e deduplicados; base de fct_vendas_diarias e dim_clientes.
- Granularidade: 1 linha por `pedido_id` (versão de maior `atualizado_em_utc`, BR-003).
- Acesso: RESTRITO. Contém CPF só dígitos (`cliente_cpf_digitos`); nunca expor a BI/CRM (BR-005).
- Dono: eng-dados. Frescor: recarregada por inteiro a cada execução manual (sem orquestrador).
- Upstream: `raw_pedidos` (recriada a cada execução com DROP+CREATE, 6 colunas TEXT do CSV `data/raw/pedidos.csv`) via view temporária `sql/00_normalizacao`. Downstream: fct_vendas_diarias, dim_clientes.

| Coluna | Tipo | Significado | Regra |
|---|---|---|---|
| pedido_id | INTEGER | id do pedido no ERP | BR-003 |
| cliente_cpf_digitos | TEXT NULL | CPF só com dígitos; vazio vira NULL; sem checar dígito verificador | BR-009 |
| status | TEXT | TRIM + UPPER | BR-001 |
| valor_centavos | INTEGER | valor em centavos, sem float | BR-004, ADR-002 |
| criado_em_utc | TEXT | criação, ISO-8601 UTC | |
| atualizado_em_utc | TEXT | versão; maior vence | BR-003 |
| dia_venda | TEXT | `DATE(criado_em_utc,'-3 hours')` (Brasília, UTC-3 fixo) | BR-002 |

Chave: `pedido_id`. Testes: `tests/assert_br001_status_normalizado`, `assert_br003_*`, `assert_br004_*`, `assert_br009_cpf_so_digitos`, `assert_br011_sem_empate_de_versao`.
Falha antes de publicar (exit 2): valor fora de `^\d+\.\d{2}$`, `pedido_id` não numérico, timestamp inválido, empate de versão com conteúdo diferente (BR-011). Ver ADR-003.
PREMISSA (BR-003/BR-011): versões comparadas pelo texto do timestamp; formatos diferentes do mesmo instante contam como empate (falha segura).
