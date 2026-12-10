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
  labels = {
    owner   = var.owner
    env     = var.env
    dominio = var.dominio
  }
}

# Bucket onde o ERP deposita os CSVs de pedidos.
# Contém CPF (dado pessoal, BR-005/PR-6): sem acesso público, só a SA do
# pipeline e o time de dados (var.leitores_raw) leem os objetos.
# Criptografia em repouso: gerenciada pelo Google, ou CMEK se var.kms_key_name.
# Em trânsito: APIs do GCS só aceitam HTTPS/TLS.
resource "google_storage_bucket" "raw" {
  #checkov:skip=CKV_GCP_62:Data Access audit logs habilitados via google_project_iam_audit_config.storage (SEC-002)
  name                        = "${var.project_id}-vendas-raw"
  location                    = var.region
  force_destroy               = false
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.labels

  versioning {
    enabled = true
  }

  # Limpa versões não correntes (sobrescritas/apagadas) após N dias.
  lifecycle_rule {
    condition {
      days_since_noncurrent_time = var.dias_versoes_antigas_raw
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
}

# Leitura do time de dados: AÇÃO HUMANA definir os membros em var.leitores_raw
# (default vazio; a validação da variável proíbe membros públicos e domain:).
resource "google_storage_bucket_iam_member" "raw_leitura_time_dados" {
  for_each = toset(var.leitores_raw)

  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = each.value
}

# Auditoria de acesso a dados do GCS (SEC-002 / CKV_GCP_62): registra leituras
# (DATA_READ) e escritas (DATA_WRITE) de objetos, incluindo o bucket raw com CPF.
# ATENÇÃO: google_project_iam_audit_config é AUTORITATIVO para o serviço
# storage.googleapis.com no projeto inteiro: substitui qualquer audit config de
# storage já existente (ex.: exempted_members ou ADMIN_READ definidos fora desta IaC).
# AÇÃO HUMANA: antes do apply, comparar o plan com a configuração atual
# (gcloud projects get-iam-policy <projeto> --format=json | jq .auditConfigs).
# Custo: gera ingestão de logs no Cloud Logging proporcional ao volume de acesso.
resource "google_project_iam_audit_config" "storage" {
  project = var.project_id
  service = "storage.googleapis.com"

  audit_log_config {
    log_type = "DATA_READ"
  }

  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

# Dataset de CONSUMO: só fct_ e dim_ (sem CPF em claro). BI/CRM leem daqui.
resource "google_bigquery_dataset" "vendas" {
  dataset_id                 = "vendas"
  location                   = var.region
  delete_contents_on_destroy = false
  labels                     = local.labels

  dynamic "default_encryption_configuration" {
    for_each = var.kms_key_name == null ? [] : [var.kms_key_name]
    content {
      kms_key_name = default_encryption_configuration.value
    }
  }
}

# Dataset INTERNO e restrito (SEC-004/SEC-008): tabelas raw_ e stg_, que contêm
# CPF (dado pessoal, BR-005/PR-6). Nunca conceder acesso de BI/CRM a este dataset.
# ATENÇÃO: os blocos `access` abaixo são AUTORITATIVOS. Com eles, o Terraform
# substitui a ACL inteira do dataset, removendo a ACL padrão do BigQuery
# (leitura/escrita para papéis do projeto) e qualquer acesso concedido fora desta IaC.
# Por isso o acesso da SA do pipeline fica aqui (WRITER) e não em
# google_bigquery_dataset_iam_member, que conflitaria com a ACL autoritativa.
# AÇÃO HUMANA (PR-6): preencher var.leitores_interno com o e-mail do grupo real
# do time de dados (default vazio = só projectOwners e a SA do pipeline).
resource "google_bigquery_dataset" "vendas_interno" {
  dataset_id                 = "vendas_interno"
  location                   = var.region
  delete_contents_on_destroy = false
  labels                     = local.labels

  # Administração do dataset: só os owners do projeto.
  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }

  # Escrita (raw_/stg_): só a SA do pipeline.
  access {
    role          = "WRITER"
    user_by_email = google_service_account.pipeline.email
  }

  # Leitura: só grupos do time de dados (AÇÃO HUMANA preencher; default vazio).
  dynamic "access" {
    for_each = toset(var.leitores_interno)
    content {
      role           = "READER"
      group_by_email = access.value
    }
  }

  dynamic "default_encryption_configuration" {
    for_each = var.kms_key_name == null ? [] : [var.kms_key_name]
    content {
      kms_key_name = default_encryption_configuration.value
    }
  }
}

# Conta de serviço do pipeline. Autenticação SEM chave exportada:
# - execução manual: um membro de var.impersonadores_pipeline personifica a SA
#   (gcloud config set auth/impersonate_service_account pipeline-vendas@<projeto>.iam.gserviceaccount.com
#    ou GOOGLE_IMPERSONATE_SERVICE_ACCOUNT / ADC com impersonação);
# - execução em GKE/Cloud Run/GCE: anexar a SA ao workload (Workload Identity).
# Nunca gerar chave JSON da SA pela IaC nem expor chave em output.
resource "google_service_account" "pipeline" {
  account_id   = "pipeline-vendas"
  display_name = "Pipeline de vendas diárias"
}

# Menor privilégio, com escopo no recurso:
# 1) leitura de objetos só no bucket raw.
resource "google_storage_bucket_iam_member" "pipeline_raw_leitura" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

# 2) edição de dados só no dataset vendas (consumo: fct_/dim_).
resource "google_bigquery_dataset_iam_member" "pipeline_vendas_editor" {
  dataset_id = google_bigquery_dataset.vendas.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

# 2b) escrita no dataset vendas_interno: concedida como WRITER no bloco `access`
#     autoritativo de google_bigquery_dataset.vendas_interno (SEC-008).

# 3) criar jobs (load/query) no BigQuery. Não existe escopo menor que o
#    projeto para jobs; roles/bigquery.jobUser só concede bigquery.jobs.create
#    e não dá acesso a dados (o acesso a dados vem do item 2).
resource "google_project_iam_member" "pipeline_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

# Quem pode personificar a SA (sem chave). AÇÃO HUMANA definir os membros.
resource "google_service_account_iam_member" "pipeline_impersonacao" {
  for_each = toset(var.impersonadores_pipeline)

  service_account_id = google_service_account.pipeline.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = each.value
}
