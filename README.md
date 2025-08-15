# RCW-E25 API

## Stack

FastAPI, SQLAlchemy, Alembic, JWT (python-jose), SQLite/PostgreSQL

## Run (SQLite)

- `uvicorn app.main:app --reload`

## Run (Postgres via Docker)

- `docker compose up -d db adminer`
- set `DATABASE_URL=postgresql+psycopg://rcw:rcwpass@localhost:5432/rcw_e25`
- `alembic upgrade head`
- `uvicorn app.main:app --reload`

## Auth

- Register: `POST /api/v1/auth/register`
- Login (OAuth2 form): `POST /api/v1/auth/login`
- Swagger: `/docs` (bouton Authorize)

## Endpoints

- Transactions: créer / chercher / statut / reçu JSON/PDF
- Dashboard: `/api/v1/dashboard/summary`
- Taux change: `POST /api/v1/rates`, `GET /api/v1/rates/latest`
- Alertes: `GET /api/v1/alerts`, `POST /api/v1/alerts/{id}/resolve`
