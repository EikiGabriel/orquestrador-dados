# Perfil: data/raw/pedidos.csv (alimenta raw_pedidos)

- Data do perfil: 2026-12-09 (validade 30 dias, vence 2027-01-08)
- Run: 20261209-193334-vendas-diarias-regras-seguranca
- Método: leitura direta do CSV (ferramenta Read, arquivo inteiro de 11 linhas de dados) e Grep para CR/não-ASCII. dev.db não existe. Bash foi negado pelo ambiente, então não há script executado. Para reproduzir: leitura com `python3 -I` e o módulo csv sobre o arquivo.
- LGPD: este relatório não reproduz CPFs. Só padrões e contagens.

## Volume e chaves
- 11 linhas, 9 pedido_id distintos (1001 a 1009). Período de criado_em: 2026-11-01T13:05Z a 2026-11-02T21:00Z. Final de linha LF, sem CR, sem não-ASCII, 6 campos em todas as linhas.
- Duplicatas: 1003 (2 versões divergentes: PAGO -> CANCELADO, atualizado_em diferente); 1006 (2 linhas idênticas).
- Empates de atualizado_em_utc com conteúdo diferente: 0.

## Colunas
| coluna | vazios | distintos | formato | min/max |
|---|---|---|---|---|
| pedido_id | 0 | 9 | inteiro de 4 dígitos | 1001 / 1009 |
| cliente_cpf | 1 de 11 linhas (pedido 1007) | 7 | 10 preenchidos, todos NNN.NNN.NNN-NN (com máscara) | n/a |
| status | 0 | 5 brutos | ver domínio | n/a |
| valor | 0 | 9 | decimal com ponto, exatamente 2 casas, sem vírgula, sem negativo, sem zero | 0.10 / 250.00 |
| criado_em_utc | 0 | 9 | `YYYY-MM-DDTHH:MM:SSZ`, 100% com Z | 2026-11-01T13:05:00Z / 2026-11-02T21:00:00Z |
| atualizado_em_utc | 0 | 10 | mesmo formato, 100% com Z | 2026-11-01T13:05:00Z / 2026-11-02T21:00:00Z |

atualizado_em_utc >= criado_em_utc em todas as linhas.

## Domínio de status (linhas)
- Bruto: PAGO 7, pago 1, CANCELADO 1, ESTORNADO 1, PENDENTE 1 (total 11). Sem espaços sobrando nesta amostra.
- Normalizado (TRIM+UPPER): PAGO 8, CANCELADO 1, ESTORNADO 1, PENDENTE 1.
- Pós-dedup (última versão por pedido, 9 pedidos): PAGO 6 (1001, 1002, 1005, 1006, 1007, 1008), CANCELADO 1 (1003), ESTORNADO 1 (1004), PENDENTE 1 (1009).

## Fuso e meia-noite
- Todos os timestamps em UTC com Z. Sem offset explícito, sem formato misto.
- Pedidos que mudam de dia ao converter para UTC-3: 1 (1005, 2026-11-02T01:30Z -> 2026-11-01). Nenhum outro criado antes de 03:00Z. O 1009 (21:00Z) fica no mesmo dia em BRT, mas não é válido de qualquer forma.

## Dia BRT dos pedidos válidos (PAGO, última versão, dedup)
- 2026-11-01: 1001, 1002, 1005 -> 3 pedidos, 1990 + 10 + 4999 = 6999 centavos
- 2026-11-02: 1006, 1007, 1008 -> 3 pedidos, 12000 + 3550 + 1000 = 16550 centavos
- Em UTC puro seria 2 pedidos em 11-01 e 4 em 11-02 (efeito de BR-002).

## Dinheiro
- 100% com 2 casas, ponto decimal, sem negativo, sem zero, sem vazio. Há centavos "perigosos" em float (0.10, 0.20, 19.90, 49.99). BR-004(b) retorna 0 linhas nesta amostra.

## Relações
- Sem outra tabela; CPF só existe nesta fonte. 7 CPFs distintos, 1 deles com 2 pedidos pagos válidos (1001, 1005). BR-010(c): 0 linhas com caracteres fora de dígito, ponto, hífen e espaço.
