locals {
  name_prefix = "${var.project_name}-${var.environment}"
  # ACR names must be globally unique, alphanumeric only, 5-50 chars.
  acr_name = replace("${var.project_name}${var.environment}acr", "-", "")
}

resource "azurerm_resource_group" "main" {
  name     = "rg-${local.name_prefix}"
  location = var.location
  tags     = var.tags
}

# --- Container registry -------------------------------------------------------

resource "azurerm_container_registry" "main" {
  name                = local.acr_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "Basic"
  admin_enabled       = false
  tags                = var.tags
}

# --- Container Apps environment -----------------------------------------------

resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-${local.name_prefix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = var.tags
}

resource "azurerm_container_app_environment" "main" {
  name                       = "cae-${local.name_prefix}"
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  tags                       = var.tags
}

# --- Identity + ACR pull access ------------------------------------------------

resource "azurerm_user_assigned_identity" "app" {
  name                = "id-${local.name_prefix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = var.tags
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

# --- Container App ---------------------------------------------------------

resource "azurerm_container_app" "main" {
  name                         = "ca-${local.name_prefix}"
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"
  tags                         = var.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.app.id
  }

  template {
    min_replicas = var.min_replicas
    max_replicas = var.max_replicas

    container {
      name   = "codebase-copilot"
      image  = var.container_image
      cpu    = var.container_cpu
      memory = var.container_memory

      env {
        name  = "ANSWER_GENERATOR"
        value = var.answer_generator
      }

      dynamic "env" {
        for_each = var.enable_azure_openai ? [1] : []
        content {
          name  = "AZURE_OPENAI_ENDPOINT"
          value = azurerm_cognitive_account.openai[0].endpoint
        }
      }

      dynamic "env" {
        for_each = var.enable_azure_openai ? [1] : []
        content {
          name        = "AZURE_OPENAI_API_KEY"
          secret_name = "azure-openai-api-key"
        }
      }

      dynamic "env" {
        for_each = var.enable_azure_openai ? [1] : []
        content {
          name  = "AZURE_OPENAI_DEPLOYMENT"
          value = var.azure_openai_deployment_name
        }
      }

      liveness_probe {
        transport = "HTTP"
        path      = "/health"
        port      = 8000
      }

      readiness_probe {
        transport = "HTTP"
        path      = "/health"
        port      = 8000
      }
    }
  }

  dynamic "secret" {
    for_each = var.enable_azure_openai ? [1] : []
    content {
      name  = "azure-openai-api-key"
      value = azurerm_cognitive_account.openai[0].primary_access_key
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8000
    transport        = "http"

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

# --- Azure OpenAI (optional, variable-gated) ------------------------------------
# Not created unless enable_azure_openai = true. The default runtime and
# default test suite never require this resource to exist: ANSWER_GENERATOR
# defaults to "extractive", which needs no Azure OpenAI resource at all.

resource "azurerm_cognitive_account" "openai" {
  count               = var.enable_azure_openai ? 1 : 0
  name                = "aoai-${local.name_prefix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  kind                = "OpenAI"
  sku_name            = var.azure_openai_sku
  tags                = var.tags
}

resource "azurerm_cognitive_deployment" "answer_generator" {
  count                = var.enable_azure_openai ? 1 : 0
  name                 = var.azure_openai_deployment_name
  cognitive_account_id = azurerm_cognitive_account.openai[0].id

  model {
    format  = "OpenAI"
    name    = var.azure_openai_model_name
    version = var.azure_openai_model_version
  }

  sku {
    name = "Standard"
  }
}
