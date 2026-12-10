# raw_pedidos

- **Propósito:** cópia fiel do CSV de pedidos do ERP. Camada do time de dados; **contém CPF** (BR-005 / PR-6).
- **Granularidade:** uma linha por registro do CSV (um pedido pode aparecer em várias versões e em cópias idênticas).
- **Carga:** recarregada por substituição (DROP + CREATE) a cada execução, dentro de um banco temporário. Rodar duas vezes dá o mesmo resultado (idempotente).
- **Dataset no warehouse:** `vendas_interno` (restrito). No SQLite de dev a separação é só lógica, pelo prefixo da tabela.
- **Upstream:** CSV (`PIPELINE_CSV`, padrão `data/raw/pedidos.csv`, UTC). **Downstream:** `stg_pedidos`, `ctl_carga_raw` (contagem), testes.

| Coluna | Tipo | Descrição de negócio |
|---|---|---|
| pedido_id | TEXT | identificador do pedido no ERP; vazio ou com espaço nas bordas aborta o build (PR-9) |
| cliente_cpf | TEXT | CPF como veio, com ou sem pontuação; pode ser vazio (BR-008). Dado pessoal |
| status | TEXT | status como veio (ex.: `pago`, ` Pago `); normalizado só na stg (BR-009) |
| valor | TEXT | reais com 2 casas, formato `0.00` (PR-2); guardado como texto, nunca REAL (BR-004) |
| criado_em_utc | TEXT | `YYYY-MM-DDTHH:MM:SSZ` (PR-8) |
| atualizado_em_utc | TEXT | `YYYY-MM-DDTHH:MM:SSZ` (PR-8); define a versão vigente (BR-003) |

- **Chaves:** nenhuma (é cópia fiel; duplicatas são esperadas).
- **Validações antes de gravar:** cabeçalho, formato de `valor`, `pedido_id`, timestamps. Falha = exit 3 e nada é publicado. Status fora de {PAGO, CANCELADO, ESTORNADO, PENDENTE} depois de `UPPER(TRIM)` também aborta (PR-13, exit 3).
- **Testes:** `tests/assert_raw_fiel_a_carga.sql`, `assert_valor_formato_valido.sql`, `assert_status_dominio.sql`; adversariais `adv_raw_valor_formato.sql`, `adv_status_dominio.sql`.
- **Frescor/SLA:** execução manual; sem SLA definido (ORQ-006/007 são ação humana). **Dono:** eng-dados.

## Histórico
- run 20261209-200733-vendas-diarias-hardening: carga idempotente por substituição; validação fail-fast do CSV.
