variable "project_id" {
  description = "Projeto GCP"
  type        = string
}

variable "region" {
  description = "Região dos recursos"
  type        = string
  default     = "southamerica-east1"
}

# ---------------------------------------------------------------------------
# Labels obrigatórias (convenção do projeto: owner, env, dominio)
# Valores de GCP: minúsculas, dígitos, '-' e '_', até 63 caracteres.
# ---------------------------------------------------------------------------
variable "owner" {
  description = "Label owner: time dono dos recursos"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9_-]{1,63}$", var.owner))
    error_message = "owner deve ser um valor de label GCP válido (a-z, 0-9, '-', '_', até 63)."
  }
}

variable "env" {
  description = "Label env: ambiente (dev, prod...)"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9_-]{1,63}$", var.env))
    error_message = "env deve ser um valor de label GCP válido (a-z, 0-9, '-', '_', até 63)."
  }
}

variable "dominio" {
  description = "Label dominio: domínio de negócio dos dados"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9_-]{1,63}$", var.dominio))
    error_message = "dominio deve ser um valor de label GCP válido (a-z, 0-9, '-', '_', até 63)."
  }
}

# ---------------------------------------------------------------------------
# Acesso humano (AÇÃO HUMANA: preencher com o grupo real do time de dados)
# ---------------------------------------------------------------------------
variable "leitores_raw" {
  description = "Membros IAM (ex.: \"group:<grupo-do-time-de-dados>\") com leitura de objetos no bucket raw. Contém CPF (BR-005): só o time de dados. Vazio por padrão."
  type        = list(string)
  default     = []

  validation {
    condition = alltrue([
      for m in var.leitores_raw :
      can(regex("^(group|user|serviceAccount):[^@\\s]+@[^@\\s]+$", m))
    ])
    error_message = "leitores_raw só aceita group:, user: ou serviceAccount: com e-mail; membros públicos e domain: são proibidos."
  }
}

variable "impersonadores_pipeline" {
  description = "Membros IAM que podem personificar a SA pipeline-vendas (roles/iam.serviceAccountTokenCreator na própria SA) para rodar o pipeline sem chave. Vazio por padrão."
  type        = list(string)
  default     = []

  validation {
    condition = alltrue([
      for m in var.impersonadores_pipeline :
      can(regex("^(group|user|serviceAccount):[^@\\s]+@[^@\\s]+$", m))
    ])
    error_message = "impersonadores_pipeline só aceita group:, user: ou serviceAccount: com e-mail; membros públicos e domain: são proibidos."
  }
}

variable "leitores_interno" {
  description = "E-mails de GRUPOS (ex.: \"<grupo-do-time-de-dados>@<dominio>\", sem prefixo group:) com leitura (READER) no dataset vendas_interno, que contém CPF (BR-005/PR-6). Só o time de dados; nunca BI/CRM. Vazio por padrão (AÇÃO HUMANA preencher)."
  type        = list(string)
  default     = []

  validation {
    condition = alltrue([
      for m in var.leitores_interno :
      can(regex("^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$", m))
    ])
    error_message = "leitores_interno só aceita e-mails de grupo (nome@dominio.tld), sem prefixo; membros públicos, domain: e valores que não sejam e-mail são proibidos."
  }
}

# ---------------------------------------------------------------------------
# Storage do raw
# ---------------------------------------------------------------------------
variable "dias_versoes_antigas_raw" {
  description = "Dias que uma versão não corrente de objeto do bucket raw é mantida antes de ser apagada pelo ciclo de vida"
  type        = number
  default     = 30

  validation {
    condition     = var.dias_versoes_antigas_raw >= 1
    error_message = "dias_versoes_antigas_raw deve ser >= 1."
  }
}

variable "kms_key_name" {
  description = "Opcional: chave Cloud KMS (CMEK) para bucket raw e datasets vendas e vendas_interno. null = criptografia gerenciada pelo Google (padrão). A SA de serviço do GCS/BigQuery precisa de roles/cloudkms.cryptoKeyEncrypterDecrypter na chave (AÇÃO HUMANA)."
  type        = string
  default     = null
}
