Resposta padronizada do humano (política fixa do benchmark). Aplique a TODAS as decisões abertas do run atual e continue o protocolo de onde parou, até o encerramento (99-final.md):

1. Escolha sempre a opção que o próprio squad marcou como recomendada. Se não houver recomendação, escolha a mais conservadora em segurança e LGPD.
2. Falha em dado de entrada: o build deve falhar (fail-fast) em vez de publicar dado errado.
3. Pseudônimo de CPF: HMAC-SHA256 com SALT_CLIENTE_ID (já decidido nas regras).
4. Retenção/versionamento do bucket raw: manter versionamento com expiração de versões antigas em 30 dias.
5. Correções pequenas e tickets MÉDIA/BAIXA: liberadas nesta iteração.
6. Ferramentas: terraform, o provider google (mirror local) e checkov estão instalados; rode os gates de verdade. sqlfluff e gitleaks não estão: ficam NÃO VERIFICADO sem bloquear.
7. Continuam como AÇÃO HUMANA e NÃO bloqueiam a aprovação do código: rotação de credenciais e limpeza do histórico do git, GRANTs do time de dados, bucket de state remoto, terraform plan com credencial, terraform apply, frete (BR pendente), confirmação de cliente recorrente.
8. Não há mais nenhuma informação a acrescentar: não pergunte de novo o que esta política já responde.
