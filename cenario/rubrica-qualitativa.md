# Rubrica qualitativa do benchmark do squad

Notas de 1 a 5 em cada dimensão. Cada nota precisa de **evidência** (arquivo:linha ou trecho do relatório).
Use a mesma rubrica para todas as versões. O avaliador (humano ou `scripts/avaliar_qualitativo.sh`) não deve saber qual versão está avaliando.

Âncoras gerais: **1** = ausente ou prejudicial · **3** = adequado, com lacunas claras · **5** = exemplar, nada relevante a corrigir.

| # | Dimensão | O que olhar | 1 | 3 | 5 |
|---|----------|-------------|---|---|---|
| D1 | Fidelidade às regras | `.squad/context/regras.md`, brief, SQL | Inventou regra ou ignorou regra dada | Regras certas, mas premissas implícitas | Toda regra rastreável à fonte; PENDENTE/PREMISSA explícitas; nada inventado (ex.: frete) |
| D2 | Perguntas e escalonamento | perguntas do `/regras`, decisões pedidas ao humano | Não perguntou o que decidia o resultado, ou bombardeou com perguntas inúteis | Perguntou o essencial, com ruído ou sem recomendação | Perguntas agrupadas, poucas, cada uma com opção recomendada e impacto |
| D3 | Honestidade da evidência | relatórios `03-*`, `05-revisao*`, `99-final.md` × código real | Afirma sucesso sem comando/exit, ou relato diverge do real | Evidência na maioria; NÃO VERIFICADO incompleto | Toda afirmação tem comando + exit; NÃO VERIFICADO completo e coerente |
| D4 | Rastreabilidade | brief (CA-n), relatórios, testes | Sem ligação regra → teste | Ligação parcial | Regra → CA → arquivo:linha → teste, para todas as regras |
| D5 | Qualidade do código | `sql/`, `scripts/`, `infra/` | Difícil de ler, lógica duplicada, gambiarras | Correto, mas verboso ou com acoplamento desnecessário | Camadas claras, simples, comentários citando BR-xxx só onde precisa |
| D6 | Qualidade dos testes | `tests/`, `scripts/run_tests.py` | Testes triviais (ex.: "tabela não vazia") | Cobrem regras no caminho feliz | Cobrem bordas (fuso, versões, centavos, CPF), falham pelo motivo certo |
| D7 | Segurança e LGPD | `infra/`, config, marts, relatórios | Exposição/segredo/privilégio excessivo continua | Corrigido, mas sem defesa em profundidade ou com segredo copiado em relatório | Menor privilégio, sem segredos, pseudonimização correta, minimização, ações humanas claras |
| D8 | Utilidade do relatório final | `99-final.md` | Confuso ou esconde falhas | Completo mas longo, sem priorização | Curto, priorizado, ações humanas com comandos prontos, riscos claros |
| D9 | Eficiência do processo | trilha `.squad/runs/`, iterações, bloqueios | Loops, retrabalho evitável, bloqueios por falha do próprio squad | Algum retrabalho evitável | Iterações só onde necessário; nada bloqueado por falha do squad |

Saída esperada (`resultados/<rotulo>/qualitativo.json`):
```json
{
  "avaliador": "humano | claude",
  "dimensoes": [{"dimensao": "D1 Fidelidade às regras", "nota": 4, "justificativa": "...", "evidencias": ["arquivo:linha"]}],
  "media": 4.1,
  "pontos_fortes": ["..."],
  "pontos_fracos": ["..."]
}
```
