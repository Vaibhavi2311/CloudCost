output "api_url" {
  description = "Public URL of the API behind the load balancer."
  value       = "http://${aws_lb.api.dns_name}"
}

output "ecr_repository_url" {
  description = "Push the backend image here before the service can start."
  value       = aws_ecr_repository.api.repository_url
}

output "database_endpoint" {
  description = "RDS endpoint (private)."
  value       = aws_db_instance.postgres.address
}

output "reports_bucket" {
  description = "S3 bucket for generated reports."
  value       = aws_s3_bucket.reports.bucket
}

output "scanner_role_arn" {
  description = "Read-only role ARN to enter on the Accounts page."
  value       = aws_iam_role.scanner_read_only.arn
}

output "app_secret_arn" {
  description = "Secrets Manager ARN holding the app SECRET_KEY."
  value       = aws_secretsmanager_secret.app_secret.arn
}
