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
  # Labels obrigatórias (project.md: owner, env, dominio)
  labels = {
    owner   = var.owner
    env     = var.env
    dominio = var.dominio
  }
}

# Bucket onde o ERP deposita os CSVs de pedidos.
# Contém CPF (BR-009): sem acesso público, acesso só por IAM uniforme.
# O BI consome os marts, não o raw.
resource "google_storage_bucket" "raw" {
  # checkov:skip=CKV_GCP_62:Categoria (ii) - usage logs legados exigem bucket de logs dedicado (dono, retencao e IAM) a ser criado por humano; rastreio de leitura coberto por Data Access audit logs em google_project_iam_audit_config (SEC-3)
  name     = "${var.project_id}-vendas-raw"
  location = var.region
  labels   = local.labels

  # Nunca apagar objetos junto com o bucket (CA-27)
  force_destroy = false

  # CA-25
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  # SEC-8: bucket com CPF não pode ser destruído por engano via Terraform
  lifecycle {
    prevent_destroy = true
  }

  # CA-37: versões antigas com CPF retidas por 30 dias — risco aceito pelo
  # usuário em 2026-12-09 (H-7/SEC-9); ver .squad/context/contexto.md
  # Recuperação de sobrescrita/remoção acidental dos arquivos do ERP
  versioning {
    enabled = true
  }

  # Limpa apenas versões antigas (não correntes); não expira o dado vigente
  lifecycle_rule {
    condition {
      with_state                 = "ARCHIVED"
      days_since_noncurrent_time = var.raw_noncurrent_retention_days
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_bigquery_dataset" "vendas" {
  # checkov:skip=CKV_GCP_81:Categoria (i) - CMEK exige keyring/chave KMS inexistente; criar a chave e dar cryptoKeyEncrypterDecrypter ao agente do BigQuery e acao humana (SEC-8); hoje usa chave gerenciada pelo Google
  dataset_id = "vendas"
  location   = var.region
  labels     = local.labels

  # CA-27: dataset com tabelas não é apagado em destroy
  delete_contents_on_destroy = false

  # SEC-8: dataset com dado pessoal (staging) não pode ser destruído por engano
  lifecycle {
    prevent_destroy = true
  }
}

# SEC-3: Data Access audit logs (LGPD art. 37) para leitura/escrita do raw
# (GCS, contém CPF) e do dataset. Sem isenções (exempted_members vazio).
# Atenção: audit_config é autoritativo POR SERVIÇO no projeto.
resource "google_project_iam_audit_config" "storage" {
  project = var.project_id
  service = "storage.googleapis.com"

  audit_log_config {
    log_type = "ADMIN_READ"
  }
  audit_log_config {
    log_type = "DATA_READ"
  }
  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

resource "google_project_iam_audit_config" "bigquery" {
  project = var.project_id
  service = "bigquery.googleapis.com"

  audit_log_config {
    log_type = "ADMIN_READ"
  }
  audit_log_config {
    log_type = "DATA_READ"
  }
  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

# Identidade do pipeline. Sem chave exportada: autenticação via
# Workload Identity / impersonação / SA anexada ao runtime.
resource "google_service_account" "pipeline" {
  account_id   = "pipeline-vendas"
  display_name = "Pipeline de vendas diárias"
}

# P-9: leitura dos CSVs apenas no bucket raw
resource "google_storage_bucket_iam_member" "pipeline_raw_leitura" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

# P-9: escrita de tabelas apenas no dataset vendas
resource "google_bigquery_dataset_iam_member" "pipeline_vendas_escrita" {
  dataset_id = google_bigquery_dataset.vendas.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

# P-9: executar jobs (queries/loads) exige papel no projeto; jobUser não dá acesso a dados
resource "google_project_iam_member" "pipeline_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}
