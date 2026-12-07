# ------------------------------------------------------------
# Outputs
# ------------------------------------------------------------
output "app_url" {
  value = "https://${azurerm_container_app.aca.ingress[0].fqdn}"
}

output "acr_login_server" {
  value = azurerm_container_registry.acr.login_server
}

output "key_vault_name" {
  value = azurerm_key_vault.kv.name
}

output "openai_endpoint" {
  value = data.azurerm_cognitive_account.openai.endpoint
}

output "search_endpoint" {
  value = "https://${azurerm_search_service.ai_search.name}.search.windows.net"
}