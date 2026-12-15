# Infrastruktur — Hetzner Cloud mit Terraform und Ansible

Der Staging-Server ist reproduzierbar: **Terraform** legt Server, Firewall und
SSH-Key an, **Ansible** installiert Docker, schreibt die `.env` und rollt die App aus.
Beides liegt unter `infra/`, Secrets liegen verschlüsselt bzw. in Dateien außerhalb
des Repos:

| Secret | Wo |
|---|---|
| Hetzner-Token | `~/.config/classarcade/hcloud_token` (für `terraform apply`) |
| Fireworks-Key | Ansible-Vault: `group_vars/staging/vault.yml` (verschlüsselt) |
| Vault-Passwort | `~/.config/classarcade/vault_pass` (steht so in `ansible.cfg`) |

```
infra/
  terraform/   Server, Firewall, SSH-Key, erzeugte Ansible-Inventory
  ansible/     bootstrap (Docker) + deploy (rsync + compose up)
```

---

## Voraussetzungen

| Was | Woher |
|---|---|
| Hetzner-Cloud-Projekt + API-Token (Read/Write) | console.hetzner.cloud → Security → API-Tokens |
| SSH-Schlüsselpaar | `ssh-keygen -t ed25519` falls noch nicht vorhanden |
| DNS-Zugriff auf play-/joinclassarcade.com | beim Registrar |
| Terraform ≥ 1.6 | `brew install hashicorp/tap/terraform` |
| Ansible + Collection | `pip install ansible-core` bzw. vorhandenes Ansible |

Kosten: eine `cpx22` (4 GB RAM) liegt bei wenigen Euro im Monat, die IPv4
kostet extra. `cax11` (ARM) ist günstiger und funktioniert, weil alle Images
im Repo multi-arch sind.

---

## Einmalig: Server anlegen

```sh
export HCLOUD_TOKEN=...            # nicht in Dateien schreiben
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # optional, nur Abweichungen
terraform init
terraform plan
terraform apply
```

`apply` gibt die IP und die nötigen DNS-Records aus:

```sh
terraform output dns_records
terraform output next_steps
```

**DNS zuerst**, dann provisionieren — Caddy holt die TLS-Zertifikate erst,
wenn die Domains auf den Server zeigen.

### DNS-Records

Beim Registrar für **beide** Domains:

| Typ | Name | Wert |
|---|---|---|
| A | `@` | IPv4 aus `terraform output ipv4_address` |
| AAAA | `@` | IPv6 aus `terraform output ipv6_address` (optional) |

TTL klein halten (300 s), damit der erste Deploy nicht auf Propagation wartet.
Prüfen mit `dig +short playclassarcade.com` — es muss die Server-IP kommen.

**Cloudflare:** den Proxy (orange Wolke) fürs Staging **aus** lassen. Caddy braucht
direkten Zugriff für die ACME-Challenge; mit Proxy muss auf „Full (strict)"
umgestellt werden, sonst entstehen Zertifikatsfehler.

Pflicht in `terraform.tfvars` (ohne Wert bricht `terraform plan` ab):

```hcl
ssh_allowed_cidrs = ["203.0.113.7/32"]   # eigene IP, statt SSH offen zu lassen
```

## Einmalig: Server vorbereiten

```sh
cd infra/ansible
ansible-galaxy collection install -r requirements.yml
make provision        # oder: ansible-playbook playbooks/bootstrap.yml
```

Das installiert Docker (inkl. Compose-Plugin), Logrotation, automatische
Sicherheitsupdates und legt `/srv/classarcade` an.

Dazu kommt die Härtung:

- **ufw** aktiv, eingehend nur 22/80/443, ausgehend offen
- **fail2ban** für sshd (5 Versuche / 10 Minuten, 1 Stunde Sperre, `banaction = ufw`)
- **SSH** nur noch mit Schlüssel (`PasswordAuthentication no`, Root nur mit Key)
- **unattended-upgrades** aktiv

> ufw schützt **nicht** vor veröffentlichten Docker-Ports: Docker schreibt eigene
> iptables-Regeln. Deshalb binden Backend und Frontend im Compose nur an
> `127.0.0.1`; öffentlich ist allein Caddy (80/443). Die Hetzner-Cloud-Firewall
> aus Terraform bleibt als zweite Schicht davor.

## Ausrollen

Voraussetzung: Vault-Passwort-Datei und verschlüsselter Key.

