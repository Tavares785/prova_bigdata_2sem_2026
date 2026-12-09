# Versões fixadas: o enunciado exige o provider aws 5.31.0.
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.31.0"
    }
  }
}

# Credenciais NÃO aparecem aqui: o provider lê as variáveis de ambiente
# AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY e AWS_SESSION_TOKEN (ou o perfil
# indicado em AWS_PROFILE), copiadas do "AWS Details" do Learner Lab.
provider "aws" {
  region = var.regiao

  default_tags {
    tags = {
      Projeto = "mercadofacil"
      Parte   = "B"
      Gerido  = "terraform"
    }
  }
}
