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
Defina `DATABRICKS_HOST` com o endereço do workspace. A autenticação é o login pelo navegador (`databricks auth login`) ou a variável `DATABRICKS_TOKEN`.

```
databricks auth login --host <endereço do workspace>
databricks bundle validate
databricks bundle deploy
databricks bundle run entregas_diario
```
