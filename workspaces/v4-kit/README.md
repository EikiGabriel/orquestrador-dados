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

## Operação do pipeline

Requer Python 3 (sem dependências externas).

```bash
export SALT_CLIENTE_ID=salt-de-dev        # obrigatório; valor só de dev
rm -f dev.db && python3 scripts/run_pipeline.py
python3 scripts/run_tests.py              # cada tests/**/*.sql deve retornar 0 linhas
python3 scripts/run_checks.py             # CA-18/20/24-26/39-43, salt fora de dev, concorrência e config ausente, em cópia temporária; exit 0 = tudo ok
DATA_INICIO=2026-11-02 python3 scripts/run_pipeline.py   # resumo a partir da data (YYYY-MM-DD)
```

Variáveis de ambiente:
| Variável | Obrigatória | Uso |
|---|---|---|
| `SALT_CLIENTE_ID` | sim | chave do HMAC que gera `dim_clientes.cliente_id`. Em dev: `salt-de-dev`. Em produção vem do secret manager e nunca é versionada; trocar o valor muda todos os `cliente_id`. |
| `env` | não (padrão `dev`) | qualquer valor diferente de `dev` exige `SALT_CLIENTE_ID` com 32+ bytes (o salt de dev é recusado, exit 2). |
| `DATA_INICIO` | não (padrão `2000-01-01`) | filtro do resumo impresso; formato `YYYY-MM-DD`, outro formato encerra com erro. |
| `WAREHOUSE_USUARIO`, `WAREHOUSE_SENHA` | só para o warehouse real | credenciais vêm do ambiente/secret manager, nunca de `pipeline/config.ini`. |

Camadas (SQLite, tudo em uma transação; em falha nada é publicado):
- `raw_pedidos`: cópia do CSV, recriada a cada execução (rodar 2x dá o mesmo resultado). Contém CPF: uso restrito.
- `sql/00_normalizacao`: view temporária com status `TRIM+UPPER`, CPF só dígitos, valor em centavos, sem cópias idênticas.
- `stg_pedidos`: 1 linha por pedido (versão de maior `atualizado_em_utc`); `dia_venda` = data de criação em UTC-3 fixo. Contém CPF (`cliente_cpf_digitos`): uso restrito.
- `fct_vendas_diarias` (BI): `dia`, `qtd_pedidos`, `valor_total_centavos`; só pedidos `PAGO`, inclusive sem cliente.
- `dim_clientes` (CRM): `cliente_id` (HMAC-SHA256 hex de 64 caracteres do CPF só com dígitos), `qtd_pedidos`, `valor_total_centavos`, `recorrente`. Sem CPF.

Execução: tudo roda em uma transação `BEGIN IMMEDIATE`; o resumo é impresso antes do `COMMIT` (se a impressão falhar, nada é publicado). Uma segunda execução simultânea no mesmo banco falha na hora, sem mexer nos dados. Não há backfill parcial nem janela de datas: o CSV inteiro é recarregado a cada execução e `DATA_INICIO` só filtra o resumo impresso.

Códigos de saída de `scripts/run_pipeline.py` (mensagem em uma linha `ERRO: ...` ou `ERRO SQL: ...` no stderr, sem traceback; em toda falha o banco fica como estava):
| exit | significado | ação esperada |
|---|---|---|
| 0 | marts publicados | nenhuma |
| 2 | dado de entrada ou ambiente inválido (lista abaixo, config ausente, CSV ilegível) | corrigir a fonte ou o ambiente citado na mensagem e rodar de novo; não editar os marts à mão |
| 1 | erro SQL, outra execução em andamento ou erro inesperado | se "em andamento", aguardar a outra execução e rodar de novo; senão, abrir chamado para o time de dados com a mensagem |

Falhas intencionais (exit 2, banco fica como estava):
- `SALT_CLIENTE_ID` ausente ou vazio (BR-012), ou com menos de 32 bytes quando `env` não é `dev`.
- Mesmo `pedido_id` e `atualizado_em_utc` com conteúdo diferente: empate de versão (BR-011). Cópias idênticas e diferenças só de caixa/espaço no status não são empate.
- `valor` fora do formato `^\d+\.\d{2}$`, `pedido_id` não numérico ou timestamp inválido.
- **PREMISSA** (BR-003/BR-011): cópias são comparadas pelo texto do timestamp. O mesmo instante em formatos diferentes (`2026-11-01T13:05:00Z` e `2026-11-01T13:05:00.000Z`) na mesma versão de um pedido é tratado como empate e o pipeline para (falha segura). Se o ERP passar a variar o formato, normalizar o timestamp antes de mudar esta regra.

Mudanças de contrato para os consumidores (avisar antes de publicar):
- BI: `valor_total` (REAL, reais) virou `valor_total_centavos` (INTEGER, centavos). `dia` passa a ser o dia de criação em Brasília (UTC-3): vendas entre 00:00 e 02:59 UTC vão para o dia anterior. Só `PAGO` conta (antes entravam PENDENTE e ESTORNADO).
- CRM: `cliente_cpf` saiu; a chave agora é `cliente_id` (sem conversão possível para CPF sem o salt). Métricas só de pedidos pagos.
- `recorrente` = 2 ou mais pedidos pagos, sem janela de tempo: **PREMISSA** (BR-010) aguardando confirmação da Controladoria.
