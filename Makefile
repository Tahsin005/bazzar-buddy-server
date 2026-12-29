VENV := venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
MANAGE := $(PYTHON) manage.py
COMPOSE := docker compose

.DEFAULT_GOAL := help
.PHONY: help venv install setup migrate makemigrations run superuser shell sqlite \
        docker-build docker-up docker-down docker-logs docker-migrate docker-shell docker-sqlite \
        clean

help: ## Show available make targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

venv: ## Create Python virtual environment in ./venv
	python3 -m venv $(VENV)

install: venv ## Install Python dependencies into ./venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

setup: install migrate ## Create venv, install deps, and apply SQLite migrations

migrate: ## Apply database migrations
	$(MANAGE) migrate

makemigrations: ## Create new database migrations
	$(MANAGE) makemigrations

run: ## Run Django development server locally
	$(MANAGE) runserver

superuser: ## Create a Django superuser
	$(MANAGE) createsuperuser

shell: ## Open Django shell
	$(MANAGE) shell

sqlite: ## Open local SQLite shell on db.sqlite3
	sqlite3 db.sqlite3

docker-build: ## Build the Docker image
	$(COMPOSE) build

docker-up: ## Start the server container with SQLite in detached mode
	$(COMPOSE) up -d --build

docker-down: ## Stop and remove Docker containers
	$(COMPOSE) down

docker-logs: ## Tail Docker container logs
	$(COMPOSE) logs -f

docker-migrate: ## Run Django migrations inside the container
	$(COMPOSE) exec server python manage.py migrate

docker-shell: ## Open Django shell inside the container
	$(COMPOSE) exec server python manage.py shell

docker-sqlite: ## Open SQLite shell inside the container
	$(COMPOSE) exec server sqlite3 /app/db.sqlite3

clean: ## Remove venv and Python cache files
	rm -rf $(VENV)
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name '*.py[cod]' -delete
