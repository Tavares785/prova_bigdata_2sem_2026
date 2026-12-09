# O que muda de aluno para aluno fica em variáveis, preenchidas num
# terraform.tfvars local (não versionado). Veja terraform.tfvars.example.

variable "regiao" {
  description = "Região AWS. O Learner Lab só libera us-east-1."
  type        = string
  default     = "us-east-1"
}

variable "lab_role_arn" {
  description = "ARN da LabRole da sua conta (arn:aws:iam::<conta>:role/LabRole)."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/LabRole$", var.lab_role_arn))
    error_message = "Informe o ARN completo da LabRole: arn:aws:iam::<12 dígitos>:role/LabRole."
  }
}

variable "nome_bucket" {
  description = "Nome globalmente único do bucket (minúsculas, números e hífens)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.nome_bucket))
    error_message = "Use 3 a 63 caracteres: letras minúsculas, números e hífens."
  }
}

variable "prefixo" {
  description = "Prefixo dos nomes dos recursos Glue/Athena."
  type        = string
  default     = "mercadofacil"
}

variable "glue_tipo_worker" {
  description = "Tipo de worker do Glue Job (G.1X = 4 vCPU, 16 GB, 1 DPU)."
  type        = string
  default     = "G.1X"
}

variable "glue_numero_workers" {
  description = "Número de workers do Glue Job (mínimo do Glue 4.0 é 2)."
  type        = number
  default     = 2

  validation {
    condition     = var.glue_numero_workers >= 2
    error_message = "O Glue 4.0 exige pelo menos 2 workers."
  }
}

variable "glue_timeout_minutos" {
  description = "Tempo máximo do job antes de ser abortado (protege o orçamento do Lab)."
  type        = number
  default     = 30
}
