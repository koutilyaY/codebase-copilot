variable "project_name" {
  description = "Short name used as a prefix for every resource this configuration creates."
  type        = string
  default     = "codebase-copilot"
}

variable "environment" {
  description = "Deployment environment name, e.g. 'dev', 'staging', 'prod'."
  type        = string
  default     = "dev"
}

variable "location" {
  description = "Azure region to deploy into."
  type        = string
  default     = "eastus"
}

variable "container_image" {
  description = "Fully qualified image reference the Container App should run, e.g. '<registry>.azurecr.io/codebase-copilot:latest'."
  type        = string
  default     = "codebase-copilot:latest"
}

variable "container_cpu" {
  description = "vCPU allocated to the Container App (Azure Container Apps requires specific cpu/memory pairings)."
  type        = number
  default     = 0.5
}

variable "container_memory" {
  description = "Memory allocated to the Container App."
  type        = string
  default     = "1Gi"
}

variable "min_replicas" {
  description = "Minimum number of Container App replicas. 0 allows scale-to-zero."
  type        = number
  default     = 0
}

variable "max_replicas" {
  description = "Maximum number of Container App replicas under HTTP-based autoscaling."
  type        = number
  default     = 3
}

variable "answer_generator" {
  description = "Value for the ANSWER_GENERATOR environment variable. 'extractive' requires no further configuration; 'azure_openai' requires enable_azure_openai = true."
  type        = string
  default     = "extractive"

  validation {
    condition     = contains(["extractive", "azure_openai"], var.answer_generator)
    error_message = "answer_generator must be either \"extractive\" or \"azure_openai\"."
  }
}

# --- Azure OpenAI (optional) -------------------------------------------------
# Off by default. The service runs fully offline with ANSWER_GENERATOR left
# at "extractive"; this block exists so a real deployment can opt into the
# Azure OpenAI-backed generator without a separate Terraform configuration.

variable "enable_azure_openai" {
  description = "Whether to provision an Azure OpenAI (Cognitive Services) resource and model deployment for ANSWER_GENERATOR=azure_openai."
  type        = bool
  default     = false
}

variable "azure_openai_sku" {
  description = "SKU for the Azure OpenAI Cognitive Services account."
  type        = string
  default     = "S0"
}

variable "azure_openai_model_name" {
  description = "Model to deploy behind the Azure OpenAI resource, e.g. 'gpt-4o-mini'."
  type        = string
  default     = "gpt-4o-mini"
}

variable "azure_openai_model_version" {
  description = "Model version for the Azure OpenAI deployment."
  type        = string
  default     = "2024-07-18"
}

variable "azure_openai_deployment_name" {
  description = "Name of the model deployment, used as the AZURE_OPENAI_DEPLOYMENT value."
  type        = string
  default     = "codebase-copilot-answer-generator"
}

variable "tags" {
  description = "Common tags applied to every resource."
  type        = map(string)
  default = {
    project = "codebase-copilot"
  }
}
