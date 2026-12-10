# Histórico do Data Squad

## v3.2 (2026-12-09): correções da primeira execução real
- **Guard:** o caminho do run, o branch `squad/<run>` e o run_id não contam como alvo de produção (um run "…-pipeline-vendas-prod" bloqueava comandos que só gravavam logs nele). O nome do run gerado por `new-run` não inclui mais marcadores de produção.
- **Ledger corrigível:** cada linha tem `id`; regravar a mesma chave (run, iteração, estágio, agente) substitui a anterior; `squad_ledger.py anular --id` invalida uma linha; linhas antigas sem id viram `L<n>`. Ledgers antigos com duplicatas passam a ser lidos corretamente sem edição.
- **Scorecard:** nova coluna "Em aberto no fim (C/A/M/B)", tirada da última revisão; a soma por estágio ficou rotulada como soma das iterações. Custo em US$ por agente e total.
- **Custo:** `precos.json` vem com os preços de lista da Anthropic (conferidos em 2026-12-09); preço pelo trecho de nome mais específico do modelo; `squad_finops.py orcamento` com teto por run (`orcamento_run_usd`, padrão 25) conferido pelo líder antes de cada iteração; revisão, segurança e testes adversariais incrementais a partir da 2ª iteração.
- **Instalador:** preenche `precos.json` se ainda estiver sem preços (mantém se você já preencheu).

## v3.1
- Guard avalia cada comando da linha separadamente, ignora comentários e os scripts do squad; "produção" (com acento) deixou de ser marcador; `bash -c "…"` passou a ser analisado.
- Nomes de arquivos de run padronizados no protocolo; `install.py --atualizar-config`.

## v3
- 6 agentes novos: perfilador-dados, explorador-impacto, testador-adversarial, finops (sob demanda), eng-orquestracao (COMPLETO/LEVE), documentador (`docs/squad/`). Comandos `/perfilar`, `/impacto`, `/finops`, `/documentar`.

## v2
- Triagem P/M/G, contrato de interface, hooks de posse e de relatório, contestação, retomada (`/squad-retomar`), commit por iteração, eval, rubrica do revisor, modelo do revisor configurável, `maxTurns` e tokens, falhas de processo (MAST).

## v1
- 7 agentes (líder, regras, infra, dados, segurança, revisor, qualidade), guard, telemetria, ledger e demo.

## Atualizar um projeto que já usa o squad
```
python3 install.py <projeto> --force --atualizar-config
```
`--atualizar-config` sobrescreve `guardrails.json` e `ownership.json` (backup `.bak`). Reaplique suas personalizações depois.
