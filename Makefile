.PHONY: up down dev-api dev-web test lint seed

up:            ## Sobe tudo (Postgres + API + painel)
	docker compose up --build

down:
	docker compose down

dev-api:       ## API local com SQLite em http://localhost:8000
	cd backend && .venv/bin/alembic upgrade head && .venv/bin/uvicorn app.main:app --reload --port 8000

dev-web:       ## Painel local em http://localhost:5173 (proxy para a API)
	cd frontend && npm run dev

test:
	cd backend && .venv/bin/pytest -q
	cd frontend && npm test

lint:
	cd backend && .venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests && .venv/bin/mypy app
	cd frontend && npm run lint && npm run typecheck

seed:
	cd backend && .venv/bin/python -m app.services.seed
