locals {
  fqdn = var.domain_name == "" ? "" : "${var.hostname}.${var.domain_name}"
}

resource "aws_lightsail_key_pair" "game" {
  name       = "${var.instance_name}-key"
  public_key = var.ssh_public_key
}

resource "aws_lightsail_instance" "game" {
  name              = var.instance_name
  availability_zone = var.availability_zone
  blueprint_id      = var.blueprint_id
  bundle_id         = var.bundle_id
  key_pair_name     = aws_lightsail_key_pair.game.name
  ip_address_type   = "dualstack"
  user_data         = file("${path.module}/cloud-init.sh")

  tags = {
    Project = "river-club"
    Role    = "online-dealer"
  }
}

resource "aws_lightsail_static_ip" "game" {
  name = "${var.instance_name}-ip"
}

resource "aws_lightsail_static_ip_attachment" "game" {
  static_ip_name = aws_lightsail_static_ip.game.name
  instance_name  = aws_lightsail_instance.game.name
}

resource "aws_lightsail_instance_public_ports" "game" {
  instance_name = aws_lightsail_instance.game.name

  port_info {
    protocol  = "tcp"
    from_port = 22
    to_port   = 22
    cidrs     = [var.ssh_allowed_cidr]
  }

  port_info {
    protocol  = "tcp"
    from_port = 80
    to_port   = 80
    cidrs     = ["0.0.0.0/0"]
  }

  port_info {
    protocol  = "tcp"
    from_port = 443
    to_port   = 443
    cidrs     = ["0.0.0.0/0"]
  }
}

resource "aws_lightsail_domain" "game" {
  count       = var.domain_name == "" ? 0 : 1
  domain_name = var.domain_name
}

resource "aws_lightsail_domain_entry" "play" {
  count       = var.domain_name == "" ? 0 : 1
  domain_name = aws_lightsail_domain.game[0].domain_name
  name        = var.hostname
  type        = "A"
  target      = aws_lightsail_static_ip.game.ip_address
}
