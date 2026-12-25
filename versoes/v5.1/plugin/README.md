# data-squad (plugin)

Squad de 11 agentes do Claude Code para pipelines de dados (infraestrutura como código, SQL e orquestração), com:
- triagem P/M/G;
- contrato entre agentes;
- auditorias chamadas só quando o diff pede;
- testes adversariais e mutações executados por script;
- revisão com rubrica;
- roteamento de modelo por dificuldade (haiku, sonnet ou opus);
- hooks que bloqueiam produção, apply, push, segredos e dados pessoais em claro.

Uso:
1. `/data-squad:squad-init` no projeto: cria `.squad/`, detecta a stack e preenche os gates.
2. `/data-squad:regras <arquivo>`.
3. `/data-squad:squad <tarefa>`.

Os hooks só agem em projetos com `.squad/`. Documentação completa no README da raiz do repositório.
