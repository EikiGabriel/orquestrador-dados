# Marketplace: vendas por seller

Pipeline de dados do marketplace: ingere vendas, sellers e estornos (CSV em UTC) e publica vendas por seller por dia, consumidas pelo painel de sellers do BI (`bi/painel_sellers.sql`) e pela exportação mensal do Financeiro (`scripts/exportar_financeiro.py`).

Roda só com Python 3 (SQLite simula o warehouse em dev). Terraform em `infra/`, DAGs do Airflow em `dags/`.

```bash
python3 scripts/run_pipeline.py
python3 scripts/run_tests.py
```
