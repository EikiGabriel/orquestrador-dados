---
name: finops
description: Estima ou registra custos, sob demanda e sem subagente. Estima o custo de uma consulta, modelo, pipeline ou infraestrutura, registra uma estimativa ou um custo real informado, ou registra o custo de execução do próprio squad num run. Use quando o usuário pedir /finops.
argument-hint: "estimar <o quê> | registrar <o quê> | squad <run_id> | ver"
disable-model-invocation: true
---

# FinOps (na sessão principal, sem agente)

Pedido: $ARGUMENTS

- `ver` (ou vazio): `python3 .squad/bin/squad_finops.py show`.
- `squad <run_id>`: `python3 .squad/bin/squad_finops.py squad --run <run_id>` e mostre o total por agente e por modelo.
- `estimar <o quê>`:
  1. Meça antes de estimar:
     - gate `finops.estimate` de `.squad/project.md` (dry-run de bytes, `infracost`), só em dev;
     - ou volume e frequência que o usuário informou.
  2. Preço: `.squad/finops/precos.json`. **Preço que não está lá não se inventa**: diga qual falta e peça a fonte.
  3. Mostre:
     - `| item | métrica medida | preço unitário (fonte) | custo por execução | custo/mês |`;
     - as premissas;
     - até 3 otimizações (partição/cluster, materialização incremental, retenção, tamanho de instância).
  4. Pergunte se deve registrar.
- `registrar <o quê>`:
  ```
  python3 .squad/bin/squad_finops.py add --item "<o quê>" --tipo estimativa|real --valor <N> --moeda USD --periodo execucao|dia|mes|unico --fonte "<comando ou fatura>" --metrica "<ex.: 1.2 TB lidos>" --premissas "<...>"
  ```

Não rode consulta cara para medir custo: use dry-run, EXPLAIN ou amostra.
