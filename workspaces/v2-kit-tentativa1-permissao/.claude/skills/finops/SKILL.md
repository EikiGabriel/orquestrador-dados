---
name: finops
description: Estima ou registra custos com o agente finops (sob demanda). Estimar custo de consulta, modelo, pipeline ou infraestrutura; registrar uma estimativa, um custo real informado, ou o custo de execução do próprio squad num run. Use quando o usuário pedir /finops.
argument-hint: "estimar <o quê> | registrar <o quê> | squad <run_id> | ver"
disable-model-invocation: true
---

# FinOps

Pedido: $ARGUMENTS

- `ver` (ou vazio): rode `python3 .squad/bin/squad_finops.py show` e mostre o registro.
- `estimar <o quê>`: chame o agente `finops` em modo **ESTIMAR** com o objeto (consulta, arquivo SQL, modelo, pasta de IaC ou pipeline) e a frequência, se o usuário disse. Mostre a tabela ESTIMATIVA, as premissas e as 3 otimizações. Pergunte se deve **registrar**.
- `registrar <o quê>`: chame `finops` em modo **REGISTRAR** com o que foi dito (valor real, fonte, período) ou com a última estimativa desta conversa.
- `squad <run_id>`: chame `finops` em **REGISTRAR** para o custo de execução do squad naquele run (`squad_finops.py squad --run <id>`).

Se `.squad/finops/precos.json` não tiver os preços necessários, diga quais faltam: o agente não inventa preço.
