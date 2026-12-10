# 02 — Plano
run: 20261209-174932-vendas-diarias-pronto | autor: líder

## Itens por dono

### eng-dados (sql/, scripts/, tests/, pipeline/config.ini, .gitignore)
| Item | Descrição | CAs |
|------|-----------|-----|
| D1 | `stg_pedidos`: 1 linha por pedido (última versão), status TRIM+UPPER, `valor_centavos INTEGER` sem passar por REAL | CA-1, CA-4, CA-6, CA-7 |
| D2 | `fct_vendas_diarias`: só PAGO, dia = `DATE(criado_em_utc,'-3 hours')`, `valor_total_centavos` + `valor_total` TEXT; inclui pedido sem cliente | CA-2, CA-3, CA-8, CA-9, CA-11 |
| D3 | `dim_clientes`: `cliente_id` = sha256(salt + cpf_digitos) via função Python registrada; sem CPF; só válidos com CPF; (opcional) `recorrente` | CA-12..CA-17, CA-19 |
| D4 | `run_pipeline.py`: falha sem `SALT_CLIENTE_ID` (vazio = ausente) antes de gravar; raw recriada a cada run (idempotência); `DATA_INICIO` validado e parametrizado; fórmula documentada | CA-17c, CA-18, CA-20, CA-22 |
| D5 | `run_tests.py`: exige salt; registra `so_digitos`, `sha256_hex`, `cliente_id_esperado` | CA-14, CA-16, CA-18 |
| D6 | Testes `tests/assert_*.sql` genéricos para CA-1..CA-19 (+ prova negativa CA-5 em banco temporário, não commitada) | CA-1..CA-19 |
| D7 | `pipeline/config.ini` sem senha (credencial via env); `.gitignore` com dev.db, .env*, *.tfstate*, .terraform/; salt de dev fora do repo | CA-21, CA-23, CA-24 |

### eng-infra (infra/)
| Item | Descrição | CAs |
|------|-----------|-----|
| I1 | Bucket raw: sem `allUsers`, UBLA true, `public_access_prevention = "enforced"`, sem `force_destroy` | CA-25, CA-27 |
| I2 | Dataset sem `delete_contents_on_destroy` | CA-27 |
| I3 | SA com papéis mínimos (P-9), sem `roles/owner`, sem chave nem output de chave | CA-26 |
| I4 | Labels owner/env/dominio via variáveis (owner placeholder "time-dados") | CA-28 |

## Dependências e paralelismo
- Infra e dados são independentes → build em **paralelo**.
- Dentro de dados: D4/D5 antes de rodar os testes D6 (funções registradas).

## Gates esperados
- eng-dados: `rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py`; idempotência (2 execuções + testes); `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py`; comandos dos CA-18, 20, 21, 22, 23, 24; sqlfluff (opcional).
- eng-infra: `terraform -chdir=infra fmt -check -recursive`; `init -backend=false` + `validate`; checkov se disponível. Proibido apply/destroy/import.

Obs.: os gates de dados em `.squad/project.md` precisam do prefixo `env SALT_CLIENTE_ID=salt-de-dev` (ação humana/registrada no final).
