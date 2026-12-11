---
name: impacto
description: Mapeia quem depende de uma tabela, coluna, modelo, recurso ou DAG e o que quebra se ela mudar, com o agente explorador-impacto (somente leitura). Use quando o usuário pedir /impacto.
argument-hint: "<objeto> [mudança pretendida, ex.: renomear coluna x para y]"
disable-model-invocation: true
---

# Análise de impacto

Pedido: $ARGUMENTS

Chame o agente `explorador-impacto` com o objeto e a mudança pretendida (se não houver mudança, peça só a linhagem). Mostre ao usuário o MAPA DE IMPACTO, as quebras com a estratégia sugerida e o que ficou NÃO VERIFICADO (consumidores fora do repositório).

Fora de um run do `/squad`, diga ao agente para usar `avulso-<AAAAMMDD>` como run (os arquivos dele vão para `.squad/runs/avulso-<AAAAMMDD>/`).

Modelo: rode `python3 .squad/bin/squad.py modelo --agente explorador-impacto --dificuldade media` e passe o resultado no parâmetro `model`. No plugin, o agente se chama `data-squad:explorador-impacto`.
