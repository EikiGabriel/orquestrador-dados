# 03 - Testes adversariais (iter 1, modo G)
STATUS: CONCLUIDO. 12 testes em tests/adversarial/ e 6 mutações. Escritos só a partir do brief, do Contrato/Emendas, do perfil e do schema do dev.db (nomes de colunas); a implementação não foi lida.

## Testes e CAs
- adv_reconcilia_repasse_venda_raw → CA-07, CA-09..CA-13 (recálculo independente a partir de raw_*: UPPER/TRIM, BRL, plano vigente no dia SP, +30d, maior versão da liquidação, ABS dos estornos, sem truncar)
- adv_repasse_diario_bate_venda → CA-14 (comparação nos dois sentidos, com qtd_vendas)
- adv_unicidade_granularidade → CA-05, CA-11, CA-12 (5 grãos, venda em repasse e em quarentena, vigências sobrepostas)
- adv_quarentena_casos_borda → CA-07, CA-08, L-02 (moeda, SEM_LIQUIDACAO, domínio do motivo, venda não aprovada fora)
- adv_data_repasse_virada_dia → CA-10 (madrugada UTC, UTC-3 fixo)
- adv_liquidacao_sem_perda_e_versao → CA-02, CA-03, CA-11, L-03 (nenhuma linha some, prefixo V-, seq_arquivo)
- adv_sem_dado_pessoal_consumo → CA-17, CA-19 (colunas e valores de CPF/documento, inclusive em log_alerta)
- adv_view_parceiro_publicacao → CA-19, CA-20, L-01
- adv_descredenciado_retencao → CA-16, CA-21
- adv_saldo_devedor_sem_truncar → CA-15, CA-13
- adv_dinheiro_centavos_e_estornos → P-04, P-05, CA-12
- adv_publicacao_exige_arquivo → CA-22
Os testes não dependem de ambiente: sem data de hoje, sem fuso da máquina e sem segredo.

## Mutações (tests/adversarial/mutacoes.json)
comissao_mais_1_centavo_formula_fechada, data_repasse_em_utc_venda_madrugada, trunca_saldo_devedor_em_zero, vaza_cpf_na_camada_consumo, tira_venda_moeda_estrangeira_da_quarentena, libera_descredenciado_sem_registro.
Prévia feita numa cópia em /tmp: as 6 foram detectadas. O CHECK da fórmula em repasse_diario obrigou a manter a fórmula fechada na mutação de truncar.

## Lacunas
- O dev.db foi gerado sem DATA_REF, então view_repasse_parceiro e log_publicacao estão vazios. Os testes da view e de CA-22 rodam sem exercitar linhas; o ideal é rodar a suíte também após `DATA_REF=2026-12-01` e após uma liberação simulada.
- A verificação por grep de CA-06, CA-08 (cotação), CA-15 (MAX(0) no código) e CA-27 não é teste SQL e fica com o revisor.
- adv_descredenciado_retencao também exige que seller ativo nunca tenha retido=1 (leitura da BR-016).

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: testes-adversariais
cmds: ok=6 falha=1 nv=0
-->
