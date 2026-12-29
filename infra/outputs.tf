output "static_ip" {
  description = "Public IPv4 address of the game server."
  value       = aws_lightsail_static_ip.game.ip_address
}

output "hostname" {
  description = "Public hostname when Lightsail DNS is enabled."
  value       = local.fqdn
}

output "ssh" {
  description = "SSH command after the instance is running. Ubuntu images use the ubuntu user."
  value       = "ssh ubuntu@${aws_lightsail_static_ip.game.ip_address}"
}
