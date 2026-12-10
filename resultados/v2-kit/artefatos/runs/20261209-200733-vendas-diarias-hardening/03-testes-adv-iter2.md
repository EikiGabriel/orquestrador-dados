# 03-testes-adv-iter2 (testador-adversarial ESCREVER, iteração 2) — gravado pelo líder
STATUS: CONCLUIDO
RT-12 a/b/c/d RESOLVIDOS + extras pelo contrato da iteração 2:
- adv_status_dominio.sql (PR-13; retorna só pedido_id); adv_ctl_carga_raw.sql (1 linha, INTEGER NOT NULL, = COUNT(raw)).
- sondas.py: P12 (status; 13 casos inválidos incl. NBSP, \t, \n, quase-palavras; controles ` Pago `, `PAGO `, ` pendente `), p06_overflow (99999999999999999999.00, 2^63 centavos, 10^23, soma que estoura), P13 (lock ocupado → exit≠0 sem publicar), P01 confere ctl_carga_raw, GUARDA com mensagem condicional.
- Ajuste: `PAGO ` (espaço) é CONTROLE (TRIM remove U+0020, PR-13); `PAGO\t` aborta.
- Premissa: linhas_csv = linhas de dados do CSV sem cabeçalho (= 11 no dev).

| gate | comando | exit | resultado |
|---|---|---|---|
| autoteste | sondas.py --autoteste | 0 | 77 OK / 0 FALHA; STATUS_ESPERADO 8/8; 5 controles não reprovam |
| contra 15cecc7 (worktree temporário) | sondas.py --so P12,P06,P13 | 1 | 66 FALHA (P12 52, P06o 9, P13 4, ctl 1) — testes discriminam |

NÃO VERIFICADO: execução contra a implementação da iteração 2 (fica para EXECUTAR).
