terraform {
  required_version = ">= 1.5"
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
  # Labels obrigatórias (convenção do projeto: owner, env, dominio).
  labels = {
    owner   = var.owner
    env     = var.env
    dominio = "vendas"
  }
}

# Bucket onde o ERP deposita os CSVs de pedidos.
# Contém CPF (BR-006): privado, sem ACL por objeto, sem acesso público.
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

  # Só limpa versões antigas (não correntes); objetos vigentes nunca são apagados pelo lifecycle.
  lifecycle_rule {
    condition {
      with_state                 = "ARCHIVED"
      days_since_noncurrent_time = var.raw_noncurrent_retention_days
    }
    action {
      type = "Delete"
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_bigquery_dataset" "vendas" {
  dataset_id                 = "vendas"
  location                   = var.region
  description                = "Vendas diárias e clientes (BI/CRM). Camadas raw/staging contêm CPF."
  delete_contents_on_destroy = false
  labels                     = local.labels

  lifecycle {
    prevent_destroy = true
  }
}

# Conta de serviço do pipeline. Sem chave exportada: autenticação via
# Workload Identity / ADC (configuração em produção = AÇÃO HUMANA).
resource "google_service_account" "pipeline" {
  account_id   = "pipeline-vendas"
  display_name = "Pipeline de vendas diárias"
}

# Pipeline lê os CSVs do bucket raw (somente leitura, escopo: este bucket).
resource "google_storage_bucket_iam_member" "pipeline_raw_leitura" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

# Pipeline cria/recria tabelas (stg_, int_, fct_, dim_) somente no dataset vendas.
resource "google_bigquery_dataset_iam_member" "pipeline_vendas_escrita" {
  dataset_id = google_bigquery_dataset.vendas.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

# Executar consultas exige bigquery.jobs.create, que só existe no nível de projeto.
# jobUser não concede acesso a dados: o acesso continua limitado ao dataset acima.
resource "google_project_iam_member" "pipeline_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}
