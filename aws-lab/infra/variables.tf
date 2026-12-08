variable "region" {
  description = "Região do Learner Lab (a prova exige us-east-1)."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = var.region == "us-east-1"
    error_message = "O Learner Lab da prova usa somente us-east-1."
  }
}

variable "lab_role_arn" {
  description = "ARN da LabRole (AWS Details do Learner Lab), no formato arn:aws:iam::<conta>:role/LabRole."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/LabRole$", var.lab_role_arn))
    error_message = "Use o ARN da role IAM LabRole (arn:aws:iam::<conta>:role/LabRole), não o ARN de sessão assumed-role."
  }
}

variable "bucket_name" {
  description = "Nome do bucket S3 (único globalmente, minúsculas, 3 a 63 caracteres)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "Nome de bucket inválido."
  }
}

variable "esvaziar_bucket_no_destroy" {
  description = "Se true, o destroy apaga todos os objetos antes de remover o bucket. Padrão false: o destroy falha se houver dados, para não apagar nada sem decisão explícita."
  type        = bool
  default     = false
}

variable "glue_database_name" {
  description = "Banco do Glue Data Catalog para a camada gold."
  type        = string
  default     = "mercadofacil_gold"
}

variable "glue_job_name" {
  description = "Nome do job Glue."
  type        = string
  default     = "mercadofacil-etl"
}

variable "glue_crawler_name" {
  description = "Nome do crawler da gold."
  type        = string
  default     = "mercadofacil-gold-crawler"
}

variable "glue_worker_type" {
  description = "Tipo de worker do Glue (justificativa em nuvem.md)."
  type        = string
  default     = "G.1X"
}

variable "glue_number_of_workers" {
  description = "Número de workers (mínimo 2 para Spark; um deles é o driver). 3 = 2 executores G.1X: 147 s e ~US$ 0,05 para 5 M eventos, medido no Lab (nuvem.md)."
  type        = number
  default     = 3

  validation {
    condition     = var.glue_number_of_workers >= 2
    error_message = "Jobs Spark do Glue exigem ao menos 2 workers."
  }
}

variable "glue_timeout_minutes" {
  description = "Tempo máximo do job em minutos, para não consumir o orçamento do Lab em caso de erro. Medido no Lab: 147 s para 5 M eventos com 3 workers G.1X (nuvem.md)."
  type        = number
  default     = 60
}
