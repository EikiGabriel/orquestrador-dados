---
name: squad-retomar
description: Retoma um run do squad interrompido (sessão caiu, limite de contexto, você parou no meio) a partir do último passo concluído. Use quando o usuário pedir /squad-retomar.
argument-hint: "[run_id]  (vazio = último run em andamento)"
disable-model-invocation: true
---

# Retomar run do squad

Run pedido: $ARGUMENTS

1. Rode `python3 .squad/bin/squad_ledger.py estado show` (com `--run <id>` se o usuário informou).
   - "Nenhum run em andamento": diga isso e liste os 5 runs mais recentes de `.squad/runs/`.
2. Mostre ao usuário em 3 linhas: tarefa (de `00-tarefa.md`), modo, iteração e último passo concluído.
3. Se o git estiver ativo no run, confira que está no branch certo (`python3 .squad/bin/squad_git.py info --run <id>`). Se não estiver, pergunte antes de trocar de branch.
4. Carregue a skill `squad` e siga a seção **Retomar um run**: continue do passo seguinte ao último concluído, na mesma iteração e no mesmo modo.
