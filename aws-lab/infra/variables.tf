variable "region" {
  description = "Região obrigatória do AWS Academy Learner Lab."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = var.region == "us-east-1"
    error_message = "A prova exige a região us-east-1."
  }
}

variable "lab_role_arn" {
  description = "ARN da LabRole existente no Learner Lab."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/.+$", var.lab_role_arn))
    error_message = "Informe o ARN completo da LabRole do Learner Lab."
  }
}

variable "bucket_name" {
  description = "Nome globalmente único do bucket de dados."
  type        = string

  validation {
    condition = (
      length(var.bucket_name) >= 3 &&
      length(var.bucket_name) <= 63 &&
      can(regex("^[a-z0-9][a-z0-9.-]*[a-z0-9]$", var.bucket_name)) &&
      !strcontains(var.bucket_name, "..")
    )
    error_message = "Use nome S3 de 3 a 63 caracteres, minúsculo, sem '..'."
  }
}

variable "project_name" {
  description = "Prefixo dos recursos de catálogo e Glue."
  type        = string
  default     = "mercadofacil"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.project_name))
    error_message = "Use prefixo minúsculo com 3 a 31 letras, números ou hífens."
  }
}
