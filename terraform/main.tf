resource "google_project" "project" {
  name            = var.project_name
  project_id      = var.project_id
  billing_account = var.billing_account
  folder_id       = var.folder_id != "" ? var.folder_id : null
  org_id          = (var.org_id != "" && var.folder_id == "") ? var.org_id : null
}

resource "google_project_service" "services" {
  for_each = toset([
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "cloudfunctions.googleapis.com",
    "cloudbuild.googleapis.com",
    "run.googleapis.com",
    "workflows.googleapis.com",
    "cloudscheduler.googleapis.com",
    "monitoring.googleapis.com",
    "dataform.googleapis.com",
    "secretmanager.googleapis.com",
    "firestore.googleapis.com",
    "artifactregistry.googleapis.com",
    "iap.googleapis.com",
  ])
  project = google_project.project.project_id
  service = each.key

  disable_on_destroy = false
}

module "firestore" {
  source = "./modules/firestore"

  project_id = google_project.project.project_id
  region     = var.region

  depends_on = [google_project_service.services, module.cicd]
}

module "web_app" {
  source = "./modules/web_app"

  project_id             = google_project.project.project_id
  region                 = var.region
  service_name           = var.web_app_service_name
  service_account_name   = var.web_app_sa_name
  marts_dataset_id       = module.bigquery.marts_dataset_id
  workflow_name          = var.flight_workflow_name
  scheduler_sa_name      = var.scheduler_sa_name
  workflow_sa_name       = var.workflow_sa_name
  allowed_users          = var.allowed_users
  admin_emails           = var.admin_emails
  google_oauth_client_id = var.google_oauth_client_id
  resend_from_email      = var.resend_from_email

  depends_on = [google_project_service.services, module.cicd, module.bigquery, module.firestore]
}

module "scheduler" {
  source = "./modules/scheduler"

  project_id           = google_project.project.project_id
  region               = var.region
  scheduler_sa_name    = var.scheduler_sa_name
  web_app_service_name = module.web_app.service_name
  web_app_uri          = module.web_app.service_uri
  dispatcher_schedule  = var.dispatcher_schedule

  depends_on = [google_project_service.services, module.web_app]
}

module "workflows" {
  source = "./modules/workflows"

  project_id               = google_project.project.project_id
  region                   = var.region
  function_uri             = module.cloud_function.function_uri
  function_name            = module.cloud_function.function_name
  dataform_repo_name       = module.dataform.repository_name
  dataform_runner_sa_email = module.dataform.dataform_runner_sa_email
  marts_dataset_id         = module.bigquery.marts_dataset_id
  web_app_service_name     = module.web_app.service_name
  web_app_uri              = module.web_app.service_uri

  workflow_sa_name = var.workflow_sa_name
  workflow_name    = var.flight_workflow_name

  depends_on = [google_project_service.services, module.cloud_function, module.dataform, module.bigquery, module.web_app]
}

module "dataform" {
  source = "./modules/dataform"

  project_id            = google_project.project.project_id
  region                = var.region
  git_repository_url    = "https://github.com/${var.github_owner}/${var.github_repo}.git"
  workflow_sa_email     = "${var.workflow_sa_name}@${google_project.project.project_id}.iam.gserviceaccount.com"
  raw_dataset_id        = module.bigquery.dataset_id
  staging_dataset_id    = module.bigquery.staging_dataset_id
  marts_dataset_id      = module.bigquery.marts_dataset_id
  assertions_dataset_id = module.bigquery.assertions_dataset_id
  biglake_connection_id = module.bigquery.biglake_connection_id

  depends_on = [google_project_service.services, module.bigquery]
}

module "cloud_function" {
  source = "./modules/cloud_function"

  project_id           = google_project.project.project_id
  region               = var.region
  raw_data_bucket_name = var.raw_data_bucket_name

  cloud_function_sa_name = var.cloud_function_sa_name
  cloud_function_name    = var.cloud_function_name

  depends_on = [google_project_service.services]
}

module "bigquery" {
  source = "./modules/bigquery"

  project_id      = google_project.project.project_id
  dataset_id      = var.dataset_id
  table_id        = var.table_id
  region          = var.region
  raw_bucket_name = module.storage.bucket_name

  depends_on = [google_project_service.services, module.storage]
}

module "storage" {
  source = "./modules/storage"

  project_id              = google_project.project.project_id
  region                  = var.region
  bucket_name             = var.raw_data_bucket_name
  cloud_function_sa_email = module.cloud_function.function_sa_email

  depends_on = [google_project_service.services, module.cloud_function]
}

module "monitoring" {
  source = "./modules/monitoring"

  project_id          = google_project.project.project_id
  alert_email_address = var.alert_email_address
  workflow_name       = module.workflows.workflow_name

  depends_on = [google_project_service.services, module.workflows]
}

module "cicd" {
  source = "./modules/cicd"

  project_id   = google_project.project.project_id
  github_owner = var.github_owner
  github_repo  = var.github_repo

  terraform_cicd_sa         = var.terraform_cicd_sa
  cloud_build_trigger_name  = var.cloud_build_trigger_name
  terraform_apply_approvers = var.terraform_apply_approvers
  artifact_registry_repo    = "flight-tracker"
  web_app_service_name      = var.web_app_service_name
  depends_on                = [google_project_service.services]
  region                    = var.region
}
