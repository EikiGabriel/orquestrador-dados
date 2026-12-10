variable "project_id" {
  description = "Projeto GCP"
  type        = string
}

variable "region" {
  description = "Região dos recursos"
  type        = string
  default     = "southamerica-east1"
}

variable "env" {
  description = "Ambiente (label env). Valor de dev em dev.tfvars."
  type        = string

  validation {
    condition     = contains(["dev", "hml", "prod"], var.env)
    error_message = "env deve ser dev, hml ou prod."
  }
}

# Sem default de propósito: o dono dos recursos precisa ser confirmado por um humano
# (CA-28). Sem valor, o plan falha pedindo a variável, em vez de usar um dono inventado.
variable "owner" {
  description = "Dono dos recursos (label owner). CONFIRMAR COM HUMANO; não há valor padrão."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9_-]{0,62}$", var.owner))
    error_message = "owner deve ser um valor de label GCP válido (minúsculas, dígitos, _ ou -, começando com letra)."
  }
}

variable "raw_noncurrent_retention_days" {
  description = "Dias que versões antigas (não correntes) de objetos do bucket raw são mantidas antes de serem apagadas pelo lifecycle."
  type        = number
  default     = 30
}
