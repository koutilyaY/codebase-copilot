terraform {
  required_version = ">= 1.5"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  # No backend is configured on purpose: this configuration is provided as
  # infrastructure-as-code documentation and is validated in CI
  # (`terraform fmt -check` + `terraform validate`), but is never applied
  # against a live subscription as part of this project.
}

provider "azurerm" {
  features {}
}
