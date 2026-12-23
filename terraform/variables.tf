### GENERAL ###
variable "project_name" {
  description = "The name of the GCP project"
  type        = string
}
variable "project_id" {
  description = "The ID of the GCP project"
  type        = string
}
variable "region" {
  description = "The region to deploy resources in"
  type        = string
}
variable "billing_account" {
  description = "The billing account ID to associate with the project"
  type        = string
}
variable "org_id" {
  description = "The organization ID where the project will be created"
  type        = string
}
variable "folder_id" {
  description = "The folder ID where the project will be created"
  type        = string
}

### MONITORING ###
variable "alert_email_address" {
  description = "The email address to send workflow failure alert notifications to"
  type        = string
}

### CI/CD ###
variable "terraform_cicd_sa" {
  description = "The terraform CI/CD service account."
  type        = string
}
variable "cloud_build_trigger_name" {
  description = "terraform-plan-on-pr"
  type        = string
}
variable "github_owner" {
  description = "The owner/organization of the GitHub repository"
  type        = string
}
variable "github_repo" {
  description = "The name of the GitHub repository"
  type        = string
}
variable "terraform_apply_approvers" {
  description = "The list of principals that are allowed to approve the terraform apply."
  type        = list(string)
}

### CLOUD SCHEDULER ###
variable "scheduler_sa_name" {
  description = "The name of the Cloud Scheduler service account."
  type        = string
}

variable "dispatcher_schedule" {
  description = "Cron schedule for the single Firestore flight trackings dispatcher"
  type        = string
  default     = "0 * * * *"
}

### WEB APP & IAP ###
variable "web_app_service_name" {
  description = "Cloud Run service name for the Flight Price Tracker UI + FastAPI backend"
  type        = string
  default     = "flight-tracker-app"
}

variable "web_app_sa_name" {
  description = "Service account ID for the Flight Price Tracker Cloud Run app"
  type        = string
  default     = "flight-tracker-app-sa"
}

variable "allowed_users" {
  description = "Allowlisted Google user emails permitted to sign in to the app"
  type        = list(string)
}

variable "google_oauth_client_id" {
  description = "Google OAuth 2.0 Web Client ID for Sign in with Google"
  type        = string
  default     = ""
}

variable "admin_emails" {
  description = "Admin user emails permitted to view and manage all trackings"
  type        = list(string)
}

variable "resend_from_email" {
  description = "Sender address for Resend transactional low-price alert emails"
  type        = string
}

### WORKFLOWS ###
variable "workflow_sa_name" {
  description = "The name of the workflow service account."
  type        = string
}
variable "flight_workflow_name" {
  description = "The name of the workflow that triggers the flight scraper."
  type        = string
}

### CLOUD FUNCTION ###
variable "cloud_function_sa_name" {
  description = "The name of the scraper cloud function service account."
  type        = string
}

variable "cloud_function_name" {
  description = "The name of the cloud function executing flight scraping."
  type        = string
}

### STORAGE ###
variable "raw_data_bucket_name" {
  description = "The name of the GCS bucket to store raw flight data"
  type        = string
}

### BIGQUERY ###
variable "dataset_id" {
  description = "The ID of the BigQuery dataset."
  type        = string
}
variable "table_id" {
  description = "The ID of the BigQuery table."
  type        = string
}
