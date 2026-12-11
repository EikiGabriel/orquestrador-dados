# Demo: pipeline de vendas diárias

Projeto pequeno e de propósito **cheio de problemas** de SQL, regras de negócio, infraestrutura e segurança. Serve para ver o squad trabalhando de ponta a ponta.

Roda sem instalar nada além de Python 3 (o warehouse é simulado com SQLite). Terraform, checkov, gitleaks e sqlfluff são opcionais: sem eles, os agentes marcam os gates como NÃO VERIFICADO.

## Passo a passo

```bash
# 1. copie a demo para uma pasta própria (fora deste repositório)
cp -r examples/demo-pipeline ~/demo-squad && cd ~/demo-squad
git init -q && git add -A && git commit -qm "estado inicial"

# 2. instale o squad
python3 /caminho/para/data-squad/install.py .

# 3. use o perfil já preenchido (ou rode /squad-init e compare)
cp project.exemplo.md .squad/project.md

# 4. abra o Claude Code
claude
```

Dentro do Claude Code:

```
/regras regras-do-financeiro.md
```
O `regras-negocio` deve estruturar 7 regras e levantar perguntas (ex.: não existe coluna de frete; e o status "PENDENTE"? e "pago" minúsculo?). Responda às perguntas.

```
/squad Deixar o pipeline de vendas diárias pronto para produção: corrigir tudo que violar as regras de negócio ou de segurança e cobrir cada regra com teste.
```

Ao final:
```
/qualidade
```

Comandos avulsos para experimentar os especialistas fora do ciclo:
```
/perfilar data/raw/pedidos.csv            o perfilador deve achar "pago" minúsculo, duplicatas e a virada de dia no fuso
/impacto dim_clientes renomear cliente_cpf  o explorador mapeia quem usa a coluna
/finops estimar infra                       sob demanda; sem preços em .squad/finops/precos.json, sai a métrica física
/documentar tudo                            docs em docs/squad/
```

## Verificando o resultado
O gabarito dos problemas plantados está em `examples/GABARITO-demo.md`, **fora** desta pasta, para os agentes não lerem. Compare com o relatório final do squad.
