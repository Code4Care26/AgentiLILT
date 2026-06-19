---
name: LILT Volunteer Platform
overview: "Build a hackathon MVP for LILT event-volunteer management: a Python/FastAPI web platform on Scaleway where staff plan events, invite candidates, review responses, assign groups, and send one-way WhatsApp notifications with token-based reply links. Participation and hours are tracked automatically from event assignments and attendance."
todos:
  - id: bootstrap-repo
    content: "Create lilt-volunteers repo: FastAPI backend, Vue 3 frontend, docker-compose with Postgres, Alembic migrations"
    status: pending
  - id: data-model
    content: "Implement PostgreSQL schema: volunteers, events, invitations (token-based), assignments, participation_records, whatsapp_messages"
    status: pending
  - id: staff-api-ui
    content: Build staff auth, volunteer directory (CSV import), event CRUD, and event detail dashboard with response filters
    status: pending
  - id: public-reply
    content: Build token-based public reply page (/r/{token}) with accept/decline and mobile-first UI
    status: pending
  - id: assignment-flow
    content: "Implement group selection workflow: assign volunteers, mark not_selected, attendance marking, auto hours calculation"
    status: pending
  - id: whatsapp-service
    content: Integrate WhatsApp Cloud API with Italian utility templates + mock mode; send on invite, assignment, and not-selected
    status: pending
  - id: scaleway-deploy
    content: "Deploy to Scaleway: Managed PostgreSQL, Container Registry, Serverless Container, env secrets, demo seed data"
    status: pending
isProject: false
---

# LILT Event Volunteer Management — Hackathon MVP

## Problem scope

From the [hackathon brief](/Users/ciprian.cojan/Downloads/testo%20per%20hachaton%20(1)%20(1).docx), the **first general objective** is a single tool to plan activities, involve volunteers, and track participation/hours. Your listed features map directly to **event volunteers** (Tour della Prevenzione, raccolta fondi, etc.):

- Collect candidature (adesioni)
- Keep history of volunteers who applied but were not selected
- Notify all volunteers about assignments
- Send operational messages only to the assigned event group

Clinic recurring shifts and logistics volunteers are **out of MVP scope** but the data model will leave room to extend later.

## Solution architecture

```mermaid
flowchart TB
  subgraph staff [Staff Web App]
    Events[Create and manage events]
    Invite[Invite candidate volunteers]
    Review[Review responses]
    Assign[Assign final group]
    Notify[Send WhatsApp updates]
    Hours[Mark attendance and export hours]
  end

  subgraph volunteer [Volunteer touchpoints]
    WA[WhatsApp notification]
    ReplyPage[Token-based reply page]
  end

  subgraph backend [Scaleway - Python FastAPI]
    API[REST API]
    WAClient[WhatsApp Cloud API client]
    TokenSvc[Invitation token service]
  end

  subgraph data [Scaleway Managed PostgreSQL]
    DB[(Events, Volunteers, Invitations, Assignments, Hours)]
  end

  Events --> API
  Invite --> API
  Review --> API
  Assign --> API
  Notify --> WAClient
  Hours --> API
  API --> DB
  WAClient --> WA
  WA --> ReplyPage
  ReplyPage --> API
  Assign --> WAClient
```

## Tech stack

| Layer | Choice | Why |
|-------|--------|-----|
| Backend | **FastAPI** + **SQLAlchemy 2** + **Alembic** | Python per your requirement; fast to build, good OpenAPI docs |
| Frontend | **Vue 3 + Vite** + **Vue Router** + **Pinia** | Staff dashboard + public reply pages; Composition API for fast hackathon iteration |
| Database | **Scaleway Managed PostgreSQL** | Relational model fits events, invitations, audit trail |
| Hosting | **Scaleway Serverless Containers** + **Container Registry** | Native Python Docker deploy, pay-per-use |
| Static assets | **Scaleway Object Storage** (optional) | Serve built frontend if not bundled in container |
| Messaging | **Meta WhatsApp Cloud API** (utility templates) | Required for one-way outbound; no inbound parsing needed for MVP |
| Auth | Staff: email/password (JWT). Volunteers: **signed URL tokens** (no account) | Matches your reply-channel choice |

## Core user flows

### 1. Staff plans an event
- Create event: title, type (Tour / raccolta fondi / altro), location, date, start/end time, slots needed, notes.
- Event status: `draft` → `open_for_applications` → `closed` → `completed`.

### 2. Invite candidates
- Staff picks volunteers from directory (import CSV or manual add: name, phone E.164, email optional, skills/tags).
- System creates one **invitation** per volunteer with a unique, expiring token (e.g. 7 days).
- Batch-send WhatsApp **utility template** including: event name, date, place, and reply link:
  `https://app.lilt.example/r/{token}`

### 3. Volunteer replies (web, no login)
- Public page shows event summary and two actions: **Accetto** / **Non posso**.
- Optional short note field.
- Idempotent: second visit shows current response.
- Response stored on `EventInvitation` with timestamp.

### 4. LILT selects the group
- Staff dashboard for each event:
  - **Accepted** / **Declined** / **No response**
  - Full list including volunteers who applied but will not be selected (audit requirement from brief)
- Staff checks volunteers to assign (respecting `slots_needed`).
- On confirm:
  - Create `EventAssignment` records
  - Set invitation outcome: `selected` or `not_selected`
  - Trigger WhatsApp notifications:
    - Assigned: confirmation + operational details
    - Not selected: polite decline (kept in DB for reporting)
    - No response: optional reminder before deadline

### 5. Event group + operational comms
- Each event has an implicit **group** = assigned volunteers.
- Staff can send **event-scoped WhatsApp messages** only to that group (one-way broadcast via template).
- Message log stored for traceability.

