output "resource_group_name" {
  description = "Name of the resource group everything is provisioned into."
  value       = azurerm_resource_group.main.name
}

output "container_registry_login_server" {
  description = "Login server for the Azure Container Registry, e.g. 'codebasecopilotdevacr.azurecr.io'."
  value       = azurerm_container_registry.main.login_server
}

output "container_app_url" {
  description = "Public HTTPS URL of the deployed Codebase Copilot Container App."
  value       = "https://${azurerm_container_app.main.latest_revision_fqdn}"
}

output "azure_openai_endpoint" {
  description = "Endpoint of the Azure OpenAI resource, if enable_azure_openai = true."
  value       = var.enable_azure_openai ? azurerm_cognitive_account.openai[0].endpoint : null
}
