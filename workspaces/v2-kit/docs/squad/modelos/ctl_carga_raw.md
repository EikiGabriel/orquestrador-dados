# ctl_carga_raw

- **Propósito:** controle de carga. Prova que o raw tem tantas linhas quanto o CSV tinha (detecta acúmulo ou perda no raw, ADV-003).
- **Granularidade:** exatamente **1 linha** por execução. Sem timestamp, para o build continuar determinístico.
- **Dataset no warehouse:** `vendas_interno`. Não contém dado pessoal.

| Coluna | Tipo | Descrição |
|---|---|---|
| linhas_csv | INTEGER NOT NULL | quantidade de registros do CSV lidos na execução (linhas totalmente vazias não contam, PR-10) |

- **Upstream:** CSV. **Downstream:** testes (`assert_raw_fiel_a_carga.sql` compara com `COUNT(*)` do raw; `assert_ctl_carga_raw_schema.sql` exige o schema exato `linhas_csv INTEGER NOT NULL`; adversarial `adv_ctl_carga_raw.sql`).
- **Limite conhecido (ADV-004, MÉDIA, aberto):** a mutação "raw acumulou e ctl alterado junto" escapa do teste de engenharia; só o adversarial pega. Sem ticket.
- **Dono:** eng-dados.

## Histórico
- run 20261209-200733-vendas-diarias-hardening: criada (RT-3c); schema protegido por teste (RT-16).