### 6. Automatic participation and hours
- On event completion, staff marks attendance (bulk confirm assigned list).
- Hours auto-calculated: `end_time - start_time` (editable override per volunteer).
- Aggregates by event type / month for impact reporting (“xxx ore nel 2026”).

## Data model (PostgreSQL)

Essential tables:

- `staff_users` — LILT managers
- `volunteers` — master list (~200), phone unique, opt-in flag
- `events` — event metadata + status + slots_needed
- `event_invitations` — `(event_id, volunteer_id, token_hash, status, response, responded_at, selection_outcome)`
- `event_assignments` — final roster
- `participation_records` — `(event_id, volunteer_id, hours, attended, confirmed_at)`
- `whatsapp_messages` — outbound log `(volunteer_id, template, payload, status, provider_message_id)`

Key enums:
- Invitation response: `pending | accepted | declined`
- Selection outcome: `pending | selected | not_selected`
- Event status: `draft | open | closed | completed`

## WhatsApp integration (one-way)

**Prerequisite (non-code, start early):** Meta Business account + WhatsApp Business phone number + **pre-approved Italian utility templates**. Template approval can take hours—draft copy on day 1.

Recommended templates (Italian):
1. `lilt_event_invitation` — event details + `{{1}}` reply URL
2. `lilt_assignment_confirmed` — event + role/time
3. `lilt_not_selected` — thank-you, keep engaging
4. `lilt_event_update` — operational message to assigned group

Implementation in Python:
- `WhatsAppService` wrapping `POST https://graph.facebook.com/v22.0/{phone_number_id}/messages`
- Async job queue (simple: FastAPI `BackgroundTasks` for hackathon; Celery later if volume grows)
- Store delivery status from Meta webhooks (optional MVP+: webhook endpoint to update `whatsapp_messages.status`)

**Important constraint:** outbound messages outside the 24h window must use approved templates—not free-form text.

## Web application screens

### Staff (authenticated)
1. **Login**
2. **Volunteers** — list, import CSV, search
3. **Events** — list + create/edit
4. **Event detail** — tabs:
   - Overview
   - Candidates & responses (table with filters)
   - Assign group (checkbox select + confirm)
   - Group messaging (send template to assigned)
   - Attendance & hours
5. **Reports** — total hours by period / event type

### Public (token-based)
1. **`/r/{token}`** — invitation response page (mobile-first)
2. **`/r/{token}/grazie`** — confirmation after submit

## Project structure (new repo)

```
lilt-volunteers/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/          # routes: auth, events, volunteers, invitations, whatsapp
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/     # invitation, assignment, hours, whatsapp
│   │   └── core/         # config, security, db
│   ├── alembic/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── views/        # StaffDashboard, EventDetail, ReplyPage
│   │   ├── components/
│   │   ├── router/       # Vue Router (staff routes + public /r/:token)
│   │   ├── stores/       # Pinia stores (auth, events, volunteers)
│   │   └── api/          # Axios/fetch client for FastAPI
│   ├── vite.config.ts
│   └── package.json
├── docker-compose.yml    # local dev: api + postgres
└── README.md
```

## Scaleway deployment

1. **Managed PostgreSQL** in `fr-par` (or your preferred region)
2. **Container Registry** namespace
3. Build & push `linux/amd64` image
4. **Serverless Container**: port `8080`, env vars for DB URL, JWT secret, WhatsApp tokens
5. Custom domain + HTTPS (Scaleway LB or container domain)
6. Secrets via Scaleway **Secret Manager** or container secret env vars

Local dev uses `docker-compose` with Postgres; WhatsApp can be mocked with a `WHATSAPP_MOCK=true` flag that logs messages instead of sending.

## Hackathon delivery phases

### Phase A — Working core (day 1)
- FastAPI project + Postgres schema + migrations
- Staff auth + volunteer CRUD + event CRUD
- Invitation tokens + public reply page
- Event detail with response table

### Phase B — Selection workflow (day 1–2)
- Assign group UI + selection outcomes
- Track not-selected applicants (audit)
- Participation/hours on event completion
- Basic hours report

### Phase C — WhatsApp (day 2)
- Meta API client + 2–4 templates
- Send on invite, assignment, not-selected
- Message log in admin UI

### Phase D — Deploy + demo polish (day 2)
- Deploy to Scaleway
- Seed ~10 demo volunteers + 2 events
- End-to-end demo script for jury

## Demo script (for presentation)

1. LILT staff creates “Tour della Prevenzione — Milano, 15 luglio”
2. Invites 5 volunteers → WhatsApp sent (show log + mock/real message)
3. 3 accept via link, 1 declines, 1 no response — visible in dashboard
4. Staff assigns 2 volunteers → confirmations sent; declined/not-selected tracked
5. Staff sends operational update to assigned group only
6. After event: mark attendance → dashboard shows hours donated

## Risks and mitigations

| Risk | Mitigation |
|------|------------|
| WhatsApp template approval delay | Mock mode + pre-submit templates day 1; demo with real send if approved |
| Phone number format errors | Normalize to E.164 on import; validate before send |
| GDPR / consent | `whatsapp_opt_in` flag on volunteer; only message opted-in numbers |
| Cold starts on Serverless Containers | Set min scale = 1 during demo; keep image under 1 GB |

## Out of scope for this MVP (future)

- Recurring clinic/logistics shift scheduling
- Two-way WhatsApp (volunteer replies via chat)
- Mobile native app
- Substitutions / absence management for recurring shifts
- SSO with LILT identity systems

## Success criteria

- Single web tool to create events and event groups
- Candidates receive WhatsApp with link and can accept/decline without login
- Staff see all responses including not-selected history
- Staff assign final group and notify via WhatsApp
- Hours automatically computed and exportable for impact reporting
