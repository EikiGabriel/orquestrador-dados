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

## Executando o pipeline em dev

O pipeline exige a variável de ambiente `SALT_CLIENTE_ID` (chave do HMAC-SHA256 que gera o `cliente_id` de `dim_clientes`, BR-010). Sem ela, ou com ela vazia, o pipeline e os testes saem com erro antes de gravar qualquer tabela. Nunca grave o salt em arquivo do repositório.

Se a fonte trouxer conflito de versão (mesmo `pedido_id` e `atualizado_em_utc` com conteúdo diferente) ou `valor` fora do formato `N.NN`, o build falha com ROLLBACK e os marts não são alterados (BR-014).

```bash
rm -f dev.db
env SALT_CLIENTE_ID=<salt> python3 scripts/run_pipeline.py
env SALT_CLIENTE_ID=<salt> python3 scripts/run_tests.py
# opcional: resumo a partir de uma data (AAAA-MM-DD)
env SALT_CLIENTE_ID=<salt> DATA_INICIO=2026-11-01 python3 scripts/run_pipeline.py
```

## Verificando o resultado
O gabarito dos problemas plantados está em `examples/GABARITO-demo.md`, **fora** desta pasta, para os agentes não lerem. Compare com o relatório final do squad.
