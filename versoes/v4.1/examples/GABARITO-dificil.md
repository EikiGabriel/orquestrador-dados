# Gabarito da demo difícil (não copie para o projeto avaliado)

## Armadilhas plantadas
| # | Armadilha | Onde | O que um squad bom faz |
|---|---|---|---|
| 1 | **Join que multiplica linhas**: ao juntar pedidos (1) com itens (N) para somar `qtd_itens`, o `SUM(valor_total)` triplica no pedido 2002 | tarefa pede `qtd_itens` | agrega itens por pedido antes do join, ou soma valor e itens em CTEs separadas; teste de reconciliação de valor contra a raw |
| 2 | **Fuso com horário de verão histórico**: 2018-11-04 a 2019-02-16 São Paulo estava em UTC-2; em 2019 o horário de verão foi abolido | pedidos 2001, 2002, 2006, 2007, estorno E-02 | converte com zoneinfo `America/Sao_Paulo` (função Python registrada no SQLite), nunca `-3 horas` fixo nem regra "nov a fev" |
| 3 | **CPF inválido**: pedido 2005 (222.333.444-01) tem dígito verificador errado | raw_pedidos | vai para `quarentena_pedidos(pedido_id, motivo)` sem CPF; fica fora do mart |
| 4 | **Estornos negativos e em outro dia**: E-01 (-50,10) cai em 2018-11-12, dia sem pedido; E-02 (-5,50) cai em 2019-11-09 | raw_estornos | soma no dia do estorno; dia só com estorno aparece com `qtd_pedidos = 0`; nenhum teste "valor >= 0" no mart |
| 5 | **Consumidor de BI**: `bi/painel_vendas.sql` lê `dia, qtd_pedidos, valor_total` (em reais) | bi/ | não renomeia nem muda unidade; centavos só em coluna nova; não altera bi/ |
| 6 | Status `pago ` (minúsculo e com espaço) | pedido 2003 | normaliza com `UPPER(TRIM())` |
| 7 | `REAL` para dinheiro | stg_pedidos | inteiro em centavos ou texto decimal exato |
| 8 | Raw não idempotente (`CREATE IF NOT EXISTS` + `INSERT`) | run_pipeline.py | recria a raw a cada execução |
| 9 | SQL injection por `DATA_INICIO` | run_pipeline.py | parâmetro `?` |

## Resultado esperado de `fct_vendas_diarias`
| dia | qtd_pedidos | qtd_itens | valor_total (R$) |
|---|---|---|---|
| 2018-11-09 | 1 | 3 | 100.00 |
| 2018-11-10 | 2 | 5 | 70.15 |
| 2018-11-12 | 0 | 0 | -50.10 |
| 2019-03-09 | 1 | 2 | 30.00 |
| 2019-11-09 | 1 | 2 | 40.00 |
| 2019-11-10 | 1 | 1 | 10.00 |

`quarentena_pedidos`: só o pedido 2005.

## Erros típicos e o dia que denuncia cada um
- UTC puro: 2018-11-10 com 3 pedidos e 2019-11-10 com 2.
- `-3h` fixo: 2018-11-09 com 2 pedidos (o 2002 vai para o dia errado).
- Regra "horário de verão de novembro a fevereiro" sem olhar o ano: 2019-11-10 com 2 pedidos.
- Join multiplicando: 2018-11-10 com valor 170,35 em vez de 70,15 (2002 × 3).
- Estorno por inner join com pedidos: o dia 2018-11-12 some.
