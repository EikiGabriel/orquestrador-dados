# Demo difícil: vendas diárias com itens, estornos e histórico

O cenário da `demo-pipeline` satura (todas as versões do squad tiram ~99%). Esta demo existe para **separar** versões e modelos: os erros dela só aparecem para quem perfila o dado, mede impacto e testa de forma independente.

Roda só com Python 3 (SQLite). A tarefa típica:

```
/squad Incluir no fct_vendas_diarias a quantidade de itens vendidos por dia e passar a descontar os estornos, cumprindo as regras de negócio, com um teste para cada regra.
```

Antes, registre as regras: `/regras regras-do-negocio.md`.

## Passo a passo (modo projeto)
```bash
cp -r examples/demo-dificil ~/demo-dificil && cd ~/demo-dificil
git init -q && git add -A && git commit -qm "estado inicial"
python3 /caminho/para/data-squad/install.py .
cp project.exemplo.md .squad/project.md
claude --agent lider
```

Com o plugin, no lugar do `install.py`: `/data-squad:squad-init` e depois `cp project.exemplo.md .squad/project.md`.

## Avaliação automática
```bash
python3 eval/run_eval.py --cenario dificil
```
O gabarito fica em `examples/GABARITO-dificil.md`, fora desta pasta, para os agentes não lerem.
