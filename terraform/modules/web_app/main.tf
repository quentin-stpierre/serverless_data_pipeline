# Artifact Registry repository for the web app container images
resource "google_artifact_registry_repository" "app_repo" {
  project       = var.project_id
  location      = var.region
  repository_id = "flight-tracker"
  description   = "Docker images for the Flight Price Tracker UI and FastAPI backend"
  format        = "DOCKER"

  cleanup_policies {
    id     = "delete-old-images"
    action = "DELETE"
    condition {
      tag_state = "ANY"
    }
  }

  cleanup_policies {
    id     = "keep-recent-versions"
    action = "KEEP"
    most_recent_versions {
      keep_count = 3
    }
  }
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

# Cloud Run v2 Service (app-level Google OAuth for /api/* and OIDC SA verification for /internal/*)
resource "google_cloud_run_v2_service" "app" {
  project             = var.project_id
  name                = var.service_name
  location            = var.region
  iap_enabled         = false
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
        name  = "GOOGLE_OAUTH_CLIENT_ID"
        value = var.google_oauth_client_id
      }
      env {
        name  = "ALLOWED_USERS"
        value = join(",", var.allowed_users)
      }
      env {
        name  = "ADMIN_EMAILS"
        value = join(",", var.admin_emails)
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

# Allow unauthenticated HTTPS requests so browsers can load the Google Sign-In page;
# FastAPI enforces Google OAuth session auth on /api/* and OIDC SA verification on /internal/*.
resource "google_cloud_run_v2_service_iam_member" "public_invoker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.app.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}
