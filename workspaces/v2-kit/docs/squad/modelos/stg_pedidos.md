# stg_pedidos

- **Propósito:** pedidos normalizados e deduplicados; base de `fct_vendas_diarias` e `dim_clientes`. Camada do time de dados; **contém CPF só com dígitos** (BR-005 / PR-6).
- **Granularidade:** uma linha por `pedido_id`, na versão de maior `atualizado_em_utc` (BR-003). Cópias idênticas após normalização colapsam em uma (PR-1).
- **Dataset no warehouse:** `vendas_interno`. **Fonte:** `raw_pedidos`. **Arquivo:** `sql/01_staging/stg_pedidos.sql`.

| Coluna | Tipo | Descrição de negócio | Regra |
|---|---|---|---|
| pedido_id | TEXT NOT NULL | identificador do pedido | BR-003 |
| cpf_digitos | TEXT NOT NULL | CPF só com 0-9 (todo outro caractere removido, sem completar zeros nem validar); `''` = cliente não identificado | BR-006, BR-008, PR-4 |
| status | TEXT NOT NULL | `UPPER(TRIM(status))`; domínio PAGO, CANCELADO, ESTORNADO, PENDENTE | BR-009, PR-13 |
| valor_centavos | INTEGER | valor em centavos, convertido por texto (nunca REAL) | BR-004, PR-2 |
| criado_em_utc | TEXT NOT NULL | criação em UTC | BR-002 |
| atualizado_em_utc | TEXT NOT NULL | versão do pedido | BR-003 |

- **Empate (BR-012, estrita):** se sobrar mais de uma linha por `pedido_id` (mesmo `atualizado_em_utc`, conteúdo normalizado diferente, em **qualquer** timestamp), o pipeline sai com exit 4 e não publica. Ver ADR-002.
- **Testes:** `assert_uma_versao_por_pedido`, `assert_sem_empate_conflitante`, `assert_status_normalizado`, `assert_stg_cpf_so_digitos`, `assert_valor_centavos_inteiro`; adversariais `adv_stg_contrato`, `adv_sem_empate_conflitante`.
- **Dono:** eng-dados.

## Histórico
- run 20261209-200733-vendas-diarias-hardening: `valor` REAL virou `valor_centavos` INTEGER; status normalizado; CPF só dígitos; dedup pela última versão. Mudança interna, sem consumidor externo (a stg não é lida por BI/CRM).
