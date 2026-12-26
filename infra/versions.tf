terraform {
  required_version = ">= 1.6.0"

  required_providers {
    civo = {
      source  = "civo/civo"
      version = "~> 1.1"
    }
  }

  backend "local" {
    path = "terraform.tfstate"
  }
}

provider "civo" {
  region = var.region
}
