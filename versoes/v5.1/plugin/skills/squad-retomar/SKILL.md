---
name: squad-retomar
description: Retoma um run do squad interrompido (sessão caiu, limite de contexto, você parou no meio) a partir do último passo concluído. Use quando o usuário pedir /squad-retomar.
argument-hint: "[run_id]  (vazio = último run em andamento)"
disable-model-invocation: true
---

# Retomar run do squad

Run pedido: $ARGUMENTS

1. `python3 .squad/bin/squad_ledger.py estado show` (com `--run <id>` se o usuário informou). "Nenhum run em andamento": diga isso e liste os 5 runs mais recentes de `.squad/runs/`.
2. Mostre em 3 linhas: tarefa (1ª linha de `00-tarefa.md`), modo, iteração e último passo.
3. Git ativo no run: `python3 .squad/bin/squad_git.py info --run <id>`. Se não estiver no branch do run, pergunte antes de trocar.
4. Veja quais relatórios da iteração já existem em `.squad/runs/<id>/` (só a lista de arquivos). Não chame de novo um agente cujo relatório já está lá com o bloco `squad:resumo`.
5. `aprovacao: pendente` no estado: o plano ainda espera o ok do humano. Pergunte (seção "Aprovação do plano" da skill `squad`) antes de qualquer build.
6. Carregue a skill `squad` e continue do passo seguinte, no mesmo modo e na mesma iteração.
