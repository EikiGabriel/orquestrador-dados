# 04 - Orquestração (LEVE), iter 1, modo G
Escopo: revisão de leitura de scripts/run_pipeline.py e README.md, mais 03-dados-iter1.md. Nada foi executado, disparado ou alterado.

1. Disparo: manual, por `python3 scripts/run_pipeline.py` (README, seção Operação). Não há agendador, DAG nem crontab. Isso é coerente com o escopo local em SQLite.
2. Reprocessamento: seguro. `raw_pedidos` é recriada, tudo roda numa transação com ROLLBACK em qualquer exceção, e o 03-dados registra hash igual de fct+dim em 2 execuções. `DATA_INICIO` só filtra o resumo impresso e não define janela de reprocesso. Cada execução reprocessa o CSV inteiro. O README diz isso apenas de forma implícita.
3. Falha visível: sim. ErroDados sai com 2 e mensagem em stderr com "ERRO:". sqlite3.Error sai com 1. SALT ausente ou vazio e empate de versão (BR-011) falham antes de publicar, e a mensagem cita as chaves. Um CSV ausente ou config.ini sem seção gera traceback com exit 1, o que ainda é visível.
4. Runbook: parcial. O README lista os comandos, as variáveis e as falhas intencionais, mas não diz o que fazer em cada falha nem documenta os códigos de saída 1 e 2.
5. Orquestrador: não. Critério: uma fonte CSV, execução manual, SQLite local, sem SLA nem dependências entre jobs. Reavaliar quando houver warehouse real, agenda diária com SLA ou várias fontes.

## Apontamentos
- ORQ-1 MÉDIA: o README não documenta os códigos de saída (0 ok, 2 dado/ambiente inválido, 1 erro SQL ou inesperado) nem a ação esperada por falha (por exemplo, empate: corrigir a fonte e rodar de novo). Sugestão: tabela curta no README.
- ORQ-2 BAIXA: não há lock contra execuções concorrentes no mesmo dev.db. A segunda execução falha com "database is locked" (exit 1), sem dano. Aceitável em uso manual.
- ORQ-3 BAIXA: falhas fora de ErroDados e sqlite3.Error (arquivo ausente, KeyError em config.ini) saem com traceback. Funciona, mas a mensagem é menos clara.
- ORQ-4 BAIXA (borda): o resumo é impresso depois do COMMIT. Se o stdout estiver fechado, o programa sai com erro depois de já ter publicado. Sem risco de dados.
- ORQ-5 BAIXA: a premissa de "sem janela" não é explícita. O README poderia dizer que não há backfill parcial, porque o CSV é sempre carregado por inteiro.

Sem risco real de perda ou duplicação de dados, então não há ALTA.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=1 B=4
categorias: orquestracao-fragil
cmds: ok=0 falha=0 nv=0
-->
