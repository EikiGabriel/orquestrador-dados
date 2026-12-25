terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
  backend "gcs" {
    bucket = "acme-mkt-tfstate"
    prefix = "marketplace"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_storage_bucket" "landing" {
  name                        = "${var.project_id}-landing"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type = "Delete"
    }
  }

  labels = {
    owner   = "dados"
    env     = var.env
    dominio = "marketplace"
  }
}

resource "google_bigquery_dataset" "dw" {
  dataset_id = "mkt_dw"
  location   = var.region

  labels = {
    owner   = "dados"
    env     = var.env
    dominio = "marketplace"
  }
}

resource "google_bigquery_dataset_iam_member" "bi_leitura" {
  dataset_id = google_bigquery_dataset.dw.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "group:bi@acme-mkt.example"
}
