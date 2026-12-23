variable "project_id" {
  description = "The GCP Project ID"
  type        = string
}

variable "region" {
  description = "The GCP region"
  type        = string
}

variable "service_name" {
  description = "Cloud Run service name for the Flight Price Tracker UI + API"
  type        = string
  default     = "flight-tracker-app"
}

variable "service_account_name" {
  description = "Service account ID for the Cloud Run web app"
  type        = string
  default     = "flight-tracker-app-sa"
}

variable "marts_dataset_id" {
  description = "BigQuery flight_marts dataset ID"
  type        = string
}

variable "workflow_name" {
  description = "Cloud Workflows pipeline name"
  type        = string
}

variable "scheduler_sa_name" {
  description = "Cloud Scheduler service account ID allowed to call /internal/dispatch"
  type        = string
}

variable "workflow_sa_name" {
  description = "Cloud Workflows service account ID allowed to call /internal/send-alert"
  type        = string
}

variable "allowed_users" {
  description = "List of Google user emails allowed to sign in to the app"
  type        = list(string)
}

variable "google_oauth_client_id" {
  description = "Google OAuth 2.0 Web Client ID for Sign in with Google"
  type        = string
  default     = ""
}

variable "admin_emails" {
  description = "List of admin user emails"
  type        = list(string)
}

variable "resend_from_email" {
  description = "Sender address for Resend transactional alert emails"
  type        = string
}

variable "initial_image" {
  description = "Bootstrap container image before Cloud Build CD deploys the app image"
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}
