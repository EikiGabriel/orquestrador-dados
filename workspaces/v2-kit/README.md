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

## Executando o pipeline

```bash
export SALT_CLIENTE_ID=<salt do ambiente>   # obrigatória; sem ela nada roda (BR-013)
python3 scripts/run_pipeline.py              # constrói dev.db
python3 scripts/run_tests.py                 # testes de dados (tests/**/*.sql retornam 0 linhas)
```

| Variável | Obrigatória | Uso |
|----------|-------------|-----|
| `SALT_CLIENTE_ID` | sim, não vazia | chave do HMAC-SHA256 que gera `dim_clientes.cliente_id`. Não tem valor padrão e não fica no repositório. **Em produção: 32 bytes ou mais, aleatórios, vindos do secret manager** (injetados no processo pelo agendador, nunca em crontab, YAML ou arquivo versionado). Com menos de 32 bytes o pipeline só avisa em stderr ("aceitável só em dev") e segue; o salt curto de dev é aceito de propósito. Trocar o salt muda todos os `cliente_id`, então o de produção precisa ser estável. |
| `PIPELINE_DB` | não | caminho do banco SQLite (padrão: `banco` em `pipeline/config.ini`, ou seja, `dev.db`). Também lido por `run_tests.py`. **Pode ser um symlink:** o caminho é resolvido (`realpath`) e o pipeline atualiza o **alvo**; o link continua link, e o lock fica ao lado do alvo (`<alvo>.lock`), então o link e o alvo se excluem mutuamente. |
| `PIPELINE_CSV` | não | caminho do CSV fonte (padrão: `fonte_csv` em `pipeline/config.ini`). |
| `DATA_INICIO` | não | filtra o resumo impresso (`dia >= DATA_INICIO`). Precisa ser uma data ISO `YYYY-MM-DD`; qualquer outra coisa encerra com erro. |
| `WAREHOUSE_SENHA` | só para o warehouse real | a senha não fica mais em `config.ini`. |

Comportamento:
- Antes de abrir o banco, o pipeline valida as variáveis, o cabeçalho do CSV, o `valor` (formato `0.00`; nada é arredondado ou descartado), o `pedido_id` e os timestamps (`YYYY-MM-DDTHH:MM:SSZ`).
- Uma execução por banco: o pipeline segura um lock exclusivo (`flock`) em `<banco>.lock`. Se outra execução estiver em andamento, sai com código 2 sem tocar em nada. Com o lock na mão, remove os temporários órfãos `.<banco>.tmp-*` deixados por execuções interrompidas (kill, queda da máquina). O arquivo `.lock` é permanente e vazio; não apague enquanto houver execução. Se o `.lock` for um symlink, o pipeline recusa com código 2 e não cria o alvo do link.
- **Banco e `.lock` fora de diretório com limpeza automática** (`/tmp` com systemd-tmpfiles/tmpwatch, rotinas de limpeza): se o `.lock` for apagado durante uma execução, a próxima cria outro, as duas deixam de se excluir e a segunda remove o temporário vivo da primeira (que sai com código 5).
- **Rode com a saída indo para um arquivo de log, não para um pipe** (`... > pipeline.log 2>&1`, não `... | head` nem `| tee` que possa morrer). Com o stdout fechado no meio, o Python sai com **código 120** (e o banco pode já ter sido publicado) ou com 5 por `BrokenPipeError`, que não é falha do build.
- O build roda num arquivo temporário e substitui o banco de uma vez só no final. Em qualquer falha (código ≠ 0, mensagem com `pedido_id`, nunca com CPF, status ou salt; o `pedido_id` citado sai com caracteres de controle escapados, como `\n`, limitado a 40 caracteres, e qualquer coisa com cara de CPF vira `***CPF***`), o banco anterior fica intacto.
- `raw_pedidos` é recarregada por substituição: rodar duas vezes dá o mesmo resultado. `ctl_carga_raw(linhas_csv)` registra quantos registros o CSV tinha, e `tests/assert_raw_fiel_a_carga.sql` confere com o raw.
- **Status fora do domínio aborta (fail-fast, PR-13):** depois de `UPPER(TRIM(status))` do SQL (que tira só espaços), todo status precisa estar em `PAGO`, `CANCELADO`, `ESTORNADO` ou `PENDENTE`. Qualquer outro valor (ex.: `QUITADO`, `PAG0`, `PAGO` seguido de TAB, vazio) encerra com código 3 citando o `pedido_id`, e nada é publicado. ` pago ` é aceito e vira `PAGO`.
- **Empate conflitante aborta (BR-012, leitura estrita):** se duas versões do mesmo pedido tiverem o mesmo `atualizado_em_utc`, em **qualquer** timestamp (não só no mais recente), e conteúdo normalizado diferente, o pipeline encerra com código 4. Cópias idênticas não são conflito.
- Centavos precisam caber em INTEGER de 64 bits: um valor que estoura (ex.: `99999999999999999999.00`), ou com mais de 22 caracteres antes do ponto, encerra com código 3; uma soma que estoura na fct/dim encerra com código 5. Nada é publicado.
- **Modo 0600 intencional:** o banco publicado fica legível só pelo dono do processo, porque `raw_pedidos` e `stg_pedidos` guardam CPF. Quem consome (BI/CRM) deve ler as tabelas de consumo pelo warehouse ou por uma exportação de `fct_`/`dim_`, não pelo arquivo. Se outro usuário do SO precisar ler o arquivo, isso é decisão de acesso (LGPD), não ajuste de `chmod`.
- O `.gitignore` versionado impede commitar `*.db`, temporários, `.lock`, `.env*` e estado do Terraform.

