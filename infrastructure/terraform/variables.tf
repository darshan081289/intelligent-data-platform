variable "aws_region" {
  description = "AWS region to deploy resources"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment (development, staging, production)"
  type        = string
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Environment must be development, staging, or production."
  }
}

variable "eks_node_instance_type" {
  description = "EC2 instance type for general EKS nodes"
  type        = string
  default     = "m5.xlarge"
}

variable "eks_min_nodes" {
  type    = number
  default = 2
}

variable "eks_max_nodes" {
  type    = number
  default = 10
}

variable "eks_desired_nodes" {
  type    = number
  default = 3
}

variable "rds_instance_class" {
  type    = string
  default = "db.t3.medium"
}

variable "rds_password" {
  type        = string
  description = "RDS master password"
  sensitive   = true
}

variable "redis_node_type" {
  type    = string
  default = "cache.t3.medium"
}
