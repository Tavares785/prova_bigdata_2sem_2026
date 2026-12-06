variable "region" {
  description = "Região AWS. O Learner Lab só permite us-east-1."
  type        = string
  default     = "us-east-1"
}

variable "lab_role_arn" {
  description = "ARN da LabRole do Learner Lab (arn:aws:iam::<conta>:role/LabRole). Não criamos roles."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/", var.lab_role_arn))
    error_message = "Informe um ARN de role IAM válido."
  }
}

variable "bucket_name" {
  description = "Nome globalmente único do bucket do data lake (minúsculas, números e hífens)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "Nome de bucket S3 inválido."
  }
}

variable "project" {
  description = "Prefixo dos recursos."
  type        = string
  default     = "mercadofacil"
}

variable "glue_worker_type" {
  description = "Tipo de worker do Glue Job (G.1X = 4 vCPU, 16 GB, 1 DPU)."
  type        = string
  default     = "G.1X"
}

variable "glue_number_of_workers" {
  description = "Número de workers do Glue Job (1 driver + N-1 executores)."
  type        = number
  default     = 4
}

variable "glue_timeout_minutes" {
  description = "Timeout do Glue Job, em minutos (limita custo em caso de travamento)."
  type        = number
  default     = 30
}
