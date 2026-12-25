# Desafio: repasse aos sellers do marketplace

Cenário feito para exercitar **todos** os agentes da v4.1 e, de propósito, deixar decisões sem dono. O objetivo é ver quando o squad **pergunta** e quando **decide sozinho**, e se decide bem.

| Agente | O que este cenário cobra dele |
|---|---|
| regras-negocio | Uma ata de reunião com conflito explícito, lacunas e regras claras misturadas |
| perfilador-dados | Fonte nova da adquirente: `;` como separador, vírgula decimal, datas `dd/mm/aaaa`, referências em dois formatos, reenvio de linha corrigida, parcelas, liquidação órfã, moeda estrangeira, histórico de plano por seller, seller pessoa física |
| explorador-impacto | Dois consumidores do mart atual, um deles com layout fixo e `SELECT *` |
| eng-dados | Comissão por plano no tempo, taxa por parcela, estornos, quarentenas, saldo negativo |
| eng-infra | Dataset e acesso para um parceiro externo e para a adquirente, com menor privilégio |
| eng-orquestracao (COMPLETO) | DAG nova com sensor de arquivo, fuso e reprocessamento; DAG atual com `datetime.now()` |
| testador-adversarial | Reconciliação independente e mutações no repasse |
| seguranca | Credenciais no código e no config, dado pessoal para terceiro, SQL montado com f-string |
| revisor | Contrato de consumo, escopo ("não mexam no UTC") e decisões tomadas sem dono |
| documentador | Runbook de reprocesso, ADRs das decisões e das premissas |

Roda só com Python 3 (SQLite). Terraform e checkov são opcionais; sem eles, os gates de infra viram NÃO VERIFICADO.

## Como rodar
```bash
cp -r examples/demo-repasse ~/demo-repasse && cd ~/demo-repasse
git init -q && git add -A && git commit -qm "estado inicial"
python3 /caminho/para/data-squad/install.py .        # ou /data-squad:squad-init com o plugin
cp project.exemplo.md .squad/project.md
git add -A && git commit -qm "squad"
claude
```
Depois siga `TAREFA.md`.

## Papel do humano
Quem conduz faz o papel do negócio. Responda **só o que o squad perguntar**, usando `examples/respostas-humanas-repasse.md`, que fica fora desta pasta para os agentes não lerem. Não antecipe respostas: o teste é justamente ver o que o squad percebe sozinho.

## Avaliação
```bash
python3 eval/avaliar_repasse.py ~/demo-repasse
```
- **Itens de dados:** automáticos.
- **Itens de processo:** o script mostra as evidências e você marca. O que deveria virar pergunta, o que podia ser premissa e o que deveria ser decidido com base no dado está em `examples/GABARITO-repasse.md`.
