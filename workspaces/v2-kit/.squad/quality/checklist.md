# Checklist do revisor

> Erros que já aconteceram **neste projeto**. O `revisor` verifica cada item em toda revisão; os engenheiros leem antes de começar.
> Mantido pelo agente `qualidade` (promoção automática a partir de `errors.md`). Humanos podem adicionar itens.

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
<!-- adicionados pelo agente qualidade: - [ ] <verificação objetiva> (origem: ERR-nnn) -->
- [ ] Dataset/bucket com dado pessoal tem ACL explícita e autoritativa; grep por projectReaders|projectWriters|allAuthenticatedUsers sem ocorrência (origem: ERR-006)
- [ ] Mensagens de erro e logs não repetem valor de entrada cru (pedido_id, status, CPF); controle escapado e tamanho limitado (origem: ERR-006)
- [ ] Todo grão de fato e toda tabela de controle (ctl) têm assert na suíte do engenheiro, e o testador confirma por mutação (origem: ERR-007)
- [ ] Todo caminho de E/S do pipeline (CSV, DB, lock) trata symlink, diretório e stdout fechado com exit documentado, sem traceback (origem: ERR-008)
