# Bazzar Buddy Backend API

Welcome to the backend repository of **Bazzar Buddy**, an online marketplace built with Django REST Framework. This repository provides the RESTful API that powers the Bazzar Buddy platform.

## Features

- **User Authentication:** Token-based authentication for accessing protected API endpoints.
- **Product Listings:** Create, read, update, and delete your own product listings; browse publicly with category, price, availability, and search filters.
- **User Management:** Endpoints for registration, login, password changes, and updating user profiles.
- **Order Management:** Endpoints for purchasing products and tracking transactions/deposits.
- **Reviews:** API endpoint for users to leave reviews on products.
- **Filtering:** Filtering functionality for product listings by category and price.

## Tech Stack

- **Backend:** Django, Django REST Framework
- **Database:** SQLite (default for local & Docker), PostgreSQL supported via `DATABASE_URL`
- **Containerization:** Docker & Docker Compose

## Getting Started

### Option 1: Local Setup (with `Makefile` & `venv`)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Tahsin005/bazzar-buddy-server.git
   cd bazzar-buddy-server
   ```

2. **Set up virtual environment, install dependencies, and migrate SQLite:**
   ```bash
   make setup
   ```

3. **Create a superuser (optional):**
   ```bash
   make superuser
   ```

4. **Run the development server:**
   ```bash
   make run
   ```

5. **Inspect the SQLite database (optional):**
   ```bash
   make sqlite
   ```

### Option 2: Docker (with SQLite)

1. **Build and start the container:**
   ```bash
   make docker-up
   ```
   Migrations run automatically on startup and persist to `db.sqlite3`.

2. **Useful Docker commands:**
   ```bash
   make docker-logs      # Tail container logs
   make docker-migrate   # Run migrations inside the container
   make docker-shell     # Open Django shell inside the container
   make docker-sqlite    # Open SQLite shell inside the container
   make docker-down      # Stop and remove containers
   ```

### Environment Variables (Optional)

Create `shortlisted/.env` if you want to override defaults:

```env
SECRET_KEY=change-me-to-a-long-random-string
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
FRONTEND_URL=http://localhost:5173
BACKEND_URL=http://127.0.0.1:8000
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATABASE_URL=sqlite:///db.sqlite3
EMAIL=your-email@gmail.com
EMAIL_PASSWORD=your-app-password
TOKEN_TTL_DAYS=14
```

See `shortlisted/.env.example` for the full template. `shortlisted/.env` is git-ignored.

## API

Once running, the API is available at `http://127.0.0.1:8000/`:

- Canonical: `http://127.0.0.1:8000/api/v1/` (`user/`, `product/`, `transaction/`)
- Alias kept for older clients: `http://127.0.0.1:8000/api/`

Authenticated endpoints expect `Authorization: Token <key>`. Tokens rotate on login/password change and expire after `TOKEN_TTL_DAYS` (default 14).

## Tests & CI

```bash
venv/bin/python manage.py check
venv/bin/python manage.py makemigrations --check --dry-run
venv/bin/python manage.py test
```

CI runs these on every push and pull request (`.github/workflows/ci.yml`).

Run `make help` to see all available Makefile targets.
