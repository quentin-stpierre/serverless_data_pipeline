variable "project_id" {
  description = "The GCP Project ID"
  type        = string
}

variable "region" {
  description = "The region for the Firestore Native database"
  type        = string
}

variable "collection_name" {
  description = "Firestore collection name for flight trackings"
  type        = string
  default     = "flight_trackings"
}
