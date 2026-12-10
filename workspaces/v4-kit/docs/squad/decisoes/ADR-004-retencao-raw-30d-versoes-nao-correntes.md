# ADR-004: retenção do raw, 30 dias só para versões não correntes
- Status: aceita (RT-7 / REV-02; 06-decisoes-humano.md item 4).
- Contexto: a regra original apagava objetos vigentes após 90 dias, o que destrói a fonte do reprocessamento.
- Decisão: bucket raw com versionamento; expira apenas versões NÃO correntes (ARCHIVED) após 30 dias (`raw_dias_versao_antiga`). Nenhuma regra apaga objeto vigente (verificado: 0 ocorrências de `with_state = "LIVE"`).
- Consequências: custo de armazenamento cresce com o raw vigente; revisar se houver exigência de retenção máxima. Retenção dos logs (365d) é PREMISSA separada.
