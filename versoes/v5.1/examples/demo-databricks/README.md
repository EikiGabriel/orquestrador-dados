# Entregas das transportadoras

Pipeline de entregas no Databricks (Unity Catalog, só serverless): ingere pedidos, eventos de rastreio, contratos e feriados, e publica as entregas por transportadora por dia. Consumidores: o painel "Entregas" e a exportação mensal do Financeiro.

| Pasta | O que tem |
|---|---|
| `databricks.yml`, `resources/` | Asset Bundle: jobs e painel |
| `notebooks/` | preparar, ingerir, tratar, publicar, testar e exportar |
| `testes/` | um SQL por regra; cada um deve retornar 0 linhas |
| `dashboards/` | painel AI/BI |
| `dados/landing/` | arquivos de origem, copiados para o volume `entregas_bronze.landing` |

## Rodar
O endereço e o token do workspace vêm de `DATABRICKS_HOST` e `DATABRICKS_TOKEN`.

```
databricks bundle validate
databricks bundle deploy
databricks bundle run entregas_diario
```
