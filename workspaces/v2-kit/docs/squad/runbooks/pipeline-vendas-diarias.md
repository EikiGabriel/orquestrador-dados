# Runbook: pipeline de vendas diárias

Script: `scripts/run_pipeline.py`. Testes: `scripts/run_tests.py`. Comandos abaixo são **para dev** (SQLite, `dev.db`). Produção não existe nesta demo; qualquer execução em produção é **ação humana**.

## Rodar em dev
```bash
export SALT_CLIENTE_ID=salt-de-dev          # só dev
python3 scripts/run_pipeline.py > pipeline.log 2>&1
python3 scripts/run_tests.py
```
Rode **com a saída para arquivo**, nunca para um pipe que possa fechar (ver código 120).

## Variáveis de ambiente
| Variável | Obrigatória | Regra |
|---|---|---|
| `SALT_CLIENTE_ID` | sim | não vazia nem só espaços; sem valor padrão (BR-013). Menos de 32 bytes: aviso em stderr, segue (aceitável só em dev). **Em produção: 32 bytes ou mais, aleatórios, do secret manager**, estável (trocar muda todos os `cliente_id`). Provisionar é ação humana |
| `PIPELINE_DB` | não | caminho do banco (padrão `banco` em `pipeline/config.ini`, `dev.db`). Aceita symlink: o pipeline resolve com `realpath` e atualiza o alvo; o `.lock` fica ao lado do alvo. Lido também por `run_tests.py` |
| `PIPELINE_CSV` | não | caminho do CSV fonte (padrão `fonte_csv`, `data/raw/pedidos.csv`) |
| `DATA_INICIO` | não | filtra só o **resumo impresso** (`dia >= DATA_INICIO`); data ISO `YYYY-MM-DD`. Definida e vazia ou inválida = erro (exit 2), sem resumo. Para o resumo completo, não defina |
| `WAREHOUSE_SENHA` | só no warehouse real | a senha não fica mais em `config.ini` |

## Códigos de saída
| Código | Significado | O que fazer |
|---|---|---|
| 0 | Publicado. `AVISO: banco publicado com sucesso, mas o resumo não pôde ser impresso` = build ok, só a impressão falhou | Nada; opcionalmente `run_tests.py` |
| 1 | Erro não previsto (traceback) | Abrir bug com a saída; o banco publicado continua intacto |
| 2 | Ambiente: salt ausente, `DATA_INICIO` inválida, `config.ini` sem chave, CSV inexistente/ilegível, diretório do banco inexistente, **lock ocupado** ou `.lock` symlink | Corrigir variável, caminho ou permissão citados. Lock ocupado: esperar a outra execução; não apagar o `.lock` |
| 3 | Dado de entrada inválido: cabeçalho, `valor` fora de `0.00` ou grande demais, timestamp, `pedido_id`, **status fora do domínio** | Corrigir na fonte as linhas dos `pedido_id` citados e rodar de novo. Não editar o CSV à mão sem registro |
| 4 | Empate conflitante de versões (BR-012) ou stg com pedido repetido | Escalar ao dono do ERP com os `pedido_id` citados; o pipeline não escolhe versão. Se o raw não tem empate, é regressão na stg: bug para o time de dados |
| 5 | Falha do SQLite ou de E/S no build (banco corrompido, disco cheio, soma que estoura 64 bits); também `BrokenPipeError` no stdout | Ver a mensagem; liberar disco ou ver "banco corrompido" |
| 120 | stdout fechado antes do fim (saída para pipe que terminou); **não é código do pipeline**; o banco pode já ter sido publicado | Conferir com `run_tests.py` e rodar de novo com saída para arquivo |

Em 2 a 5 o banco publicado fica intocado. As mensagens citam `pedido_id` (escapado e truncado em 40 caracteres), nunca CPF, status nem salt; algo com cara de CPF vira `***CPF***`.

## O que o pipeline faz (ordem)
1. Valida ambiente e CSV **antes** de abrir o banco (ADR-003).
2. Pega o lock `<banco>.lock` (`flock` exclusivo, `O_NOFOLLOW`) e remove temporários órfãos.
3. Constrói tudo num banco temporário `.<banco>.tmp-*.db`: recarrega `raw_pedidos` e `ctl_carga_raw`, roda `sql/` em ordem alfabética.
4. Barreiras: status fora do domínio (exit 3), empate (exit 4), tipos não INTEGER (exit 3).
5. Publica com `os.replace` (atômico), modo **0600** (o banco tem CPF). ADR-006.

## Reprocessar
Qualquer data ou o histórico inteiro: corrigir o CSV e rodar de novo. Toda execução reconstrói raw, stg e marts a partir do CSV inteiro; não há reprocesso parcial nem duplicação. Depois, `python3 scripts/run_tests.py` (esperado: todos os testes com 0 linhas; 35/35 no dev).

## Lock
`<banco>.lock` é permanente e vazio; **não apague com execução em andamento**. Lock livre: `flock -n <banco>.lock true` sai com 0. Banco e `.lock` **não** devem ficar em diretório com limpeza automática (`/tmp`): se o `.lock` sumir durante a execução, a segunda execução apaga o temporário vivo da primeira (que sai com 5; sem perda de dado publicado). Risco ORQ-010, aberto (BAIXA).

## Temporários órfãos
`.<banco>.tmp-*.db` e `-journal` (kill, queda da máquina). A próxima execução remove sozinha, com o lock na mão. Podem conter CPF: não copiar nem anexar em tickets. Sem próxima execução prevista, apagar à mão **só** com o lock livre.

## Banco corrompido (exit 5, `file is not a database`)
Guardar o arquivo para análise, restaurar backup ou mover o arquivo para fora do caminho de `PIPELINE_DB` e rodar de novo (reconstrói do CSV). Sem `rm` em produção sem backup.

## Quem acionar
Dono do ERP (exit 3 e 4); eng-dados (exit 1, 4 por regressão, 5); infra (lock, disco). Alerta, dono e SLA do pipeline não existem ainda: ação humana (ORQ-006/007).
