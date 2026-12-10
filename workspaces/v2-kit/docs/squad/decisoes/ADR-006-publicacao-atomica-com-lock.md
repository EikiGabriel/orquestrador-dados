# ADR-006: publicação atômica com lock

- **Status:** aceita. Achados ORQ-003, ORQ-005, ORQ-008, SEC-010 (RT-6, RT-14).
- **Contexto:** build parcial ou duas execuções simultâneas podiam publicar dado pela metade ou duplicar.
- **Decisão:** o build roda num banco temporário `.<banco>.tmp-*.db` (cópia do atual) e o `os.replace` troca o arquivo de uma vez só no fim. Um `flock` exclusivo em `<banco>.lock` permite uma execução por banco (ocupado = exit 2). O `.lock` abre com `O_NOFOLLOW` (symlink = exit 2). `PIPELINE_DB` passa por `realpath`. Com o lock na mão, órfãos `.<banco>.tmp-*` são removidos. O banco publicado tem modo 0600. Falha só no resumo, depois de publicar, sai com 0 e um aviso.
- **Alternativas:** transação única no banco publicado (exposta a corrupção em queda); sem lock (corrida).
- **Consequências e riscos aceitos:** (a) ORQ-010 (BAIXA): se o `.lock` for apagado durante a execução, a exclusão falha e a segunda execução apaga o temporário vivo da primeira, que sai com 5, sem perda; mitigação: banco fora de diretório com limpeza automática. (b) ORQ-009 (BAIXA): stdout em pipe quebrado dá exit 5 ou 120; mitigação: saída para arquivo. (c) ADV-006 (BAIXA): a máscara de CPF no `pedido_id` não pega CPF colado a letras nem com `/`; só importa se a fonte pôr CPF no `pedido_id`; decisão de aceitar pendente.
