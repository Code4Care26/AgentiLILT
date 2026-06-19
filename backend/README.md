# Backend (FastAPI + SQLAlchemy 2 + Alembic)

Minimal backend for LILT volunteer events with:

- Staff auth with JWT
- Volunteer directory
- Event CRUD
- Signed invitation links for volunteers (no account)
- Alembic migrations for PostgreSQL

## Quick start

1. Create a Python 3.12+ virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and update values.
4. Run migrations:
   ```bash
   alembic upgrade head
   ```
5. Start the API:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

OpenAPI docs are available at `/docs`.

## Main endpoints

- `POST /api/v1/auth/register-first-staff`
- `POST /api/v1/auth/login`
- `GET /api/v1/volunteers`
- `POST /api/v1/volunteers`
- `GET /api/v1/events`
- `POST /api/v1/events`
- `POST /api/v1/events/{event_id}/invitations`
- `GET /api/v1/public/invitations/{token}`
- `POST /api/v1/public/invitations/{token}/reply`
