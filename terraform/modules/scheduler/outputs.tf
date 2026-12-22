output "dispatcher_job_name" {
  description = "Name of the single Firestore dispatcher Cloud Scheduler job"
  value       = google_cloud_scheduler_job.flight_dispatcher.name
}

output "dispatcher_job_id" {
  description = "ID of the single Firestore dispatcher Cloud Scheduler job"
  value       = google_cloud_scheduler_job.flight_dispatcher.id
}
