---
name: qualidade
description: Mostra o scorecard de qualidade do squad (aprovação de primeira, iterações, achados por severidade e categoria, erros recorrentes, desempenho por agente) ou registra um bug que escapou para produção. Use quando o usuário pedir /qualidade.
argument-hint: "[relatorio | escape <descrição do bug>]"
disable-model-invocation: true
---

# Qualidade do squad

Pedido: $ARGUMENTS

- Vazio ou `relatorio`: rode `python3 .squad/bin/squad_report.py --write`, mostre o resultado e destaque em 3 linhas o que mais merece atenção (categoria que mais se repete, estágio que mais reprova, itens NÃO VERIFICADO recorrentes).
- `escape <descrição>`: chame o agente `qualidade` para registrar um bug que passou pelo squad. Ele registra `--stage escape`, faz a análise de causa raiz e promove a prevenção ao checklist. Mostre a entrada criada.
