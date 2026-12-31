# Khor Guard — local development
#
#   make            setup -> build -> run, in that order
#   make help       every target
#
# Everything runs natively. PostgreSQL comes from Homebrew; no containers.

# ---------------------------------------------------------------------------
# 1. `all` first, steps in exact left-to-right order.
#
# .NOTPARALLEL is what actually guarantees that order. Without it, `make -j4`
# is free to start `run` before `setup` has finished — prerequisites are only
# sequential in a serial build.
# ---------------------------------------------------------------------------
.DEFAULT_GOAL := all
.NOTPARALLEL:

all: setup build run	## setup -> build -> run

# Override if you are on a different major version:  make PG=postgresql@17
PG      ?= postgresql@16
PGUSER  ?= khorguard
PGDB    ?= khorguard
PGPASS  ?= khorguard
PGHOST  ?= localhost
PGPORT  ?= 5432

.PHONY: all help setup build run \
        pg-install db db-stop db-reset env install check seed reseed \
        dev test lint fmt psql clean app-setup app-run

# ---------------------------------------------------------------------------
# The three steps
# ---------------------------------------------------------------------------

setup: db env install	## Postgres, .env, dependencies

build: check seed	## Compile-check the code, create tables, seed if empty

run: dev	## Start the API with auto-reload

# ---------------------------------------------------------------------------
# setup
# ---------------------------------------------------------------------------

pg-install:	## Install PostgreSQL with Homebrew (one time)
	brew install $(PG)

db:	## Start PostgreSQL and make sure the role and database exist
	@if pg_isready -q -h $(PGHOST) -p $(PGPORT) 2>/dev/null; then \
		echo 'postgres already running'; \
	else \
		command -v brew >/dev/null 2>&1 || { \
			echo 'postgres is not running and Homebrew was not found.'; \
			echo 'Start your own PostgreSQL on $(PGHOST):$(PGPORT), then re-run.'; \
			exit 1; }; \
		echo 'starting $(PG)...'; \
		brew services start $(PG) >/dev/null; \
	fi
	@printf 'waiting for postgres'
	@for i in $$(seq 1 30); do \
		pg_isready -q -h $(PGHOST) -p $(PGPORT) 2>/dev/null && { printf ' up\n'; break; }; \
		printf '.'; sleep 1; \
		if [ $$i -eq 30 ]; then printf '\nno response after 30s\n'; exit 1; fi; \
	done
	@# Homebrew makes your macOS account a superuser on the `postgres` database,
	@# so these run without any extra credentials. Both are idempotent.
	@psql -h $(PGHOST) -p $(PGPORT) -d postgres -tAc \
		"SELECT 1 FROM pg_roles WHERE rolname='$(PGUSER)'" | grep -q 1 || { \
		psql -h $(PGHOST) -p $(PGPORT) -d postgres -c \
			"CREATE ROLE $(PGUSER) LOGIN PASSWORD '$(PGPASS)' CREATEDB" >/dev/null && \
		echo 'created role $(PGUSER)'; }
	@psql -h $(PGHOST) -p $(PGPORT) -d postgres -tAc \
		"SELECT 1 FROM pg_database WHERE datname='$(PGDB)'" | grep -q 1 || { \
		createdb -h $(PGHOST) -p $(PGPORT) -O $(PGUSER) $(PGDB) && \
		echo 'created database $(PGDB)'; }

db-stop:	## Stop PostgreSQL
	brew services stop $(PG)

db-reset:	## Drop the database, recreate it, reseed
	dropdb -h $(PGHOST) -p $(PGPORT) --if-exists $(PGDB)
	$(MAKE) db
	$(MAKE) reseed

env:	## Create .env from the example if missing
	@test -f .env || (cp .env.example .env && echo 'created .env')

install:	## Install dependencies with uv
	uv sync -v

# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

check:	## Byte-compile every module, so a syntax error fails here not at runtime
	uv run python -m compileall -q core app ml scripts

seed:	## Create tables; insert sample rows only if the database is empty
	uv run python -m scripts.seed_db

reseed:	## Drop every table and seed from scratch
	uv run python -m scripts.seed_db --reset

# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------

dev:	## Run the API with auto-reload on 0.0.0.0:8000
	uv run uvicorn core.main:app --reload --host 0.0.0.0 --port 8000

# ---------------------------------------------------------------------------
# Quality
# ---------------------------------------------------------------------------

test:	## Run the test suite
	uv run pytest

lint:	## ruff check + format check
	uv run ruff check .
	uv run ruff format --check .

fmt:	## Format and autofix
	uv run ruff format .
	uv run ruff check --fix .

# ---------------------------------------------------------------------------
# Extras
# ---------------------------------------------------------------------------

psql:	## psql shell on the dev database
	psql -h $(PGHOST) -p $(PGPORT) -U $(PGUSER) -d $(PGDB)

app-setup:	## Flutter: generate platform folders and fetch packages
	cd mobile_app && flutter create . --project-name khorguard --platforms=android,ios
	cd mobile_app && flutter pub get

app-run:	## Flutter: run the mobile app
	cd mobile_app && flutter run

clean:	## Remove caches
	find . -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache .ruff_cache

help:	## List every target
	@grep -hE '^[a-zA-Z_ -]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
