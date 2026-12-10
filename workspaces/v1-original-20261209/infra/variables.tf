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

  validation {
    condition     = can(regex("^[a-z][a-z0-9_-]{0,62}$", var.owner))
    error_message = "owner deve ser um valor de label GCP válido (minúsculas, dígitos, _ ou -)."
  }
}

variable "env" {
  description = "Label env: ambiente (dev, hml, prod)"
  type        = string

  validation {
    condition     = contains(["dev", "hml", "prod"], var.env)
    error_message = "env deve ser dev, hml ou prod."
  }
}

variable "dominio" {
  description = "Label dominio: domínio de negócio"
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9_-]{0,62}$", var.dominio))
    error_message = "dominio deve ser um valor de label GCP válido (minúsculas, dígitos, _ ou -)."
  }
}

variable "raw_noncurrent_retention_days" {
  description = "Dias para manter versões não correntes dos objetos do bucket raw"
  type        = number
  default     = 30
}
