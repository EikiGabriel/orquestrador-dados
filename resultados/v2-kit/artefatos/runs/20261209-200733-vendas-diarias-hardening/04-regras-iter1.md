# 04-regras-iter1 (regras-negocio AUDITAR, iteração 1)
Veredito do auditor: todas as regras aplicáveis atendidas e testadas (BR-001..006, 008..010, 012 estrita, 013); BR-007 e BR-011 provisórias, não bloqueiam. Sem CRÍTICA/ALTA.
Premissas do eng-dados registradas como PR-8..PR-13 em regras.md (todas conservadoras).

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| BR-AUD-01 | MÉDIA | doc-desatualizada | README.md:68 | README diz que aborta em empate "no maior atualizado_em_utc"; regra e código são ESTRITOS | run_pipeline.py:55-82; 02-plano.md decisões | ajustar texto (qualquer atualizado_em_utc, PR-1) | eng-dados |
| BR-AUD-02 | MÉDIA | dado-inesperado | stg_pedidos.sql:34; run_pipeline.py:182-194 | status fora de {PAGO,CANCELADO,ESTORNADO,PENDENTE} após normalização some da venda sem aviso | sem validação de domínio nem teste | teste/alerta listando pedido_id; fail-fast depende de PR-13 | eng-dados / humano |
| BR-AUD-03 | INFO | doc-desatualizada | regras.md CTE norm | CTE de referência só tirava . - espaço do CPF | — | já corrigido pelo auditor | — |

Pergunta aberta PR-13: status fora do domínio aborta ou só não conta?
→ DECISÃO DO LÍDER (Política fixa do humano, itens 1 e 2: fail-fast em dado de entrada inválido; opção conservadora): status fora do domínio após UPPER(TRIM) ABORTA o build (exit 3, pedido_id na mensagem, sem CPF) + teste de domínio sobre raw.
Nota: o auditor não encontrou a "Política fixa do humano" em 02-plano.md porque ela foi gravada durante a auditoria (corrida de escrita); agora está em 02-plano.md, seção "Política fixa do humano".

NÃO VERIFICADO pelo auditor (sem shell): CA dependentes de execução; tests/adversarial em detalhe.
STATUS: CONCLUIDO_COM_LACUNAS
