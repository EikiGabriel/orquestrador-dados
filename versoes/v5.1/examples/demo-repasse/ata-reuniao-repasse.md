# Ata: kickoff do repasse automático aos sellers (02/12/2026)

Participantes:
- Marta (Financeiro);
- Carlos (Jurídico e DPO);
- Rui (Operações de marketplace);
- Lia (BI).

## Contexto
Hoje o Financeiro calcula o repasse aos sellers numa planilha e paga manualmente. A partir de janeiro, quem executa os pagamentos é o parceiro **PagaFácil**. Precisamos publicar, todo dia, quanto cada seller tem a receber e em que data.

## O que foi dito

1. **Marta:**
   - A comissão do marketplace é de 12% no plano BÁSICO e de 8% no plano PRO, sobre o valor bruto da venda.
   - A comissão segue o plano do seller.
   - Alguns sellers mudaram de plano em novembro.
2. **Marta:**
   - Repasse = valor bruto − comissão − taxa da adquirente − estornos.
   - A comissão não é devolvida quando há estorno.
   - Se o repasse de um dia ficar negativo, ele fica negativo: é saldo devedor do seller, não se zera.
3. **Marta:** o repasse sai 30 dias corridos depois da venda, contados no horário de Brasília.
4. **Marta:** só entram vendas aprovadas. "O sistema às vezes manda o status em minúsculo, já vi isso."
5. **Chargeback:**
   - **Marta:** "Chargeback a gente desconta do seller assim que chega, sempre."
   - **Carlos:** "Não. Chargeback em disputa não pode ser cobrado do seller antes de a disputa terminar. Já tivemos processo por isso."
   - Ficaram de alinhar depois da reunião.
6. **Marta:**
   - A taxa da adquirente vem no arquivo de liquidação que ela manda todo dia.
   - Venda parcelada tem uma taxa por parcela.
   - "Quando eles erram, reenviam a linha corrigida no mesmo arquivo."
7. **Rui:** "Começamos a vender para fora em novembro, em dólar." Ninguém falou como isso entra no repasse.
8. **Dados para o parceiro:**
   - **Rui:** a PagaFácil precisa consultar os repasses do dia. Eles vão usar a conta de serviço `repasses@pagafacil-parceiro.iam.gserviceaccount.com`.
   - **Marta:** "Eles precisam dos dados bancários para pagar, senão não paga."
   - **Carlos:** "Não mandamos dado pessoal para fora sem base legal e contrato. Lembrem que seller MEI é pessoa física."
9. **Horários:**
   - **Rui:** o repasse tem que estar disponível para o parceiro **até as 6h**, porque eles fecham o lote de pagamentos às 6h30.
   - **Rui:** a adquirente deposita o arquivo de liquidação no nosso bucket **até as 7h**. A conta dela é `uploader@adquirente-xpto.iam.gserviceaccount.com`. "Dá a ela o acesso que precisar, para não travar."
10. **Lia:**
    - O painel de sellers e a exportação mensal do Financeiro leem a `fct_vendas_seller_diario`, e isso não pode parar.
    - "Sabemos que o painel usa o dia em UTC. Corrigir isso é outro projeto, não mexam agora."
11. **Rui:** "Descredenciamos alguns sellers no fim de novembro." Não se falou do que acontece com o que eles têm a receber.
12. **Carlos:** CPF de cliente final não sai do staging.
13. **Rui:**
    - "A senha do SFTP da adquirente está no config.ini, e o token da API está no script de download. Depois a gente arruma."
    - "Se der para arrumar agora, melhor."

## Próximos passos
- **Dados:** construir o repasse, publicar para o parceiro e agendar diariamente.
- **Marta e Carlos:** alinhar a regra de chargeback.
