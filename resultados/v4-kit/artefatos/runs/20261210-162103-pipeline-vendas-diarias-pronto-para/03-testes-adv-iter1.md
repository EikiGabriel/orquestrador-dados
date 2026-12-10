# 03 — Testes adversariais, iter 1 (modo G)
STATUS: CONCLUIDO. 15 testes em tests/adversarial/ + mutacoes.json. Escritos so a partir de 01-brief, regras, Contrato (02-plano) e perfil; implementacao nao lida.
Coluna de CPF na staging usada: cliente_cpf_digitos (Contrato). Executar com dev.db gerado por `env SALT_CLIENTE_ID=salt-de-dev`.

## Teste -> CA
- assert_adv_ca03_fct_oraculo_raw -> CA-03 (oraculo independente do raw; BR-001/002/003/004/007/008)
- assert_adv_golden_fct_dev -> CA-03/06/10/15/31 (valores esperados do CSV de dev: 11-01=3/6999, 11-02=3/16550)
- assert_adv_golden_dim_hmac_dev -> CA-24/33/36 (4 cliente_id HMAC pre-calculados com salt-de-dev)
- assert_adv_br009_dim_reconcilia_raw -> CA-33/35/36 (multiconjunto qtd/valor/recorrente por CPF do raw)
- assert_adv_br008_sem_cliente_conta -> CA-29/31/33 (fct - dim = pagos sem CPF, qtd e valor)
- assert_adv_br003_stg_espelha_versao_vigente -> CA-07/08/09/27/34
- assert_adv_br001_stg_status_e_cpf_normalizados -> CA-01/34
- assert_adv_br002_dia_brasilia -> CA-05/06 (dia_venda e fct.dia)
- assert_adv_fct_granularidade_e_formato -> CA-05/12 (1 linha/dia, YYYY-MM-DD, nao vazia)
- assert_adv_br004_sem_float -> CA-11/12/13
- assert_adv_br005_consumo_sem_cpf -> CA-16/17/19 (colunas so do Contrato; sem CPF em nome/valor)
- assert_adv_br006_cliente_id_formato -> CA-23/32
- assert_adv_br010_recorrente -> CA-35/36
- assert_adv_br011_sem_empate_publicado -> CA-38/40
- assert_adv_idempotencia_raw -> CA-54, P-4 (raw = 11 linhas; valor com 2 casas)

## Mutacoes (tests/adversarial/mutacoes.json)
fct_soma_1_centavo, fct_duplica_linha, fct_dia_em_utc, dim_expoe_cpf, dim_recorrente_invertido, stg_status_minusculo.
Checagem previa em banco em memoria (referencia propria montada do CSV, sem dev.db): base 0 falhas; cada mutacao derruba >= 3 testes.

## Limites
- CA-18/20/22/24 (cmd)/25/26/39/41/42 sao de comando, nao de SQL: fora desta suite (CA-52 cobre).
- Golden tests dependem do CSV de dev e do salt-de-dev: mudar o CSV exige atualizar os valores esperados.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias:
cmds: ok=3 falha=0 nv=0
-->
