terraform {
  required_version = ">= 1.6"

  required_providers {
    hcloud = {
      source  = "hetznercloud/hcloud"
      version = "~> 1.49"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }

  # State liegt bewusst lokal (terraform.tfstate, gitignored).
  # Nur eine Person appliziert Staging. Wenn das Team breiter deployt,
  # hier ein S3-Backend oder Terraform Cloud ergänzen — nicht den State committen.
}
