variable "region" {
  type        = string
  description = "Lightsail region. Sydney is the closest region to New Zealand."
  default     = "ap-southeast-2"
}

variable "availability_zone" {
  type        = string
  description = "Lightsail availability zone for the game server."
  default     = "ap-southeast-2a"
}

variable "instance_name" {
  type        = string
  description = "Lightsail instance name."
  default     = "river-club"
}

variable "bundle_id" {
  type        = string
  description = "Lightsail plan. nano_3_0 is the 0.5 GB / $5 Linux plan with IPv4."
  default     = "nano_3_0"
}

variable "blueprint_id" {
  type        = string
  description = "Ubuntu image. 24.04 ships Python 3.12."
  default     = "ubuntu_24_04"
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key imported into Lightsail. Keep the private key off the instance state if you can."
}

variable "ssh_allowed_cidr" {
  type        = string
  description = "CIDR allowed to SSH. Use your public IP with /32 when you can."
  default     = "0.0.0.0/0"
}

variable "domain_name" {
  type        = string
  description = "Apex domain for Lightsail DNS, for example example.com. Leave empty to skip DNS."
  default     = ""
}

variable "hostname" {
  type        = string
  description = "Host label under domain_name. play.example.com uses hostname=play."
  default     = "play"
}
