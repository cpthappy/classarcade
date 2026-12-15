output "ipv4_address" {
  description = "Öffentliche IPv4 des Staging-Servers."
  value       = hcloud_server.staging.ipv4_address
}

output "ipv6_address" {
  description = "Öffentliche IPv6 des Staging-Servers."
  value       = hcloud_server.staging.ipv6_address
}

output "dns_records" {
  description = "Diese Records beim Domain-Anbieter setzen."
  value = {
    (var.play_domain) = hcloud_server.staging.ipv4_address
    (var.join_domain) = hcloud_server.staging.ipv4_address
  }
}

output "next_steps" {
  description = "Was nach dem Apply zu tun ist."
  value       = <<-EOT
    1. DNS: ${var.play_domain} und ${var.join_domain} als A-Record auf ${hcloud_server.staging.ipv4_address} zeigen lassen.
    2. Provisionieren: make provision
    3. Ausrollen: make deploy (FIREWORKS_API_KEY gesetzt)
  EOT
}
