# Scaleway-first setup guide (no Docker database)

This guide helps you run the backend with **Scaleway Managed PostgreSQL** as your database (instead of a local Docker Postgres).

## 1. What you already have in this repository

- `backend/` FastAPI app with SQLAlchemy 2
- `backend/alembic/` database migrations
- Staff auth (email/password + JWT)
- Volunteer invitation flow using signed URL tokens

## 2. Create your Scaleway Managed PostgreSQL instance

1. Log in to Scaleway Console.
2. Go to **Data & Databases > Managed Databases**.
3. Create a PostgreSQL instance (start with a small plan for dev).
4. Create:
   - one database (example: `lilt_volunteers`)
   - one user (example: `app_user`)
5. In **Access control / Authorized networks**, add your IP so your machine can connect.

## 3. Collect connection values

From Scaleway, copy:

- host (endpoint)
- port (usually `5432`)
- database name
- username
- password

Build your SQLAlchemy URL:

```text
postgresql+psycopg://USERNAME:PASSWORD@HOST:5432/DB_NAME?sslmode=require
```

## 4. Configure backend environment

From repo root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set:

- `DATABASE_URL` to your Scaleway URL
- `JWT_SECRET_KEY` to a long random secret
- `INVITATION_TOKEN_SECRET` to another long random secret
- `PUBLIC_BASE_URL` to the URL where users open invitation links (frontend URL)

## 5. Run migrations on Scaleway DB

```bash
cd backend
source .venv/bin/activate
alembic upgrade head
```

If this works, your schema is now on Scaleway PostgreSQL.

## 6. Start backend locally (connected to Scaleway DB)

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open:

- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

## 7. First API usage flow

1. Register first staff user:
   - `POST /api/v1/auth/register-first-staff`
2. Login:
   - `POST /api/v1/auth/login`
3. Copy `access_token` and click **Authorize** in `/docs` with:
   - `Bearer <your_token>`
4. Create volunteers and events.
5. Create invitations via `POST /api/v1/events/{event_id}/invitations`.
6. Open `response_url` from the response to simulate volunteer accept/decline without account.

## 8. Common Scaleway beginner issues

- **Timeout/connection refused**: your current IP is not in authorized networks.
- **TLS/SSL errors**: keep `?sslmode=require` in `DATABASE_URL`.
- **Auth failed**: verify database user/password from Scaleway, not your Scaleway console login.
- **Migration fails with relation exists**: confirm current revision, then run only missing migrations.

## 9. Minimal production deployment outline on Scaleway

1. Push this backend to a Git repository.
2. Build a container image.
3. Push to **Scaleway Container Registry**.
4. Deploy in **Scaleway Serverless Containers**.
5. Set environment variables (`DATABASE_URL`, secrets, etc.).
6. Run `alembic upgrade head` during release pipeline before serving traffic.
