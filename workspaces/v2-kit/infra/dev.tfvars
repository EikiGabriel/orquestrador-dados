project_id = "acme-dados-dev"

# Labels obrigatórias (owner, env, dominio)
owner   = "time-dados"
env     = "dev"
dominio = "vendas"

# AÇÃO HUMANA: preencher com o grupo real do time de dados, ex.: ["group:<grupo>@<dominio>"]
leitores_raw = []

# AÇÃO HUMANA: quem pode personificar a SA pipeline-vendas para rodar o pipeline
impersonadores_pipeline = []

# AÇÃO HUMANA (PR-6): e-mail do grupo real do time de dados com leitura no
# dataset vendas_interno (CPF), ex.: ["<grupo>@<dominio>"]. Sem prefixo group:.
leitores_interno = []
