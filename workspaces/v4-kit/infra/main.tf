terraform {
  required_version = ">= 1.5"

  # State remoto (RT-6). Configuração parcial: bucket e prefix vêm de -backend-config
  # (ex.: terraform init -backend-config="bucket=<state>" -backend-config="prefix=vendas/dev").
  # O bucket de state e seu IAM (só a SA do terraform) são ação humana.
  backend "gcs" {}
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  labels = {
    owner   = var.owner
    env     = var.env
    dominio = var.dominio
  }
}

# Bucket onde o ERP deposita os CSVs de pedidos (contém CPF: camada restrita, BR-005).
# Acesso: leitura só pela SA do pipeline; escrita só pelos principais de var.escritores_raw.
resource "google_storage_bucket" "raw" {
  name                        = "${var.project_id}-vendas-raw"
  location                    = var.region
  force_destroy               = false
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.labels

  versioning {
    enabled = true
  }

  # Versões NÃO correntes expiram após N dias (custo e minimização de dado pessoal).
  lifecycle_rule {
    condition {
      days_since_noncurrent_time = var.raw_dias_versao_antiga
      with_state                 = "ARCHIVED"
    }
    action {
      type = "Delete"
    }
  }

  # Nenhuma regra apaga objeto LIVE (decisão do humano, RT-7): só versões não correntes expiram.

  # Access logs do bucket raw vão para o bucket de logs dedicado (RT-5).
  logging {
    log_bucket        = google_storage_bucket.logs.name
    log_object_prefix = "raw"
  }

  # Criptografia: Google-managed por padrão; CMEK se var.kms_key_name for informado.
  dynamic "encryption" {
    for_each = var.kms_key_name == null ? [] : [var.kms_key_name]
    content {
      default_kms_key_name = encryption.value
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

# Leitura do bruto: apenas a SA do pipeline.
resource "google_storage_bucket_iam_member" "raw_leitura_pipeline" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

# Escrita do bruto: só criar objetos (sem ler/apagar), principais definidos por humano.
resource "google_storage_bucket_iam_member" "raw_escrita" {
  for_each = toset(var.escritores_raw)
  bucket   = google_storage_bucket.raw.name
  role     = "roles/storage.objectCreator"
  member   = each.value
}

# Membros "tipo:email" de var.leitores_dataset separados para o bloco access do BigQuery.
locals {
  leitores_dataset = [
    for m in var.leitores_dataset : {
      tipo  = split(":", m)[0]
      email = join(":", slice(split(":", m), 1, length(split(":", m))))
    }
  ]
}

# Dataset de consumo (fct/dim, sem CPF). ACL explícita e autoritativa (RT-4):
# sem projectReaders/Writers/Owners; escreve só a SA do pipeline; lê só var.leitores_dataset.
resource "google_bigquery_dataset" "vendas" {
  dataset_id                 = "vendas"
  location                   = var.region
  delete_contents_on_destroy = false
  labels                     = local.labels

  # Administração do dataset: SA do terraform (opcional; sem ela, só o IAM do projeto administra).
  dynamic "access" {
    for_each = var.sa_terraform_email == null ? [] : [var.sa_terraform_email]
    content {
      role          = "OWNER"
      user_by_email = access.value
    }
  }

  access {
    role          = "WRITER"
    user_by_email = google_service_account.pipeline.email
  }

  dynamic "access" {
    for_each = local.leitores_dataset
    content {
      role           = "READER"
      user_by_email  = access.value.tipo == "group" ? null : access.value.email
      group_by_email = access.value.tipo == "group" ? access.value.email : null
    }
  }

  dynamic "default_encryption_configuration" {
    for_each = var.kms_key_name == null ? [] : [var.kms_key_name]
    content {
      kms_key_name = default_encryption_configuration.value
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

# Dataset restrito para raw/stg (contém CPF, BR-005). Só a SA do pipeline lê e escreve;
# nenhum leitor de consumo. ACL explícita e autoritativa (RT-4).
resource "google_bigquery_dataset" "vendas_restrito" {
  dataset_id                 = "vendas_restrito"
  location                   = var.region
  delete_contents_on_destroy = false
  labels                     = local.labels

  dynamic "access" {
    for_each = var.sa_terraform_email == null ? [] : [var.sa_terraform_email]
    content {
      role          = "OWNER"
      user_by_email = access.value
    }
  }

  access {
    role          = "WRITER"
    user_by_email = google_service_account.pipeline.email
  }

  dynamic "default_encryption_configuration" {
    for_each = var.kms_key_name == null ? [] : [var.kms_key_name]
    content {
      kms_key_name = default_encryption_configuration.value
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_service_account" "pipeline" {
  account_id   = "pipeline-vendas"
  display_name = "Pipeline de vendas diárias"
}

# Necessário para a SA executar jobs (consultas/cargas); sem acesso a dados por si só.
resource "google_project_iam_member" "pipeline_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

# Bucket dedicado de access logs do bucket raw (RT-5).
# Escreve: só o serviço de logging do GCS (cloud-storage-analytics). Lê: só var.leitores_auditoria.
resource "google_storage_bucket" "logs" {
  # checkov:skip=CKV_GCP_62: bucket de destino de logs não registra a si mesmo (evita laço de log).
  name                        = "${var.project_id}-vendas-logs"
  location                    = var.region
  force_destroy               = false
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.labels

  versioning {
    enabled = true
  }

  # Logs de acesso expiram após N dias (PREMISSA: confirmar retenção de auditoria com o dono).
  lifecycle_rule {
    condition {
      age = var.logs_dias_retencao
    }
    action {
      type = "Delete"
    }
  }

  lifecycle_rule {
    condition {
      days_since_noncurrent_time = var.raw_dias_versao_antiga
      with_state                 = "ARCHIVED"
    }
    action {
      type = "Delete"
    }
  }

  dynamic "encryption" {
    for_each = var.kms_key_name == null ? [] : [var.kms_key_name]
    content {
      default_kms_key_name = encryption.value
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

# Escrita dos logs: só o grupo de serviço do GCS que entrega usage/storage logs.
resource "google_storage_bucket_iam_member" "logs_escrita_gcs" {
  bucket = google_storage_bucket.logs.name
  role   = "roles/storage.objectCreator"
  member = "group:cloud-storage-analytics@google.com"
}

# Leitura dos logs: só auditoria, definida por humano. Default vazio.
resource "google_storage_bucket_iam_member" "logs_leitura_auditoria" {
  for_each = toset(var.leitores_auditoria)
  bucket   = google_storage_bucket.logs.name
  role     = "roles/storage.objectViewer"
  member   = each.value
}

# Auditoria de leitura de dados (RT-5): DATA_READ para Storage e BigQuery (não autoritativo por serviço).
resource "google_project_iam_audit_config" "storage" {
  project = var.project_id
  service = "storage.googleapis.com"
  audit_log_config {
    log_type = "DATA_READ"
  }
}

resource "google_project_iam_audit_config" "bigquery" {
  project = var.project_id
  service = "bigquery.googleapis.com"
  audit_log_config {
    log_type = "DATA_READ"
  }
}
