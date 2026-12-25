# Checklist do revisor

> Erros que já aconteceram **neste projeto**. O `revisor` verifica cada item em toda revisão; os engenheiros leem antes de começar.
> `squad.py final` promove automaticamente categorias com 2+ ocorrências no ledger. Humanos podem adicionar itens.

## Itens base (valem para qualquer pipeline)
- [ ] Nenhum valor monetário em FLOAT/REAL/DOUBLE.
- [ ] Toda conversão de data/hora declara o fuso de origem e o de destino.
- [ ] Toda tabela com chave de negócio tem teste de unicidade.
- [ ] Todo join entre fatos e dimensões tem cardinalidade justificada (sem multiplicar linhas).
- [ ] Nenhum SQL montado com f-string/concatenação de entrada externa.
- [ ] Nenhum dado pessoal em claro em camada de consumo, salvo regra explícita.
- [ ] Nenhum segredo em código ou config versionada.
- [ ] Nenhum acesso público ou papel amplo (owner/editor/admin) na IaC.
- [ ] Reprocessar o mesmo período duas vezes gera o mesmo resultado (idempotência).

## Itens aprendidos neste projeto
- [ ] Teste não fixa valor que depende do ambiente (salt, segredo, data de hoje); HMAC/hash testado por propriedade ou calculado pela config em uso.
- [ ] Coluna lida fora do squad não foi renomeada nem mudou de tipo/unidade sem aprovação humana.
- [ ] Nenhum segredo (valor) em relatório, código, docs ou commit; só arquivo:linha e nome da chave.
- [ ] Todo objeto de consumo tem linhas no lote de dev depois do `data.build` (ou `vazio_ok` com motivo no contrato).
- [ ] O `data.build` sozinho, num dev limpo, gera todas as tabelas e views do contrato.
- [ ] Publicação para terceiro por data D, com histórico e registro de execução; a view mostra só a última execução concluída.
- [ ] Cada modo de falha do plano tem teste que passa (execução interrompida, reexecução, arquivo atrasado, evento tardio).
- [ ] Nenhuma DAG com `now()`, `today()` ou `days_ago()`; data lógica passada ao pipeline.
<!-- adicionados por squad.py final ou por humanos: - [ ] <verificação objetiva> (origem: categoria ou ERR-nnn) -->
