.PHONY: help env up down logs backend-test frontend-check test lint deploy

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

frontend-check: ## Frontend: Typen und Build
	cd frontend && npm run typecheck && npm run build

lint: ## Ruff
	cd backend && python -m ruff check .

test: lint backend-test frontend-check ## Alles, was CI auch macht

deploy: ## Staging aktualisieren (siehe docs/staging.md)
	git pull --ff-only && docker compose --profile staging up -d --build
