variable "aws_region" {
  description = "AWS region for the platform stack."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Short name used in resource names."
  type        = string
  default     = "cloud-cost-intel"
}

variable "environment" {
  description = "Deployment environment tag."
  type        = string
  default     = "production"
}

variable "container_image" {
  description = "API image URI. Leave empty to use the ECR repository created here."
  type        = string
  default     = ""
}

variable "container_port" {
  description = "Port the API listens on."
  type        = number
  default     = 8000
}

variable "desired_count" {
  description = "Number of Fargate API tasks."
  type        = number
  default     = 2
}

variable "cpu" {
  description = "Fargate task CPU units."
  type        = number
  default     = 512
}

variable "memory" {
  description = "Fargate task memory in MiB."
  type        = number
  default     = 1024
}

variable "db_instance_class" {
  description = "RDS instance class."
  type        = string
  default     = "db.t4g.micro"
}

variable "db_allocated_storage" {
  description = "RDS storage in GB."
  type        = number
  default     = 20
}

variable "allowed_cidrs" {
  description = "CIDR blocks allowed to reach the load balancer. Restrict this in production."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "demo_mode" {
  description = "Run with synthetic AWS data and no credentials."
  type        = bool
  default     = true
}

variable "demo_account_role_arn" {
  description = "Optional read-only role ARN the platform may assume for scans in the deployed account."
  type        = string
  default     = ""
}

variable "enable_deletion_protection" {
  description = "Protect the database and load balancer from accidental deletion."
  type        = bool
  default     = false
}
