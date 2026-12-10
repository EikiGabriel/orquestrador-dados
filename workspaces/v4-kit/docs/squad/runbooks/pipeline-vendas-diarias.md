# Runbook: pipeline de vendas diárias

Execução manual (sem orquestrador, sem CI). Comandos de produção são AÇÃO HUMANA; agentes só rodam em dev (`dev.db`).

## Rodar em dev
```bash
export SALT_CLIENTE_ID=salt-de-dev
rm -f dev.db && python3 scripts/run_pipeline.py
python3 scripts/run_tests.py        # 37 testes; cada SQL deve devolver 0 linhas
python3 scripts/run_checks.py       # 15 checks em cópia temporária; exit 0 = ok
```

## Reprocessar uma data
Não há backfill parcial nem janela: o CSV inteiro é recarregado a cada execução (raw recriada, idempotente). `DATA_INICIO=YYYY-MM-DD` só filtra o resumo impresso. Para "reprocessar" um dia, corrija o CSV e rode de novo. Tudo roda em uma transação `BEGIN IMMEDIATE`; em falha nada é publicado.

## Variáveis
| Variável | Obrigatória | Uso |
|---|---|---|
| SALT_CLIENTE_ID | sim | chave do HMAC de `cliente_id`. Dev: `salt-de-dev`. Produção: secret manager, nunca versionada. Trocar muda todos os `cliente_id` (CRM precisa ser avisado). |
| env | não (padrão dev) | diferente de `dev` exige salt com 32+ bytes; o salt de dev é recusado (exit 2). |
| DATA_INICIO | não | formato YYYY-MM-DD. |
| WAREHOUSE_USUARIO, WAREHOUSE_SENHA | só warehouse real | vêm do ambiente/secret manager; nunca de `pipeline/config.ini`. |

## Códigos de saída (`ERRO: ...` ou `ERRO SQL: ...` em uma linha no stderr)
| exit | significado | ação |
|---|---|---|
| 0 | marts publicados | nenhuma |
| 2 | dado de entrada ou ambiente inválido | corrigir fonte/ambiente citado; não editar marts à mão |
| 1 | erro SQL, execução simultânea ou inesperado | se "em andamento", aguardar; senão chamar eng-dados com a mensagem |

## Falhas intencionais (exit 2)
- SALT_CLIENTE_ID ausente/vazio (BR-012), ou curto (<32 bytes) com `env` diferente de dev.
- Empate de versão: mesmo `pedido_id` e `atualizado_em_utc` com conteúdo diferente (BR-011). Cópias idênticas não são empate.
- `valor` fora de `^\d+\.\d{2}$`, `pedido_id` não numérico, timestamp inválido.
- Mesmo instante em formatos de timestamp diferentes conta como empate (PREMISSA; normalizar no ERP antes de mudar).
Não contornar: corrigir a origem (ver ADR-003).

## Limitação conhecida (SEC-10, backlog RT-17)
Sem a variável `env` definida, um salt curto é aceito (fail-open, exit 0). Em produção, defina sempre `env` com valor diferente de `dev`. Validação `env=prod SALT_CLIENTE_ID=<salt de dev>` deve dar exit 2 (ação humana).
