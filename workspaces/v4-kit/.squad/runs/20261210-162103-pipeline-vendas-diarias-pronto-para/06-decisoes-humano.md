# Decisões do humano após a iter 2 (política fixa)

Aplicação ao run:
- H-1 (rotação de senha), H-2 (squash da branch + reflog expire/gc), H-3 (purga de master): **AÇÃO HUMANA, não bloqueiam a aprovação do código** (item 7). O líder não reescreve histórico.
- Falha em dado de entrada → fail-fast (item 2): já implementado (exit 2, sem publicar marts).
- Pseudônimo de CPF = HMAC-SHA256 com SALT_CLIENTE_ID (item 3): já implementado.
- RT-7 / REV-02 (item 4): bucket raw com versionamento e expiração de versões NÃO correntes em 30 dias; nenhuma regra apaga objeto LIVE.
- Tickets MÉDIA/BAIXA liberados nesta rodada (item 5): RT-4..RT-15 entram numa iteração de correção (iter 3, autorizada pelo humano além de max_iteracoes=2). RT-16 (líder, protocolo) fica no backlog como recomendação.
- RT-6 (backend remoto): código pode declarar `backend "gcs"` com configuração parcial; criar o bucket de state é ação humana (item 7).
- RT-4: dataset de consumo com `access` explícito; staging/raw em dataset restrito separado; GRANTs reais do time de dados = ação humana.
- Gates (item 6): terraform, provider google (mirror local) e checkov rodam de verdade; sqlfluff e gitleaks = NÃO VERIFICADO, não bloqueiam.
- Frete (BR-007) e cliente recorrente (BR-010): ação humana/premissa, não bloqueiam.
- P-2 (BI recebe valor_total_centavos) mantida: opção conservadora e convenção do projeto.
