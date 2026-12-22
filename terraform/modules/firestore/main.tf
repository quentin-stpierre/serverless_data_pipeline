resource "google_firestore_database" "default" {
  project                     = var.project_id
  name                        = "(default)"
  location_id                 = var.region
  type                        = "FIRESTORE_NATIVE"
  concurrency_mode            = "OPTIMISTIC"
  app_engine_integration_mode = "DISABLED"
  delete_protection_state     = "DELETE_PROTECTION_ENABLED"
}

resource "google_firestore_index" "owner_status_created" {
  project    = var.project_id
  database   = google_firestore_database.default.name
  collection = var.collection_name

  fields {
    field_path = "owner_email"
    order      = "ASCENDING"
  }

  fields {
    field_path = "status"
    order      = "ASCENDING"
  }

  fields {
    field_path = "created_at"
    order      = "DESCENDING"
  }
}

resource "google_firestore_index" "status_last_triggered" {
  project    = var.project_id
  database   = google_firestore_database.default.name
  collection = var.collection_name

  fields {
    field_path = "status"
    order      = "ASCENDING"
  }

  fields {
    field_path = "last_triggered_at"
    order      = "ASCENDING"
  }
}
