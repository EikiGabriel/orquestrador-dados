---
name: documentar
description: Gera ou atualiza a documentação do projeto com o agente documentador, na pasta própria dele (pasta_docs, padrão docs/squad/). Use quando o usuário pedir /documentar.
argument-hint: "[escopo: tudo | <tabela/modelo> | runbook <pipeline> | run <run_id>]"
disable-model-invocation: true
---

# Documentar

Escopo: $ARGUMENTS (vazio = tudo que ainda não tem documento ou está desatualizado)

1. Leia `pasta_docs` em `.squad/project.md` (padrão `docs/squad/`).
2. Chame o agente `documentador` com o escopo:
   - `tudo`: inventário do repositório (modelos, infra, pipelines) × documentos existentes; crie o que falta e atualize o que divergiu do código;
   - `<tabela/modelo>`: só o dicionário daquele objeto (e o índice);
   - `runbook <pipeline>`: só o runbook;
   - `run <run_id>`: documente as mudanças daquele run (como no Passo 8 do squad).
3. Mostre ao usuário a lista de documentos criados/alterados e o que ficou NÃO VERIFICADO.

Fora de um run do `/squad`, diga ao agente para usar `avulso-<AAAAMMDD>` como run (os arquivos dele vão para `.squad/runs/avulso-<AAAAMMDD>/`).

Modelo: rode `python3 .squad/bin/squad.py modelo --agente documentador --dificuldade media` e passe o resultado no parâmetro `model`. No plugin, o agente se chama `data-squad:documentador`.
