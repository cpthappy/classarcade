provider "hcloud" {
  # Fällt auf HCLOUD_TOKEN zurück, wenn var.hcloud_token leer ist.
  token = var.hcloud_token
}

resource "hcloud_ssh_key" "staging" {
  name       = var.ssh_key_name
  public_key = trimspace(file(pathexpand(var.ssh_public_key_path)))
}

resource "hcloud_firewall" "staging" {
  name = "${var.name}-fw"

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "22"
    source_ips = var.ssh_allowed_cidrs
  }

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "80"
    source_ips = ["0.0.0.0/0", "::/0"]
  }

  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "443"
    source_ips = ["0.0.0.0/0", "::/0"]
  }

  rule {
    direction  = "in"
    protocol   = "icmp"
    source_ips = ["0.0.0.0/0", "::/0"]
  }
}

resource "hcloud_server" "staging" {
  name         = var.name
  server_type  = var.server_type
  image        = var.image
  location     = var.location
  ssh_keys     = [hcloud_ssh_key.staging.id]
  firewall_ids = [hcloud_firewall.staging.id]

  public_net {
    ipv4_enabled = true
    ipv6_enabled = true
  }

  labels = {
    project = "classarcade"
    env     = "staging"
  }

  lifecycle {
    ignore_changes = [ssh_keys]
  }
}

# Ansible liest die erzeugte Inventory-Datei. Sie ist gitignored,
# weil sie die IP des Servers enthält.
resource "local_file" "ansible_inventory" {
  filename        = "${path.module}/../ansible/inventory.ini"
  file_permission = "0600"

  content = <<-EOT
    [staging]
    ${hcloud_server.staging.ipv4_address} ansible_user=root

    [staging:vars]
    ansible_python_interpreter=/usr/bin/python3
  EOT
}
