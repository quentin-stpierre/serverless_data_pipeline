# General
project_name    = "Serverless Data Pipeline"
project_id      = "serverless-data-pipeline-111"
region          = "europe-west1"
billing_account = "017F1D-A6D67E-93CD39"
org_id          = "97533724144"
folder_id       = "501022756737"

# Cloud Scheduler & Flight Targets
scheduler_sa_name = "flights-scheduler-sa"
flight_searches = {
  canada = {
    schedule           = "0 8 * * *"
    origin             = "BRU"
    destination        = "YUL"
    start_date         = "2027-09-03"
    trip_length        = 24
    flexibility_window = 2
    trip_type          = "round-trip"
    target_price       = 550
    alert_email        = "quentin.st-pierre@devoteam.com"
    currency           = "EUR"
    seat               = "economy"
    max_stops          = 0
  }
  madrid_guatemala = {
    schedule           = "0 8 * * *"
    origin             = "MAD"
    destination        = "Guatemala"
    start_date         = "2027-02-22"
    flexibility_window = 6
    trip_type          = "one-way"
    target_price       = 410
    alert_email        = "julia.czapp@gmail.com"
    currency           = "EUR"
    seat               = "economy"
    max_stops          = 0
  }
  poland_guatemala = {
    schedule           = "0 8 * * *"
    origin             = "Poland"
    destination        = "Guatemala"
    start_date         = "2027-02-22"
    flexibility_window = 6
    trip_type          = "one-way"
    target_price       = 500
    alert_email        = "julia.czapp@gmail.com"
    currency           = "EUR"
    seat               = "economy"
  }
}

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
