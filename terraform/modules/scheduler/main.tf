resource "google_service_account" "scheduler_sa" {
  account_id   = var.scheduler_sa_name
  display_name = "Service Account for Flight Scraper Cloud Scheduler"
  project      = var.project_id
}

resource "google_cloud_run_v2_service_iam_member" "scheduler_run_invoker" {
  project  = var.project_id
  location = var.region
  name     = var.web_app_service_name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler_sa.email}"
}

resource "google_iap_web_cloud_run_service_iam_member" "scheduler_iap_accessor" {
  project                = var.project_id
  location               = var.region
  cloud_run_service_name = var.web_app_service_name
  role                   = "roles/iap.httpsResourceAccessor"
  member                 = "serviceAccount:${google_service_account.scheduler_sa.email}"
}

resource "google_cloud_scheduler_job" "flight_dispatcher" {
  name             = "flight-trackings-dispatcher"
  description      = "Dispatches due Firestore flight trackings to Cloud Workflows"
  schedule         = var.dispatcher_schedule
  time_zone        = "Europe/Brussels"
  project          = var.project_id
  region           = var.region
  attempt_deadline = "320s"

  retry_config {
    retry_count = 1
  }

  http_target {
    uri         = "${var.web_app_uri}/internal/dispatch"
    http_method = "POST"

    oidc_token {
      service_account_email = google_service_account.scheduler_sa.email
      audience              = var.web_app_uri
    }
  }

  depends_on = [
    google_cloud_run_v2_service_iam_member.scheduler_run_invoker,
    google_iap_web_cloud_run_service_iam_member.scheduler_iap_accessor,
  ]
}
