# 01 - Impacto (Modo G) - somente leitura

## Inventário (git grep -n -i, sem variação de schema encontrada)
Escritores
- stg_pedidos: sql/01_staging/stg_pedidos.sql:2-12 (DROP+CREATE; lê raw_pedidos:12). raw_pedidos é carregada em scripts/run_pipeline.py:25-33 (append a cada execução, sem truncar).
- dim_clientes: sql/02_marts/dim_clientes.sql:2-10 (lê stg_pedidos:9)
- fct_vendas_diarias: sql/02_marts/fct_vendas_diarias.sql:2-11 (lê stg_pedidos:9)
Leitores
- fct_vendas_diarias: scripts/run_pipeline.py:44 (resumo); tests/assert_fct_nao_vazia.sql:2-3
- dim_clientes: nenhum leitor no repo além do CRM declarado (.squad/project.md:6)
- stg_pedidos: só os dois marts
- Não existem DAGs, modelos dbt, consultas de BI, nem docs além de README.md:43 (exemplo).
- Execução em ordem alfabética de sql/** (run_pipeline.py:36); config em pipeline/config.ini:1-4.
- Histórico: git log -S'cpf' só mostra cffc1d1 (estado inicial); nada anterior.

## MAPA DE IMPACTO
| objeto | mudança | upstream | downstream | classe | estratégia |
|---|---|---|---|---|---|
| dim_clientes.cliente_cpf | remover CPF; entra cliente_id HMAC-SHA256 (BR-005/006) | stg_pedidos.cliente_cpf (stg_pedidos.sql:7); dim_clientes.sql:6 | CRM (project.md:6), chave de join do CRM | QUEBRA | Coluna removida e chave trocada. Convivência: publicar dim_clientes_v2 (cliente_id) e migrar o CRM. NÃO manter view com CPF (viola BR-005). O CRM precisa recarregar a chave, pois não há mapeamento CPF->id sem o salt. |
| dim_clientes (linhas) | filtrar pagos, versão vigente, só CPF identificado (BR-009) | stg_pedidos | CRM | ATENÇÃO | Contagens e valores mudam (CANCELADO e PENDENTE saem; NULL/vazio sai). Avisar o CRM; coluna `recorrente` nova anulável/compatível. |
| fct_vendas_diarias.valor_total | REAL -> DECIMAL(,2)/centavos (BR-004) | stg_pedidos.sql:9 | BI (run_pipeline.py:44) | ATENÇÃO se DECIMAL(,2); QUEBRA se centavos inteiros | Preferir DECIMAL(,2) (mesma unidade). Se for em centavos, usar valor_total_centavos novo e manter valor_total durante a convivência. |
| fct_vendas_diarias.dia | dia = criado_em_utc - 3h (BR-002); hoje DATE(criado_em_utc) em UTC (fct:6,11) | stg_pedidos.criado_em_utc | BI | ATENÇÃO | Mesmo nome e tipo, semântica nova: vendas entre 00:00-02:59Z migram para o dia anterior; histórico muda. Comunicar o BI e reprocessar. Não dá para convivência por nome; se o BI exigir comparação, expor dia_utc temporário. |
| fct_vendas_diarias (linhas) | dedup por versão vigente (BR-003) + só PAGO normalizado (BR-001) | stg_pedidos (hoje há duplicatas, ex.: pedido 1003 CSV:4-5) | BI | ATENÇÃO | Mesmo schema, totais e qtd mudam (hoje `<> 'CANCELADO'` conta PENDENTE e "pago" fora do padrão). Divulgar delta ao BI. |
| fct_vendas / stg_pedidos_atual | tabelas novas | stg_pedidos | marts | COMPATÍVEL | Sem consumidor atual. |
| stg_pedidos.valor | REAL -> exato | raw_pedidos.valor | só marts | ATENÇÃO (interno ao squad) | Sem consumidor externo. |
| stg_pedidos.cliente_cpf | permanece (camada restrita, BR-005) | raw_pedidos | dim_clientes | COMPATÍVEL | Garantir que nenhuma view de consumo o exponha. |
| raw_pedidos (carga) | tornar idempotente (truncar/recriar a cada execução) | CSV | stg_pedidos | ATENÇÃO | Hoje cada rodada duplica linhas (run_pipeline.py:25-33); corrige duplicidade, mas muda totais. |
| pipeline sem SALT_CLIENTE_ID | falha (BR-012) | env | dim_clientes | ATENÇÃO | Quem executa o pipeline precisa definir a variável (dev: salt-de-dev). Falhar antes de recriar dim_clientes. |

## Achados
- IMP-1 (ALTA, QUEBRA): remover cliente_cpf e trocar por cliente_id em dim_clientes quebra o CRM (consumidor fora do squad). Estratégia: dim_clientes_v2 com cliente_id e período de convivência combinado com o CRM. A dim_clientes antiga com CPF não pode seguir como consumo (BR-005), então a convivência é só de migração, curta e acordada.
- IMP-2 (MÉDIA, ATENÇÃO): mudança do dia da venda para UTC-3 reclassifica valores entre dias para o BI. Estratégia: comunicar, reprocessar o histórico, comparar antes e depois.
- IMP-3 (MÉDIA, ATENÇÃO): tipo de valor_total. Escolher DECIMAL(,2) para não virar QUEBRA para o BI. Em SQLite use TEXT/INTEGER com cuidado; REAL é proibido.
- IMP-4 (MÉDIA, ATENÇÃO): filtro de status e dedup alteram qtd_pedidos e valor_total do BI e de dim_clientes.
- IMP-5 (MÉDIA, ATENÇÃO): raw_pedidos acumula a cada execução (run_pipeline.py:32); sem corrigir, a dedup mascara o problema, mas o volume cresce.
- IMP-6 (BAIXA, ATENÇÃO): run_pipeline.py:44 interpola DATA_INICIO no SQL (injeção). Interno ao squad.

## Segurança em infra/ e config (para o agente seguranca/eng-infra)
- pipeline/config.ini:10 senha em claro `[REDACTED]` versionada (commit cffc1d1; permanece no histórico, rotacionar); usuario/host nas linhas 8-9. Mover para secret manager/env.
- infra/main.tf:25-29 bucket de CSVs com CPF e member `allUsers` (exposição pública, crítico). Remover; usar grupo do time de dados (definição do grupo é ação humana, BR-013).
- infra/main.tf:21 `uniform_bucket_level_access = false`; deveria ser true. Também faltam public_access_prevention e criptografia/versionamento.
- infra/main.tf:20 `force_destroy = true` e :34 `delete_contents_on_destroy = true`: destruição de dados em um apply (QUEBRA de recurso). Pôr false/proteger com lifecycle prevent_destroy.
- infra/main.tf:42-46 service account com `roles/owner` no projeto; reduzir para o mínimo (bigquery.dataEditor no dataset, storage.objectViewer no bucket).
- infra/main.tf:48-55 chave de SA exportada e guardada no state (private_key); preferir Workload Identity/sem chave.
- .gitignore (linhas 1-3) não ignora dev.db nem .env; dev.db contém CPF em stg_pedidos/raw_pedidos.
- data/raw/pedidos.csv versionado com CPFs; confirmar se são sintéticos.
- main.tf não declara o dataset com ACL nem o dim_clientes/fct (sem IaC de tabelas).

## ESCALAR-MODO: sim
Já está em Modo G. Motivo da escalada em relação ao que foi pedido: existe QUEBRA com consumidor externo (CRM) e exposição pública de dados pessoais/credenciais. Exigem decisão humana: janela/convivência com o CRM, rotação da senha, GRANT/IAM (BR-013).

## NÃO VERIFICADO
- Consultas/dashboards do BI e jobs do CRM: não estão no repo; .squad/context/contexto.md tem a tabela de consumidores e SLAs vazia (só project.md:6 cita BI e CRM). Não foi possível confirmar colunas, filtros ou frequência de uso.
- Estado real da infra aplicada em GCP (bucket/IAM existentes): só o código foi lido.
- Se a senha de config.ini está em uso real ou foi copiada para outros repositórios.
- Origem dos CPFs do CSV (reais ou sintéticos).

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=1 M=5 B=0
categorias: quebra-de-consumidor
cmds: ok=4 falha=0 nv=0
-->
