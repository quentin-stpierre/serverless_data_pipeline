output "service_name" {
  description = "Cloud Run service name"
  value       = google_cloud_run_v2_service.app.name
}

output "service_uri" {
  description = "Cloud Run service URL"
  value       = google_cloud_run_v2_service.app.uri
}

output "artifact_registry_repo" {
  description = "Artifact Registry repository ID"
  value       = google_artifact_registry_repository.app_repo.repository_id
}

output "service_account_email" {
  description = "Cloud Run web app service account email"
  value       = google_service_account.app_sa.email
}
