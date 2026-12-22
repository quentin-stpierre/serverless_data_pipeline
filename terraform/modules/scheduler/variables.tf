variable "project_id" {
  description = "The GCP Project ID"
  type        = string
}

variable "region" {
  description = "The region to deploy resources in"
  type        = string
}

variable "scheduler_sa_name" {
  description = "The name of the Cloud Scheduler service account."
  type        = string
}

variable "web_app_service_name" {
  description = "Cloud Run service name of the Flight Price Tracker app"
  type        = string
}

variable "web_app_uri" {
  description = "Cloud Run service URI of the Flight Price Tracker app"
  type        = string
}

variable "dispatcher_schedule" {
  description = "Cron schedule for the Firestore flight tracking dispatcher"
  type        = string
  default     = "0 * * * *"
}
