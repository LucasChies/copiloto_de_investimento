terraform {
  required_version = ">= 1.7.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.110"
    }
  }
  backend "azurerm" {
    resource_group_name  = "tfstate"
    storage_account_name = "tfstate11226"
    container_name       = "tfstate"
    key                  = "copiloto-investimentos.tfstate"
  }
}

provider "azurerm" {
  features {}
}

data "azurerm_client_config" "current" {}

locals {
  tags_finops = {
    Projeto     = "Copiloto-Investimentos"
    CentroCusto = "IA-Financeira"
    Ambiente    = "Dev"
    ManagedBy   = "Terraform-AzureDevOps"
  }

  # Recursos já existentes (não gerenciados por este código)
  openai_resource_group       = "quantra"
  openai_account_name         = "ai-cloudcgroup"
  openai_deployment           = "ai-copilot-finance"
  openai_embedding_deployment = "text-embedding-3-small"

  # Região dos serviços de compute (Container Apps)
  app_location = "eastus"
}

# ------------------------------------------------------------
# Recursos EXISTENTES (somente leitura)
# ------------------------------------------------------------
data "azurerm_cognitive_account" "openai" {
  name                = local.openai_account_name
  resource_group_name = local.openai_resource_group
}

# ------------------------------------------------------------
# Recursos NOVOS deste projeto
# ------------------------------------------------------------

# 1. Grupo de Recursos do projeto
resource "azurerm_resource_group" "rg" {
  name     = "rg-copiloto-investimentos-dev"
  location = "eastus2"
  tags     = local.tags_finops
}

# 2. Azure AI Search (Banco Vetorial para RAG de Relatórios da CVM)
resource "azurerm_search_service" "ai_search" {
  name                          = "srch-copiloto-fin-001" # Deve ser único globalmente
  resource_group_name           = azurerm_resource_group.rg.name
  location                      = "eastus"
  sku                           = "free"
  public_network_access_enabled = true
  local_authentication_enabled  = true

  identity {
    type = "SystemAssigned"
  }

  tags = local.tags_finops
}

# 3. Azure Key Vault (Cofre de Segredos)
resource "azurerm_key_vault" "kv" {
  name                       = "kv-copiloto-fin-001" # Deve ser único globalmente (máx 24 caracteres)
  location                   = azurerm_resource_group.rg.location
  resource_group_name        = azurerm_resource_group.rg.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  soft_delete_retention_days = 7
  purge_protection_enabled   = true
  enable_rbac_authorization  = false # usa access policies, pois a service connection não pode criar role assignments

  network_acls {
    default_action = "Allow"
    bypass         = "AzureServices"
  }

  tags = local.tags_finops
}

# Permissão para o Azure DevOps gravar segredos no Key Vault
resource "azurerm_key_vault_access_policy" "devops_kv_admin" {
  key_vault_id       = azurerm_key_vault.kv.id
  tenant_id          = data.azurerm_client_config.current.tenant_id
  object_id          = data.azurerm_client_config.current.object_id
  secret_permissions = ["Get", "List", "Set", "Delete", "Purge", "Recover"]
}

# Segredo 1: Chave do Azure OpenAI (existente)
resource "azurerm_key_vault_secret" "openai_key" {
  name            = "azure-openai-api-key"
  value           = data.azurerm_cognitive_account.openai.primary_access_key
  key_vault_id    = azurerm_key_vault.kv.id
  content_type    = "text/plain"
  expiration_date = "2027-12-31T23:59:59Z"

  depends_on = [azurerm_key_vault_access_policy.devops_kv_admin]
}

# Segredo 2: Chave do Azure AI Search
resource "azurerm_key_vault_secret" "search_key" {
  name            = "azure-search-api-key"
  value           = azurerm_search_service.ai_search.primary_key
  key_vault_id    = azurerm_key_vault.kv.id
  content_type    = "text/plain"
  expiration_date = "2027-12-31T23:59:59Z"

  depends_on = [azurerm_key_vault_access_policy.devops_kv_admin]
}

