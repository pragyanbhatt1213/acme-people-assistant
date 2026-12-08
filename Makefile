.PHONY: up down seed test test-frontend

up:
	docker compose up -d --build

down:
	docker compose down

seed:
	docker compose run --rm seed

test:
	docker compose up -d db
	cd backend && python -m pytest

test-frontend:
	npm --prefix frontend test