```sh
# einmalig: Vault-Passwort und verschlüsselter Key
mkdir -p ~/.config/classarcade
openssl rand -base64 32 > ~/.config/classarcade/vault_pass
chmod 600 ~/.config/classarcade/vault_pass
# Passwort aus der Datei im Passwort-Manager sichern, dann:
cp infra/ansible/group_vars/staging/vault.yml.example infra/ansible/group_vars/staging/vault.yml
ansible-vault encrypt infra/ansible/group_vars/staging/vault.yml \
  --vault-password-file ~/.config/classarcade/vault_pass   # vault_fireworks_api_key eintragen

make deploy
```

Der Deploy synchronisiert den **lokalen Arbeitsstand** per rsync auf den Server
(kein Git-Zugang auf dem Server nötig), schreibt `/srv/classarcade/.env` mit
`0600`, baut die Images dort und wartet, bis HTTPS antwortet.

Erster Deploy dauert einige Minuten (Next.js-Build auf 2 vCPU). Danach:
<https://playclassarcade.com>.

## Automatisch deployen (GitHub Actions)

`.github/workflows/deploy.yml` rollt jeden Push auf `main` nach Staging — erst nach
grüner CI, mit `concurrency` gegen parallele Deploys. Manuell: *Actions → Deploy
Staging → Run workflow*.

Im Repo hinterlegen:

| Art | Name | Inhalt |
|---|---|---|
| Variable | `STAGING_HOST` | IP des Servers (`2.31.124.189`) |
| Secret | `STAGING_SSH_KEY` | privater Deploy-Key (ed25519, eigener Schlüssel nur für GitHub) |
| Secret | `FIREWORKS_API_KEY` | Fireworks-Key |

Der Workflow schreibt die Inventory aus `STAGING_HOST` und legt den Key aus dem
Secret ab; der Fireworks-Key kommt über die Umgebung, nicht aus dem Vault (der
bleibt lokal). Öffentlicher Gegenpart des Deploy-Keys liegt in
`root@staging:~/.ssh/authorized_keys`.

**Rotation:** neues Schlüsselpaar, Public Key auf den Server, Secret aktualisieren,
alten Eintrag entfernen. Der persönliche SSH-Key wird für den Deploy nicht gebraucht.

**SSH-Freigabe:** GitHub-Runner kommen aus wechselnden Adressen (der `actions`-Bereich
in `api.github.com/meta` hat über 8.000 CIDRs). Deshalb steht Staging-SSH auf
`0.0.0.0/0` und `::/0` — abgesichert durch **nur Key-Auth** und **fail2ban**
(5 Versuche/10 min). Für Produktion wieder auf feste Adressen einschränken.

---

## Was wo liegt

| Ort | Inhalt |
|---|---|
| Hetzner Cloud | Server `classarcade-staging`, Firewall `classarcade-staging-fw`, SSH-Key |
| `infra/terraform/terraform.tfstate` | State, **gitignored**, nur lokal |
| `infra/ansible/inventory.ini` | von Terraform erzeugt, **gitignored** |
| Server `/srv/classarcade` | synchronisierter Code + `.env` |
| Server `/srv/classarcade/.postgres_password` | einmalig erzeugtes DB-Passwort (Ansible) |
| Server Docker-Volumes | Postgres-Daten, Caddy-Zertifikate |

---

## Regeln

- **Secrets nie im Repo, nie im Chat.** Hetzner-Token und Vault-Passwort in
  `~/.config/classarcade/`, Fireworks-Key nur verschlüsselt im Vault.
- **State nicht committen.** Aktuell appliziert eine Person. Wenn mehrere
  deployen, zuerst ein Remote-Backend (S3 oder Terraform Cloud) einrichten.
- **DNS ist nicht automatisiert.** Die Domains liegen nicht zwingend bei Hetzner;
  die Records werden manuell gesetzt.
- **`terraform destroy` löscht den Server samt Postgres-Volume.** Vorher bewusst
  entscheiden, danach DNS aufräumen.

---

## Troubleshooting

| Symptom | Ursache |
|---|---|
| Caddy bekommt kein Zertifikat | DNS zeigt noch nicht auf die IP, oder Port 80/443 in der Firewall zu |
| `make deploy` hängt bei „Auf HTTPS warten" | Erster Build dauert lange → `docker compose logs -f caddy frontend` auf dem Server |
| `permission denied (publickey)` | falscher Key in `ssh_public_key_path`, oder `ssh_allowed_cidrs` schließt die eigene IP aus |
| Terraform will Server neu bauen | State gelöscht oder anderer Rechner — nicht einfach applyen, erst prüfen |
