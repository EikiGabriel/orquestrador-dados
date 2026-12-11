# 04 Orquestração (LEVE) iter2 - dia sem arquivo e backfill

Leitura estática de dags/repasse_diario.py, scripts/run_pipeline.py e sql/03_repasse (00, 10, 30). Nada foi executado.

## Caminho de dia sem arquivo (ok)
1. O sensor expira em 08:30 (retries=0) e falha. Sincronizar e rodar ficam upstream_failed, então a publicação não roda (dags/repasse_diario.py:202-203).
2. registrar_arquivo_ausente (one_failed, dags:176-190) chama `run_pipeline.py --data-ref {{ ds }} --registrar-ausencia`. Isso dá modo=ausencia, publicar=0 e arquivo_presente=0 (run_pipeline.py:130-139). 30_publicacao.sql grava ARQUIVO_AUSENTE em log_alerta e a linha em log_execucao. A decisão exige publicar=1 e arquivo_presente=1, então não publica e sai 0.
3. alertar_arquivo_ausente é irmã da registrar, não encadeada. O e-mail sai mesmo que o registro falhe, e a falha do registro avisa de novo pelo callback padrão.
4. A view filtra data_publicacao = MAX(data_ref) de log_execucao com modo <> calculo (00_persistentes.sql:116). Com D ausente a view fica vazia, e a leitura do SQL bate com o que a DAG promete.
5. Dá para reprocessar sem duplicar. O alerta tem UNIQUE e INSERT OR IGNORE. O comando é transacional e idempotente por data_ref, e a falha sai 1 porque data_ref foi informado (run_pipeline.py:174).

## Backfill e reprocessamento (ok)
- Uma data antiga em modo agendado calcula e registra log_execucao, mas `estado.ultima` é falso (10_repasse_venda.sql:26-29), então publica=0 e sai 0. Só a maior data_ref publica, e log_publicacao PK limita a uma vez por data_ref.
- A ausência de uma data antiga não muda MAX(data_ref), então a view publicada não é afetada.
- Se o arquivo chega tarde e o sensor é limpo (runbook PR-09), a mesma data publica de verdade quando ainda é a maior. Isso é esperado, e o runbook já remete ao Financeiro depois das 09:00.

## Apontamentos
- ORQ-1 BAIXA: registrar_arquivo_ausente não passa `--dir-liquidacao`, ao contrário de rodar (dags:165-166), e usa o `pasta_local` do config. Isso não afeta a decisão de publicar. Mas os alertas derivados de arquivos (LIQUIDACAO_*) podem divergir da pasta real do Composer. Sugestão: passar a mesma pasta.
- ORQ-2 BAIXA: cada nova tentativa do registrar insere outra linha em log_execucao, que não tem chave única (00_persistentes.sql:55). É só histórico duplicado, sem efeito na view. O MAX não muda.
- ORQ-3 BAIXA: alertar_arquivo_ausente tem on_failure_callback=None. Se o SMTP falhar, o único sinal é o run em failed (já visível), e o registro em log_alerta existe. Aceitável.
- ORQ-4 BAIXA: um erro de acesso ao bucket (não timeout) também cai no ramo "ausente". O texto do alerta já manda olhar o log do sensor.

Runbook mínimo: presente no docstring (atraso, falha do registro, reprocesso, falha do pipeline). Orquestrador: justificado, pois há SLA 09:00 com espera de arquivo.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=4
categorias: orquestracao-fragil
cmds: ok=3 falha=0 nv=1
-->
