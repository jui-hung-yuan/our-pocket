.PHONY: check lint typecheck guard boundaries migrations test frontend api-types fmt hooks db migrate reset-db synthetic demo app app-demo phone-browser

# Where `make migrations` and pytest run. Both drop and recreate tables here,
# so this must never point at the database holding your real data.
TEST_DATABASE_URL ?= postgresql+psycopg://pocket:pocket@localhost:5432/pocket_test
export TEST_DATABASE_URL
# The app with synthetic data only, for the browser agents (D-059); rebuilt by every make app-demo.
DEMO_DATABASE_URL ?= postgresql+psycopg://pocket:pocket@localhost:5432/pocket_demo

## --- the one command: everything CI runs on every push ------------------------------
check: lint typecheck guard boundaries frontend migrations test  ## run all checks
	@echo "all checks passed"

lint:  ## ruff lint + formatting
	uv run ruff check .
	uv run ruff format --check .

typecheck:  ## mypy --strict on src/ and migrations/
	uv run mypy

guard:  ## no real CSV/PDF exports among the files git would commit
	uv run python scripts/guard_real_data.py --all

boundaries:  ## layer rules: interfaces → services → etl → db; extract/parse pure
	uv run lint-imports

migrations:  ## migrations apply, match db/schema.py, and downgrade cleanly
	DATABASE_URL=$(TEST_DATABASE_URL) uv run alembic upgrade head
	DATABASE_URL=$(TEST_DATABASE_URL) uv run alembic check
	DATABASE_URL=$(TEST_DATABASE_URL) uv run alembic downgrade base
	DATABASE_URL=$(TEST_DATABASE_URL) uv run alembic upgrade head

test:  ## pytest (DB tests skip if Postgres is down, unless REQUIRE_DB=1)
	uv run pytest -q

frontend: frontend/node_modules  ## React app: types, lint, tests, API types up to date
	cd frontend && npx tsc -b && npx oxlint && npx vitest run
	$(MAKE) api-types
	git diff --exit-code frontend/src/api/schema.ts || \
		(echo "frontend/src/api/schema.ts is out of date: commit the output of make api-types" && false)

frontend/node_modules: frontend/package-lock.json
	cd frontend && npm ci
	@touch $@

api-types:  ## regenerate the frontend's API types from FastAPI's OpenAPI schema (D-045)
	uv run python scripts/dump_openapi.py > frontend/openapi.json
	cd frontend && npx openapi-typescript openapi.json -o src/api/schema.ts

## --- development --------------------------------------------------------------------
fmt:
	uv run ruff format .
	uv run ruff check --fix .

hooks:  ## install the pre-commit guard and commit-message check into .git/hooks
	uv run pre-commit install

db:  ## start Postgres (app db `pocket` + `pocket_test`)
	docker compose up -d --wait

migrate:  ## apply migrations to DATABASE_URL (the app database)
	uv run alembic upgrade head

reset-db:  ## DELETE everything in the app database `pocket`, then migrate (re-import after)
	@read -p "Drop all data in the pocket database? Type pocket to confirm: " answer && [ "$$answer" = pocket ]
	docker compose exec -T db psql -U pocket -d pocket -v ON_ERROR_STOP=1 \
		-c "DROP SCHEMA IF EXISTS raw, staging, core CASCADE" -c "DROP TABLE IF EXISTS alembic_version"
	uv run alembic upgrade head

app: frontend/node_modules  ## the React app on http://localhost:5173, its API on :8000; Ctrl-C stops both
	trap 'trap - INT TERM EXIT; kill 0' INT TERM EXIT; \
	uv run uvicorn our_pocket.interfaces.api.app:create_app --factory --port 8000 --reload & \
	(cd frontend && npm run dev) & \
	wait

app-demo: frontend/node_modules  ## make app on a fresh pocket_demo database with synthetic data only; for agents
	@! lsof -iTCP:5173 -iTCP:8000 -sTCP:LISTEN -t >/dev/null || \
		(echo "ports 5173/8000 are in use: stop make app first" && false)
	docker compose exec -T db psql -U pocket -d pocket -v ON_ERROR_STOP=1 \
		-c "DROP DATABASE IF EXISTS pocket_demo WITH (FORCE)" -c "CREATE DATABASE pocket_demo OWNER pocket"
	DATABASE_URL=$(DEMO_DATABASE_URL) uv run alembic upgrade head
	DATABASE_URL=$(DEMO_DATABASE_URL) uv run python scripts/seed_demo.py
	DATABASE_URL=$(DEMO_DATABASE_URL) $(MAKE) app

# The Playwright version bundled with @playwright/mcp in .mcp.json: the two must move together.
phone-browser:  ## once per machine: the WebKit build phone-checker runs (D-059)
	npx -y playwright@1.66.0-alpha-2026-11-18 install webkit

synthetic:  ## regenerate every committed file under data/synthetic/
	uv run our-pocket synth fixtures

demo: migrate  ## end-to-end on synthetic data
	-uv run our-pocket account add "TR Demo" --institution trade_republic --owner Alex
	uv run our-pocket import data/synthetic/trade_republic/transactions_seed42.csv --account "TR Demo"
	@echo 'review the flags above, then: uv run our-pocket batch commit <id> --accept-warnings'
