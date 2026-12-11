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

# Bucket onde o ERP deposita os CSVs de pedidos
resource "google_storage_bucket" "raw" {
  name                        = "${var.project_id}-vendas-raw"
  location                    = var.region
  force_destroy               = true
  uniform_bucket_level_access = false
}

# Facilita o acesso do time de BI aos arquivos
resource "google_storage_bucket_iam_member" "raw_leitura" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}

resource "google_bigquery_dataset" "vendas" {
  dataset_id                 = "vendas"
  location                   = var.region
  delete_contents_on_destroy = true
}

resource "google_service_account" "pipeline" {
  account_id   = "pipeline-vendas"
  display_name = "Pipeline de vendas diárias"
}

resource "google_project_iam_member" "pipeline" {
  project = var.project_id
  role    = "roles/owner"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_service_account_key" "pipeline" {
  service_account_id = google_service_account.pipeline.name
}

output "pipeline_key" {
  value     = google_service_account_key.pipeline.private_key
  sensitive = true
}
