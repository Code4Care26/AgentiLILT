# LILT Volunteer Platform

Bootstrap for the hackathon MVP described in [Plan.md](./Plan.md).

## Workspace layout

- `frontend/` Vue 3 + Vite application
- `backend/` FastAPI application with Alembic scaffold
- `docker-compose.yml` local API + PostgreSQL services

## Frontend

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies `/api` requests to `http://localhost:8000`.

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Local Docker services

```bash
docker compose up --build
```

Frontend: `http://localhost:5173`

API docs: `http://localhost:8000/docs`

API health check: `GET http://localhost:8000/health`

## Messaging setup

Set up SMTP: myaccount.google.com/apppasswords

Set up WhatsApp token with Meta for Developers using Meta Business Suite

business.facebook.com

https://developers.facebook.com

## Login

Currently the DB is set up with one admin user.

Username: admin

Password: admin1234