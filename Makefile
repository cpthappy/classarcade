.PHONY: help env up down logs backend-test frontend-test frontend-check test lint eval coverage bench infra-init infra-plan infra-apply provision deploy

help: ## Diese Hilfe
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

env: ## .env aus Vorlage anlegen (mit zufälligem DB-Passwort)
	@if [ -f .env ]; then \
		echo ".env existiert bereits"; \
	else \
		sed "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$$(openssl rand -hex 24)/" .env.example > .env; \
		echo ".env angelegt — FIREWORKS_API_KEY noch eintragen"; \
	fi

up: ## Alles lokal starten (db, backend, frontend)
	docker compose up --build

down: ## Alles stoppen
	docker compose down

logs: ## Logs aller Services
	docker compose logs -f

backend-test: ## Backend-Tests
	cd backend && python -m pytest

frontend-test: ## Frontend-Tests
	cd frontend && npm test

frontend-check: ## Frontend: Tests, Typen und Build
	cd frontend && npm test && npm run typecheck && npm run build

lint: ## Ruff
	cd backend && python -m ruff check .

test: lint backend-test frontend-check ## Alles, was CI auch macht

coverage: ## Backend-Tests mit Coverage-Report
	cd backend && python -m pytest --cov=app --cov=schemas --cov=eval --cov-report=term-missing

bench: ## Backend-Benchmark (API-Latenz, SSE-Fanout; ohne Modellaufrufe)
	cd backend && python -m bench.run

eval: ## Generierungs-Eval gegen Fireworks (kostet Tokens)
	cd backend && python -m eval.run

infra-init: ## Terraform initialisieren
	cd infra/terraform && terraform init

infra-plan: ## Terraform-Plan für Staging
	cd infra/terraform && terraform plan

infra-apply: ## Staging-Server anlegen (HCLOUD_TOKEN nötig)
	cd infra/terraform && terraform apply

provision: ## Server mit Ansible vorbereiten (Docker, Verzeichnisse)
	cd infra/ansible && ansible-playbook playbooks/bootstrap.yml

deploy: ## Staging ausrollen (Vault-Passwort-Datei nötig)
	cd infra/ansible && ansible-playbook --vault-password-file ~/.config/classarcade/vault_pass playbooks/deploy.yml
