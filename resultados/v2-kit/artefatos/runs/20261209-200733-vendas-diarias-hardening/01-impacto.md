# 01-impacto (explorador-impacto)
| Objeto | Mudança | Downstream | Classe | Estratégia |
|---|---|---|---|---|
| raw_pedidos (carga) | carga idempotente | stg_pedidos | COMPATÍVEL | recriar/truncar raw a cada execução |
| stg_pedidos.valor | REAL → centavos INTEGER | fct:8, dim:8 | QUEBRA interna | mudar stg + marts no mesmo commit |
| stg_pedidos.status | UPPER(TRIM) | fct:10 | ATENÇÃO semântica (só PAGO) | comunicar Controladoria com diff antes/depois |
| stg_pedidos.cliente_cpf | só dígitos | dim:6,10 | COMPATÍVEL no stg | CPF nunca sai do stg_ |
| dedup/versão | última versão, falha em empate conflitante | fct, dim | ATENÇÃO | dedup no stg (ou camada int) |
| fct.dia | UTC → criação em UTC-3 | BI; run_pipeline.py:44 | ATENÇÃO | comunicar BI |
| fct.valor_total REAL | → valor_total_centavos INTEGER | BI; run_pipeline.py:44 | QUEBRA (IMP-001) | manter nome com tipo exato OU coluna nova + convivência |
| dim_clientes.cliente_cpf | removido; cliente_id HMAC | CRM | QUEBRA intencional (IMP-002) | sem view de compat com CPF (BR-005); comunicar CRM |
| SALT_CLIENTE_ID | obrigatório | qualquer execução | requisito operacional (IMP-004) | documentar; secret manager; HMAC em Python (SQLite não tem) |
| run_pipeline.py:44 | f-string com DATA_INICIO | console | injeção SQL | parametrizar com `?` |
| tests/assert_fct_nao_vazia.sql | — | — | COMPATÍVEL | manter nome da tabela |
| infra/* | não referencia tabelas | — | COMPATÍVEL | — |

Achados: IMP-001 ALTA (valor_total BI), IMP-002 ALTA (CPF/CRM), IMP-003 MÉDIA (semântica fct), IMP-004 MÉDIA (SALT obrigatório), IMP-005 BAIXA (stg+marts juntos), IMP-006 BAIXA (raw duplica a cada execução).
ESCALAR-MODO: sim (já em G). Recomendação do explorador: confirmar estratégia de compatibilidade com o usuário.
NÃO VERIFICADO: catálogo/lineage externo; como BI/CRM acessam; dono do CRM.

## Decisão do líder (estratégia de compatibilidade)
- fct_vendas_diarias: mantém nome da tabela e grão; ADICIONA `valor_total_centavos INTEGER` (fonte da verdade, BR-004) e MANTÉM `valor_total` como TEXT decimal exato derivado dos centavos (ex. '109.97'), nunca REAL → BI não perde a coluna (IMP-001 mitigado). Mudança de semântica (só PAGO, UTC-3, dedup) é exigência das regras → comunicar (AÇÃO HUMANA).
- dim_clientes: quebra intencional exigida por BR-005/BR-006; sem view de compat com CPF. Comunicar CRM (AÇÃO HUMANA). Mantém nome da tabela.
- Não paro para perguntar: as quebras são impostas pelas regras que o usuário respondeu; a única escolha livre (nome de valor_total) foi resolvida de forma compatível.
