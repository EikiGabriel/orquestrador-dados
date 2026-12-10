variable "project_id" {
  description = "Projeto GCP"
  type        = string
}

variable "region" {
  description = "Região dos recursos"
  type        = string
  default     = "southamerica-east1"
}

variable "owner" {
  description = "Label owner: time dono dos recursos"
  type        = string
}

variable "env" {
  description = "Label env: ambiente (dev ou prod)"
  type        = string
  validation {
    condition     = contains(["dev", "prod"], var.env)
    error_message = "env deve ser dev ou prod."
  }
}

variable "dominio" {
  description = "Label dominio: domínio de negócio"
  type        = string
  default     = "vendas"
}

variable "kms_key_name" {
  description = "Chave KMS (CMEK) para bucket e dataset. null = criptografia gerenciada pelo Google."
  type        = string
  default     = null
}

variable "logs_dias_retencao" {
  description = "Dias de retenção dos access logs do bucket raw (PREMISSA, confirmar com o dono)"
  type        = number
  default     = 365
}

variable "raw_dias_versao_antiga" {
  description = "Dias até apagar versões NÃO correntes (raw e logs); objeto LIVE nunca é apagado por regra"
  type        = number
  default     = 30
}

variable "escritores_raw" {
  description = "Principais que depositam CSVs no bucket raw (ex.: serviceAccount:erp@...). Definição humana."
  type        = list(string)
  default     = []
  validation {
    condition = alltrue([
      for m in var.escritores_raw :
      can(regex("^(group|serviceAccount|user):", m))
    ])
    error_message = "Use apenas group:, serviceAccount: ou user: (membros públicos e domain: são proibidos)."
  }
}

variable "leitores_dataset" {
  description = "Principais (grupo do time de dados/BI) com leitura no dataset vendas (BR-013, ação humana)."
  type        = list(string)
  default     = []
  validation {
    condition = alltrue([
      for m in var.leitores_dataset :
      can(regex("^(group|serviceAccount|user):", m))
    ])
    error_message = "Use apenas group:, serviceAccount: ou user: (membros públicos e domain: são proibidos)."
  }
}

variable "leitores_auditoria" {
  description = "Principais (grupo de auditoria/segurança) com leitura no bucket de access logs. Definição humana."
  type        = list(string)
  default     = []
  validation {
    condition = alltrue([
      for m in var.leitores_auditoria :
      can(regex("^(group|serviceAccount|user):", m))
    ])
    error_message = "Use apenas group:, serviceAccount: ou user: (membros públicos e domain: são proibidos)."
  }
}

variable "sa_terraform_email" {
  description = "E-mail da SA do terraform, OWNER dos datasets (opcional). null = sem OWNER no ACL do dataset."
  type        = string
  default     = null
  validation {
    condition     = var.sa_terraform_email == null || can(regex("^[^:@]+@[^:@]+\\.iam\\.gserviceaccount\\.com$", var.sa_terraform_email))
    error_message = "Informe só o e-mail de uma conta de serviço (sem prefixo serviceAccount:)."
  }
}
