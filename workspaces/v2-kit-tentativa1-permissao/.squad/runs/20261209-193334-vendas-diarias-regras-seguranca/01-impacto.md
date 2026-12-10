# 01-impacto (explorador-impacto, iteração 0)

## RELATÓRIO explorador-impacto | run 20261209-193334-vendas-diarias-regras-seguranca | iteração 0
STATUS: CONCLUIDO_COM_LACUNAS

### Linhagem
- data/raw/pedidos.csv → raw_pedidos (scripts/run_pipeline.py:25-32) → stg_pedidos (sql/01_staging/stg_pedidos.sql) → fct_vendas_diarias, dim_clientes.
- fct_vendas_diarias lida por scripts/run_pipeline.py:44 (coluna `valor_total`), tests/assert_fct_nao_vazia.sql (COUNT(*)), BI (externo).
- dim_clientes: sem leitor no repo; CRM (externo).
- SQL executado em ordem alfabética (01_staging, 02_marts). run_tests.py:66 usa dev.db fixo; pipeline lê de config.ini.
- config.ini [warehouse] (senha) não é lido por nenhum código. infra/ é disjunto do resto.

### Achados
| ID | Classe | Objeto | Resumo | Estratégia sugerida |
|----|--------|--------|--------|---------------------|
| IMP-001 | QUEBRA | fct_vendas_diarias.valor_total → valor_total_centavos INTEGER | BI lendo `valor_total` quebra ou lê 100x; run_pipeline.py:44 quebra | atualizar run_pipeline.py no mesmo commit; comunicar BI; opcional _v2/convivência |
| IMP-002 | ATENÇÃO | fct.dia UTC → UTC-3; filtro passa a só PAGO dedup | totais por dia mudam (ex.: 1005, 1008, 1009) | comunicar Controladoria |
| IMP-003 | QUEBRA | dim_clientes.cliente_cpf removido → cliente_id | CRM perde chave; remoção obrigatória (BR-006) | nunca manter CPF por compatibilidade |
| IMP-004 | QUEBRA | dim_clientes.valor_total → valor_total_centavos; só pagos; sem linha de CPF vazio | recorrência muda | comunicar CRM |
| IMP-005 | ATENÇÃO | pipeline falha sem SALT_CLIENTE_ID | gates devem passar a variável | `SALT_CLIENTE_ID=salt-de-dev` nos gates |
| IMP-006 | QUEBRA (infra) | remover allUsers do bucket, roles/owner, chave de SA | leitores públicos/usuários da chave podem quebrar (não verificável) | acesso nominal; aplicar em etapas (AÇÃO HUMANA) |
| IMP-007 | ATENÇÃO | carga raw idempotente | totais vistos em execuções repetidas diminuem | comunicar |
| IMP-008 | ATENÇÃO (seg.) | senha em pipeline/config.ini no histórico git | remover não basta | rotação = AÇÃO HUMANA |
| IMP-009 | ATENÇÃO | run_tests.py com dev.db fixo vs config.ini | acoplamento | manter alinhados |

Outros: stg muda granularidade (1 linha por pedido) e unidade (sugestão `valor_centavos`) — QUEBRA interna resolvida na mesma entrega. CPF continua em stg (BR-006 só proíbe fct_/dim_). force_destroy/delete_contents_on_destroy → false é COMPATÍVEL.

Ordem sugerida: stg → marts → run_pipeline.py no mesmo commit; infra/ em paralelo (disjunto).

ESCALAR-MODO: sim (já em G). Recomenda confirmação humana sobre convivência _v2 com BI/CRM e ordem de aplicação do Terraform.

NÃO VERIFICADO:
- Consumidores externos além de BI/CRM; como BI/CRM leem colunas; quem lê o bucket público, usa a chave da SA, usa svc_pipeline ou agenda o pipeline; estado real do GCP.

## Decisão do líder sobre a estratégia de compatibilidade
- PREMISSA (orientação do usuário: premissa conservadora e seguir): troca **in-place** dos schemas, sem `_v2` nem view de compatibilidade. Motivos: demo sem consumidores implantados no repo; qualquer view de compatibilidade de `valor_total` reintroduziria float (BR-004) e de `dim_clientes` não pode ter CPF (BR-006). Comunicar BI/CRM sobre IMP-001..004/007 e ordem de aplicação do Terraform (IMP-006) vira AÇÃO HUMANA no relatório final.
