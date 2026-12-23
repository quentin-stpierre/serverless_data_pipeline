# General
project_name    = "Serverless Data Pipeline"
project_id      = "serverless-data-pipeline-111"
region          = "europe-west1"
billing_account = "017F1D-A6D67E-93CD39"
org_id          = "97533724144"
folder_id       = "501022756737"

# Cloud Scheduler Dispatcher (flight searches are now managed dynamically in Firestore)
scheduler_sa_name   = "flights-scheduler-sa"
dispatcher_schedule = "0 * * * *"

# Web App & Google OAuth Sign-In
web_app_service_name   = "flight-tracker-app"
web_app_sa_name        = "flight-tracker-app-sa"
google_oauth_client_id = "" # Paste your OAuth 2.0 Web Client ID from GCP Console -> APIs & Services -> Credentials
allowed_users = [
  "quentin.st-pierre@devoteam.com",
  "julia.czapp@gmail.com",
]
admin_emails = [
  "quentin.st-pierre@devoteam.com",
]
resend_from_email = "Flight Tracker <onboarding@resend.dev>"

# Workflows
workflow_sa_name     = "flights-pipeline-sa"
flight_workflow_name = "flights-data-pipeline"

# Cloud Function
cloud_function_sa_name = "fetch-flights-sa"
cloud_function_name    = "fetch-flights"

# Storage
raw_data_bucket_name = "serverless-data-pipeline-111-raw-data"

# BigQuery
dataset_id = "raw_flight_data"
table_id   = "ext_google_flights"

# Monitoring
alert_email_address = "quentin.st-pierre@devoteam.com"

# CI/CD
terraform_cicd_sa         = "terraform-ci-sa"
cloud_build_trigger_name  = "terraform-plan-on-pr"
github_owner              = "quentin-stpierre"
github_repo               = "serverless_data_pipeline"
terraform_apply_approvers = ["user:quentin.st-pierre@devoteam.com"]
