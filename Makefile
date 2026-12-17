.PHONY: data dev dev-backend dev-frontend test lint eval migrate typecheck test-frontend smoke docker-up docker-down

data:
	uv run --project backend python data/generator/generate_paykaro.py

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

dev:
	@echo "Run 'make dev-backend' and 'make dev-frontend' in separate terminals, or 'docker compose up --build'"

test:
	cd backend && uv run pytest -v

test-frontend:
	cd frontend && npx tsc --noEmit && npm test && npm run build

lint:
	cd backend && uv run ruff check app tests

eval:
	cd backend && uv run python -m app.scripts.eval_accuracy --min-precision 1 --min-recall 1

migrate:
	cd backend && uv run python -m app.db_migrate

typecheck:
	cd frontend && npx tsc --noEmit

smoke:
	cd backend && uv run python -m app.scripts.smoke_memory

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
