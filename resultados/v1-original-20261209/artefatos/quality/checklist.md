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
- [ ] Todo gate exigido por um CA (`terraform fmt -check`, `terraform validate`, `sqlfluff lint`, `gitleaks`, `checkov`) aparece nos relatórios com comando e exit real; "NÃO EXECUTADO" em gate de CA obrigatório conta como ALTA até haver evidência ou aceite humano por escrito (origem: ERR-002).
- [ ] Antes do build, o pré-voo `command -v terraform checkov sqlfluff gitleaks` passa e cada agente confirmou que consegue rodar Bash; se não, registrar BLOQUEADO em vez de seguir com gates não executados (origem: ERR-011).