# 4. Azure Container Registry (ACR) para guardar a imagem Docker
resource "azurerm_container_registry" "acr" {
  name                = "acrcopilotofin001" # Apenas letras e números, único globalmente
  resource_group_name = azurerm_resource_group.rg.name
  location            = local.app_location
  sku                 = "Basic"
  admin_enabled       = true # Necessário sem role assignment (AcrPull). Trocar por RBAC quando possível.
  tags                = local.tags_finops
}

# 5. Log Analytics Workspace (observabilidade do Container Apps)
resource "azurerm_log_analytics_workspace" "logs" {
  name                = "log-copiloto-fin-001"
  location            = local.app_location
  resource_group_name = azurerm_resource_group.rg.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = local.tags_finops
}

# 6. Ambiente do Container Apps
resource "azurerm_container_app_environment" "aca_env" {
  name                       = "cae-copiloto-fin-001"
  location                   = local.app_location
  resource_group_name        = azurerm_resource_group.rg.name
  log_analytics_workspace_id = azurerm_log_analytics_workspace.logs.id
  tags                       = local.tags_finops
}

# 7. Identidade gerenciada do Container App
# Criada antes do app para evitar ciclo: o app lê o Key Vault com esta identidade.
resource "azurerm_user_assigned_identity" "aca" {
  name                = "id-copiloto-fin-001"
  resource_group_name = azurerm_resource_group.rg.name
  location            = local.app_location
  tags                = local.tags_finops
}

# Permissão de leitura de segredos no Key Vault para a identidade do app
resource "azurerm_key_vault_access_policy" "aca_kv_reader" {
  key_vault_id       = azurerm_key_vault.kv.id
  tenant_id          = data.azurerm_client_config.current.tenant_id
  object_id          = azurerm_user_assigned_identity.aca.principal_id
  secret_permissions = ["Get", "List"]
}

# 8. Aplicação containerizada (escala para zero = custo FinOps mínimo)
resource "azurerm_container_app" "aca" {
  name                         = "ca-copiloto-fin-001"
  container_app_environment_id = azurerm_container_app_environment.aca_env.id
  resource_group_name          = azurerm_resource_group.rg.name
  revision_mode                = "Single"
  tags                         = local.tags_finops

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.aca.id]
  }

  # Segredos lidos do Key Vault com a identidade gerenciada
  secret {
    name                = "openai-key"
    key_vault_secret_id = azurerm_key_vault_secret.openai_key.versionless_id
    identity            = azurerm_user_assigned_identity.aca.id
  }

  secret {
    name                = "search-key"
    key_vault_secret_id = azurerm_key_vault_secret.search_key.versionless_id
    identity            = azurerm_user_assigned_identity.aca.id
  }

  # Senha do ACR (usuário admin), necessária sem role AcrPull
  secret {
    name  = "acr-password"
    value = azurerm_container_registry.acr.admin_password
  }

  registry {
    server               = azurerm_container_registry.acr.login_server
    username             = azurerm_container_registry.acr.admin_username
    password_secret_name = "acr-password"
  }

  ingress {
    external_enabled = true
    target_port      = 8000 # Imagem de exemplo escuta na 80. Troque para 8000 com a sua imagem.
    transport        = "auto"
    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  template {
    min_replicas = 0 # FinOps: zera o custo quando não há requisições
    max_replicas = 2

    container {
      name   = "copiloto-api"
      image  = "mcr.microsoft.com/azuredocs/containerapps-helloworld:latest" # Placeholder até o 1º deploy da pipeline-app
      cpu    = 0.5
      memory = "1Gi"

      env {
        name  = "AZURE_OPENAI_ENDPOINT"
        value = data.azurerm_cognitive_account.openai.endpoint
      }
      env {
        name  = "AZURE_OPENAI_DEPLOYMENT"
        value = local.openai_deployment
      }
      env {
        name  = "AZURE_SEARCH_ENDPOINT"
        value = "https://${azurerm_search_service.ai_search.name}.search.windows.net"
      }
      env {
        name        = "AZURE_OPENAI_KEY"
        secret_name = "openai-key"
      }
      env {
        name        = "AZURE_SEARCH_KEY"
        secret_name = "search-key"
      }
      env {
        name  = "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
        value = local.openai_embedding_deployment
      }
    }
  }

  depends_on = [azurerm_key_vault_access_policy.aca_kv_reader]
}

