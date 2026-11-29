.PHONY: up down logs migrate lint format test build dev

COMPOSE = docker compose -f infra/docker-compose.yml

dev:
	powershell -ExecutionPolicy Bypass -File scripts/dev.ps1

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

migrate:
	cd apps/api && alembic upgrade head

lint:
	cd apps/api && ruff check . && black --check . && mypy --strict app
	cd apps/web && npm run lint && npm run typecheck

format:
	cd apps/api && ruff check --fix . && black .
	cd apps/web && npm run format

test:
	cd apps/api && pytest
	cd apps/web && npm test

build:
	cd apps/web && npm run build
