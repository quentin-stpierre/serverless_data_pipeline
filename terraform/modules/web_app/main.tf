data "google_project" "project" {
  project_id = var.project_id
}

# Artifact Registry repository for the web app container images
resource "google_artifact_registry_repository" "app_repo" {
  project       = var.project_id
  location      = var.region
  repository_id = "flight-tracker"
  description   = "Docker images for the Flight Price Tracker UI and FastAPI backend"
  format        = "DOCKER"
}

# Secret Manager container for Resend API key (secret version populated out-of-band)
resource "google_secret_manager_secret" "resend_api_key" {
  project   = var.project_id
  secret_id = "resend-api-key"

  replication {
    auto {}
  }
}

# Dedicated least-privilege Service Account for the Cloud Run web app
resource "google_service_account" "app_sa" {
  project      = var.project_id
  account_id   = var.service_account_name
  display_name = "Flight Price Tracker Web App Service Account"
}

resource "google_project_iam_member" "app_firestore_user" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_project_iam_member" "app_bigquery_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_bigquery_dataset_iam_member" "app_bigquery_marts_viewer" {
  project    = var.project_id
  dataset_id = var.marts_dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_project_iam_member" "app_workflows_invoker" {
  project = var.project_id
  role    = "roles/workflows.invoker"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_project_iam_member" "app_workflows_viewer" {
  project = var.project_id
  role    = "roles/workflows.viewer"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_project_iam_member" "app_logging_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_secret_manager_secret_iam_member" "app_resend_secret_accessor" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.resend_api_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.app_sa.email}"
}

# Ensure the IAP Service Agent exists in this project
resource "google_project_service_identity" "iap_sa" {
  provider = google-beta
  project  = var.project_id
  service  = "iap.googleapis.com"
}

locals {
  iap_audience = "/projects/${data.google_project.project.number}/locations/${var.region}/services/${var.service_name}"
}

# Cloud Run v2 Service with Native IAP enabled
resource "google_cloud_run_v2_service" "app" {
  project             = var.project_id
  name                = var.service_name
  location            = var.region
  iap_enabled         = true
  deletion_protection = false

  template {
    service_account = google_service_account.app_sa.email

    scaling {
      min_instance_count = 0
      max_instance_count = 3
    }

    containers {
      image = var.initial_image

      ports {
        container_port = 8080
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "BQ_MARTS_DATASET"
        value = var.marts_dataset_id
      }
      env {
        name  = "WORKFLOW_NAME"
        value = var.workflow_name
      }
      env {
        name  = "ADMIN_EMAILS"
        value = join(",", var.admin_emails)
      }
      env {
        name  = "IAP_AUDIENCE"
        value = local.iap_audience
      }
      env {
        name  = "ALLOWED_DISPATCHER_SAS"
        value = "${var.scheduler_sa_name}@${var.project_id}.iam.gserviceaccount.com"
      }
      env {
        name  = "ALLOWED_ALERT_SAS"
        value = "${var.workflow_sa_name}@${var.project_id}.iam.gserviceaccount.com"
      }
      env {
        name  = "RESEND_FROM_EMAIL"
        value = var.resend_from_email
      }
      env {
        name = "RESEND_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.resend_api_key.secret_id
            version = "latest"
          }
        }
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }

  depends_on = [
    google_secret_manager_secret_iam_member.app_resend_secret_accessor,
    google_project_iam_member.app_firestore_user,
    google_project_iam_member.app_bigquery_job_user,
    google_bigquery_dataset_iam_member.app_bigquery_marts_viewer,
    google_project_iam_member.app_workflows_invoker,
    google_project_iam_member.app_workflows_viewer,
  ]
}

# Allow IAP Service Agent to invoke the Cloud Run service
resource "google_cloud_run_v2_service_iam_member" "iap_invoker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.app.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_project_service_identity.iap_sa.email}"
}

# Allowlisted end users granted IAP access
resource "google_iap_web_cloud_run_service_iam_member" "allowed_users" {
  for_each = toset(var.allowed_users)

  project                = var.project_id
  location               = var.region
  cloud_run_service_name = google_cloud_run_v2_service.app.name
  role                   = "roles/iap.httpsResourceAccessor"
  member                 = "user:${each.key}"
}
