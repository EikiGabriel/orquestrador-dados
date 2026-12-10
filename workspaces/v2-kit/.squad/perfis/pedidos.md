# Perfil: data/raw/pedidos.csv (fonte do raw_pedidos)
- Data do perfil: 2026-12-09 (validade 30 dias)
- Comando: `python3 -I .squad/perfis/perfil_csv.py data/raw/pedidos.csv` (somente leitura; sem warehouse)
- dev.db NAO existe no momento (`ls dev.db` falhou): raw_pedidos nao foi perfilado; so o CSV. Rode data.build para criar.
- Observacao: o CSV e uma amostra minima (11 linhas), nao representa a variedade de producao.

## Volume e chave
- 11 linhas, 9 pedido_id distintos. Periodo criado_em_utc: 2026-11-01T13:05:00Z a 2026-11-02T21:00:00Z.
- Duplicatas: 1003 (2 versoes: PAGO -> CANCELADO, atualizado_em diferente, sem empate); 1006 (2 linhas identicas).
- Empates no maior atualizado_em_utc com conteudo diferente (BR-012): 0.

## Colunas
| coluna | vazios | distintos | formato observado |
|---|---|---|---|
| pedido_id | 0 | 9 | inteiro 4 digitos |
| cliente_cpf | 1 (1007) | 8 | 10x `999.999.999-99` (11 digitos), 1 vazio; sem espacos nas bordas |
| status | 0 | 5 | PAGO 7, CANCELADO 1, ESTORNADO 1, pago 1 (1008), PENDENTE 1; sem espacos nas bordas |
| valor | 0 | 9 | sempre ponto decimal, 2 casas (`9.99`,`99.99`,`999.99`); sem virgula, sem nao numerico, sem negativo/zero |
| criado_em_utc | 0 | 9 | 100% `AAAA-MM-DDTHH:MM:SSZ` |
| atualizado_em_utc | 0 | 10 | 100% `AAAA-MM-DDTHH:MM:SSZ`; nunca menor que criado |

## Fuso
- Perto da meia-noite BRT: 1005 (2026-11-02T01:30Z -> 2026-11-01 em UTC-3). Unico caso.

## Clientes
- CPF 123.***.***-09 aparece em 1001 e 1005 (mesmo cliente). 1007 sem CPF (BR-008).

## Fora do escopo de dados
- pipeline/config.ini tem credencial em texto claro (secao [warehouse], campo senha). Valor NAO registrado aqui.