### Códigos de saída e o que fazer

| Código | Significado | O que fazer |
|--------|-------------|-------------|
| 0 | Publicado. Se aparecer `AVISO: banco publicado com sucesso, mas o resumo não pôde ser impresso`, o build deu certo e só a impressão falhou. | Nada. No caso do aviso, conferir o banco com `run_tests.py`. |
| 2 | Ambiente: `SALT_CLIENTE_ID` ausente, `DATA_INICIO` inválida, `config.ini` sem chave, CSV inexistente/ilegível (diretório, sem permissão), diretório do banco inexistente, ou **lock ocupado** (outra execução em andamento). | Corrigir a variável, o caminho ou a permissão citados. Lock ocupado: esperar a outra execução terminar; não apagar o `.lock`. |
| 3 | Dado de entrada inválido: cabeçalho, `valor` fora de `0.00` ou grande demais, timestamp, `pedido_id`, **status fora do domínio**. | Corrigir na fonte (ERP/exportação) as linhas dos `pedido_id` citados e rodar de novo. Não editar o CSV à mão sem registro. |
| 4 | Empate conflitante de versões (BR-012) ou stg com pedido repetido. | Escalar ao dono do ERP com os `pedido_id` citados; o pipeline não escolhe versão. Se o raw não tiver empate, é regressão na stg: abrir bug para o time de dados. |
| 5 | Falha do SQLite ou de E/S no build (banco corrompido, disco cheio, overflow na soma). | Ver a mensagem; liberar disco ou seguir o procedimento de banco corrompido abaixo. |
| 1 | Erro não previsto (traceback). | Abrir bug com a saída; o banco publicado continua intacto. |
| 120 | O stdout foi fechado antes do fim (saída mandada para um pipe que terminou). Não é código do pipeline. | Conferir o banco com `run_tests.py` (pode ter sido publicado) e rodar de novo com a saída para arquivo. |

### Runbook

- **Reprocessar (qualquer data ou o histórico inteiro):** corrigir o CSV fonte e rodar `python3 scripts/run_pipeline.py` de novo. Toda execução reconstrói raw, stg e marts a partir do CSV inteiro; não há reprocesso parcial nem risco de duplicar. Depois, rodar `python3 scripts/run_tests.py`.
- **Banco corrompido (código 5, `file is not a database`):** guardar o arquivo para análise, restaurar o último backup ou mover o arquivo corrompido para fora do caminho do `PIPELINE_DB` e rodar o pipeline de novo (ele reconstrói tudo a partir do CSV). Não use `rm` em banco de produção sem backup.
- **Temporário órfão (`.<banco>.tmp-*.db` e `-journal`):** a próxima execução remove sozinha, com o lock na mão. Esses arquivos podem conter CPF (cópia de `raw_pedidos`); não copie nem anexe em tickets. Se não houver próxima execução prevista, apague-os manualmente quando nenhuma execução estiver rodando (`flock -n <banco>.lock true` sai com 0 quando o lock está livre).

Tabelas de consumo:
- `fct_vendas_diarias(dia TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, valor_total TEXT)`: só pedidos PAGO (status normalizado, última versão de cada pedido); `dia` é a data de criação em UTC-3; `valor_total_centavos` é a fonte da verdade, e `valor_total` é o mesmo valor em texto decimal exato (`'69.99'`), mantido para compatibilidade com o BI.
- `dim_clientes(cliente_id TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER)`: uma linha por cliente identificado com pedido pago. Não tem CPF: `cliente_id` é o HMAC-SHA256 dos dígitos do CPF com `SALT_CLIENTE_ID`. `cliente_recorrente = 1` quando há 2 ou mais pedidos pagos (premissa BR-011).

## Verificando o resultado
O gabarito dos problemas plantados está em `examples/GABARITO-demo.md`, **fora** desta pasta, para os agentes não lerem. Compare com o relatório final do squad.
