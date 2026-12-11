# 01-perfil - run 20261211-013013 (modo G), perfilado em 2026-12-11
Objetos: liquidacoes_20261201.csv, vendas.csv, estornos.csv, sellers.csv (perfis em .squad/perfis/). Dev/arquivos locais, só leitura, 100% das linhas (<= 100000).

## Premissas
| PR | Veredito | Evidência / ajuste |
|----|----------|--------------------|
| PR-01 | AJUSTAR | Chave venda_ref+parcela é única exceto L05. Versão = seq_arquivo (maior vence; L05 seq2 taxa 4,00 substitui seq1 5,00). Normalizar venda_ref (tirar 'V-'; 2 linhas sem prefixo). Deduplicar por (venda normalizada, parcela) com max(seq_arquivo); empate = erro. "Mesmo arquivo": seq_arquivo 1 e 2 estão no mesmo arquivo. |
| PR-03 | AJUSTAR + pergunta | Não há status 'DESCREDENCIADO'; só sellers.ativo (true/false). Único caso: S04 ativo=false desde 2026-11-25. Ajustar para ativo=false na linha vigente mais recente. Confirmar com negócio que ativo=false = descredenciado (e não outro motivo). |
| PR-04 | CONFIRMADA | moeda existe; domínio BRL (11) e USD (1, venda 1006); nulos 0, desconhecidas 0. Mantém regra de nulo/desconhecido como MOEDA_INVALIDA. Obs: 1006 tem liquidação (taxa 1,00) que deve ser ignorada. |
| PR-06 | AJUSTAR | Campo status_disputa em estornos; valores ABERTA, PERDIDA (GANHA ausente, mas previsto). Valor do chargeback vem NEGATIVO (-90,00): usar ABS. Sem data de decisão, só ocorrido_em_utc, e sem histórico de status: "repasse do dia da decisão" usa ocorrido_em_utc (convertido a Sao_Paulo) como proxy; confirmar. |
| PR-10 | AJUSTAR | Histórico existe (sellers.csv: seller + valido_desde, 2 sellers com troca), mas sem vigencia_fim (derivar via LEAD) e misturado com ativo. Cobertura OK, sem sobreposição. Construir dim_seller_plano_hist a partir dele. Não bloqueia. |
| PR-02/BR-004 | CONFIRMADA (negativo existe) | Venda 1011 (S03 PRO): 90,00 - 7,20 - 2,25 - 90,00 (chargeback PERDIDA) = -9,45; repasse 2026-12-16 do S03 seria negativo. Trata-se de saldo devedor, não truncar; PR-05 aplica (fora da view). Frequência: 1 de 8 vendas elegíveis. |

## SURPRESAS
| ID | objeto.coluna | achado | evidência | impacto | vira pergunta de regra? |
|----|---------------|--------|-----------|---------|-------------------------|
| S1 | liquidacao.liquidacao_id/seq_arquivo | L05 duplicado, correção com seq_arquivo=2 (taxa 5,00 -> 4,00) | linhas 6 e 13 do arquivo | somar daria taxa dobrada | Não (PR-01 ajustada) |
| S2 | liquidacao.venda_ref | formatos mistos 'V-1001' e '1002' | 2 de 12 linhas sem prefixo | join perde vendas 1002 e 1011 | Não (normalizar) |
| S3 | liquidacao.venda_ref | órfão V-9999 | sem venda | taxa sem venda; ignorar e alertar? | Sim |
| S4 | vendas.1009 | venda aprovada sem linha de liquidação | 1009 S02 60,00 | taxa nula ou zero? repasse pode ser calculado com taxa 0 | Sim |
| S5 | liquidacao.data_liquidacao | parcela 2 da V-1003 com liquidação 12/12/2026 (futura) e arquivo de 01/12 traz datas de 05/11 a 12/12 | linha L04 | arquivo não é "do dia"; reprocessamento por data_ref ambíguo; qual data usar | Sim |
| S6 | vendas.status | 'aprovada ' (minúsculo + espaço); valor é APROVADA, não APROVADO | venda 1002 | filtro exato exclui a venda | Não (BR-006 cobre; ajustar valor na BR) |
| S7 | vendas.criado_em_utc | 1002 às 01:30Z = 09/11 em Sao_Paulo | data_repasse 2026-12-09 e não 12-10 | erro de 1 dia se usar UTC | Não (BR-005) |
| S8 | estornos.valor | negativo | -20,00, -90,00, -300,00 | fórmula soma errada se não usar ABS | Não |
| S9 | estornos.status_disputa | sem data de decisão; sem GANHA no dado | E-02, E-03 | PR-06 depende de proxy | Sim |
| S10 | sellers.ativo | sem status DESCREDENCIADO; S04 inativo desde 2026-11-25 e venda 1007 (05/11) fica retida pela PR-03 | sellers.csv linha 7 | retenção de repasse anterior ao descredenciamento | Sim |
| S11 | sellers.plano | sem vigencia_fim; S02 mudou para PRO em 2026-11-15 | linhas 3-4 | comissão 1003 = 12%, 1004/1009 = 8% | Não |
| S12 | liquidacao x vendas.moeda | venda USD 1006 tem liquidação; arquivo sem moeda | L07 | confirmar que fica em quarentena e a taxa é ignorada | Não (BR-010) |
| S13 | repasse 1011 | repasse negativo (-9,45), chargeback PERDIDA = bruto total e comissão não devolvida (BR-003) | cálculo acima | saldo devedor; não publicar (PR-05) | Sim (PR-05) |

Joins: vendas 1:N liquidação (1003 com 2 parcelas); vendas 1:0..1 estornos; vendas N:1 seller (plano por data via histórico). Órfãos: V-9999; 1009 sem liquidação.
LGPD: CPF cliente 12/12 válidos (5 distintos); CPF de MEI 1/1 válido; nenhum valor em claro neste relatório.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: dado-inesperado
cmds: ok=5 falha=0 nv=0
-->
