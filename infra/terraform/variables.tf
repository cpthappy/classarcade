variable "hcloud_token" {
  description = "Hetzner-Cloud-API-Token. Leer lassen und HCLOUD_TOKEN setzen, damit nichts in Dateien landet."
  type        = string
  sensitive   = true
  default     = null
}

variable "name" {
  description = "Präfix für Server, Firewall und SSH-Key."
  type        = string
  default     = "classarcade-staging"
}

variable "server_type" {
  description = "cx22 (x86, 2 vCPU / 4 GB) oder cax11 (ARM, günstiger). Beide laufen mit den Images im Repo."
  type        = string
  default     = "cx22"
}

variable "location" {
  description = "nbg1 (Nürnberg), fsn1 (Falkenstein) oder hel1 (Helsinki)."
  type        = string
  default     = "nbg1"
}

variable "image" {
  description = "Ubuntu-LTS-Image mit python3 für Ansible."
  type        = string
  default     = "ubuntu-24.04"
}

variable "ssh_public_key_path" {
  description = "Öffentlicher SSH-Schlüssel, der auf den Server darf."
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "ssh_key_name" {
  description = "Name des SSH-Keys in Hetzner Cloud."
  type        = string
  default     = "classarcade-staging"
}

variable "ssh_allowed_cidrs" {
  description = "Pflichtfeld: von wo SSH erlaubt ist. Die eigene IP eintragen, z. B. [\"203.0.113.7/32\"]."
  type        = list(string)

  validation {
    condition     = length(var.ssh_allowed_cidrs) > 0
    error_message = "ssh_allowed_cidrs darf nicht leer sein. Trag die eigene IP ein, z. B. [\"203.0.113.7/32\"]."
  }
}

variable "play_domain" {
  description = "Lehrkraft-Domain, nur für Outputs und Doku."
  type        = string
  default     = "playclassarcade.com"
}

variable "join_domain" {
  description = "Klassen-Domain, nur für Outputs und Doku."
  type        = string
  default     = "joinclassarcade.com"
}
