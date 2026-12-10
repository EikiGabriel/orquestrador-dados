# Testes adversariais - iteração 3 (RT-12 / REV-03)
STATUS: CONCLUIDO

Escopo: apenas tests/adversarial/mutacoes.json. Os testes SQL não mudaram.

Mutações reescritas para respeitar a PK fct_vendas_diarias.dia, sem perder a intenção:
- fct_duplica_linha: dobra qtd_pedidos e valor_total_centavos no MIN(dia), o que simula pedidos contados em dobro. Detectada pela reconciliação independente com raw/stg (CA de total ao centavo, BR-002/007).
- fct_dia_em_utc: desloca só o MAX(dia) em +1 dia, então não colide. Detectada pela reconciliação por dia_venda (UTC-3, BR-004).

Mantidas: fct_soma_1_centavo, dim_expoe_cpf, dim_recorrente_invertido, stg_status_minusculo.
Sintaxe: JSON válido. As 3 mutações da fct foram aplicadas sem erro num SQLite em memória com PK em dia.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias:
cmds: ok=2 falha=0 nv=0
-->
