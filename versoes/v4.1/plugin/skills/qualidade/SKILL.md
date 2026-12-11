---
name: qualidade
description: Mostra o scorecard de qualidade do squad (aprovação de primeira, iterações, achados por severidade e categoria, erros recorrentes, desempenho por agente e custo por modelo) ou registra um bug que escapou para produção. Roda por script, sem subagente. Use quando o usuário pedir /qualidade.
argument-hint: "[relatorio | escape <descrição do bug>]"
disable-model-invocation: true
---

# Qualidade do squad (por script)

Pedido: $ARGUMENTS

- Vazio ou `relatorio`: rode `python3 .squad/bin/squad_report.py --write` e mostre o resultado. Destaque em 3 linhas:
  - a categoria que mais se repete;
  - o estágio que mais reprova;
  - o NÃO VERIFICADO recorrente.
- `escape <descrição>` (bug que passou pelo squad):
  1. Pergunte, se não veio: severidade, run de origem (se souber) e categoria (ex.: `fuso-horario`, `join-duplicando`).
  2. `python3 .squad/bin/squad_ledger.py add --run <run ou avulso> --iter 0 --stage escape --agent humano --status ESCAPE --alta 1 --categorias <categoria> --nota "<descrição curta, sem dado pessoal>"` (troque `--alta` pela severidade).
  3. Acrescente em `.squad/quality/errors.md`:
     - o sintoma;
     - a causa raiz (por que nenhum gate pegou);
     - a prevenção: o item de checklist e qual teste passaria a pegar.
  4. Proponha ao usuário a linha para `.squad/quality/checklist.md`. O arquivo é protegido; grave só com o ok dele.
