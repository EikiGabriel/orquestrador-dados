# ADR-005: separação do dataset `vendas_interno` com ACL autoritativa

- **Status:** aceita. Regras: BR-005, PR-6 (complemento, RT-11 e RT-13). Achados SEC-004, SEC-008.
- **Contexto:** `raw_*` e `stg_*` têm CPF. No mesmo dataset de consumo, a ACL padrão do BigQuery daria leitura e escrita a todos os papéis do projeto.
- **Decisão:** dois datasets. `vendas` guarda só `fct_*`/`dim_*`. `vendas_interno` guarda `raw_*`, `ctl_carga_raw`, `stg_*`, com blocos `access` **autoritativos**: OWNER `projectOwners`, WRITER a SA `pipeline-vendas`, READER por `var.leitores_interno` (grupos, validados, padrão vazio). O binding IAM `pipeline_vendas_interno_editor` foi removido por conflitar.
- **Alternativas:** um dataset só com views (o CPF ficaria no mesmo escopo de acesso); IAM não autoritativo (mantém a ACL padrão aberta).
- **Consequências:** o apply **revoga** `projectReaders`, `projectWriters` e qualquer acesso manual existente: revisar o plan (update in-place esperado, NÃO VERIFICADO). Enquanto `leitores_interno` estiver vazio, só `projectOwners` e a SA acessam. Papéis no nível do projeto ainda valem (BR-AUD-08, ação humana). O dev em SQLite só separa logicamente (BR-AUD-06).
