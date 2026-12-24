# Project 3 – Absence & Capacity (Phase 1)

Starter scaffold for the Absence & Capacity Management project.

## Included
- FastAPI backend with `GET /health`
- React + TypeScript + Vite frontend
- PostgreSQL service through Docker Compose
- Environment variable example
- Basic `.gitignore`

## Prerequisites
- Git
- Python 3.11+
- Node.js 20+
- Docker Desktop

## 1. Start PostgreSQL

From the project root:

```powershell
docker compose up -d db
```

PostgreSQL is exposed locally on port `5432`.
Database: `absence_capacity`
Username: `app_user`
Password: `change_me_local`

These are local development credentials only. Change them before sharing or deploying.

## 2. Start the backend (Windows PowerShell)

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head      # creates / updates the tables (run again after pulling new migrations)
uvicorn app.main:app --reload
```

Open:
- API health: http://127.0.0.1:8000/health
- Swagger UI: http://127.0.0.1:8000/docs

Expected health response:

```json
{
  "status": "ok",
  "service": "absence-capacity-api"
}
```

### Troubleshooting: `ModuleNotFoundError: No module named 'app'`

Don't run `main.py` directly (`python app\main.py` or the editor's ▶ Run button). Python then looks for imports
inside `backend\app\` and can't find the `app` package. Start the app with **uvicorn** from the `backend` folder
instead:

```powershell
cd backend
uvicorn app.main:app --reload          # or: python -m uvicorn app.main:app --reload
```

uvicorn is the web server: it listens on port 8000 and passes each request to the FastAPI `app` object in
`app/main.py`. `--reload` restarts it when you save a file.

## 3. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install          # again after pulling, when package.json changed
npm run dev
```

Open the local URL printed by Vite (normally http://localhost:5173).

The frontend calls the backend through Vite's proxy: requests to `/api/...` are forwarded to
`http://localhost:8000` (see `frontend/vite.config.ts`), so the backend must be running too. In Docker Compose
the target is `http://backend:8000`, set with `API_PROXY_TARGET`.

**Login :** Users can access the application by entering their registered username and password on the login page. After successful authentication, the system generates a JWT access token and allows the user to access the application based on their assigned role. 

## 4. API rules (all members)

- JSON fields are camelCase: `minRequiredFte`, `teamLeadEmployeeId`.
- Errors always look like `{"error": {"code": "FORBIDDEN", "message": "...", "details": {}}}`.
  In code: `raise ApiError(403, "FORBIDDEN", "Not allowed.")` (see `app/errors.py`).
- Codes: `VALIDATION_ERROR` 400 · `UNAUTHENTICATED` 401 · `FORBIDDEN` 403 · `NOT_FOUND` 404 · `TEAM_NAME_TAKEN` /
  `ALREADY_TEAM_LEAD` 409.
- Temporary login (until Member 4): headers `X-Role` (`EMPLOYEE` / `TEAM_LEAD` / `HR_ADMIN`) and `X-Employee-Id`.
  In Swagger they are the **x-role** / **x-employee-id** boxes, in the app the **Demo login** bar.
- UI rules for all screens: `docs/ui_design_guidelines.md`.

## 5. Check Team Management

**Who can do what**

| Action | Who |
|---|---|
| Create a team | `TEAM_LEAD` (becomes lead and member; one team per lead – the button is hidden once you lead a team) |
| Make someone a Team Lead so they can create a team | `HR_ADMIN`: `PATCH /api/v1/accounts/{id}` with `{"systemRole": "TEAM_LEAD"}` (active employee only; Swagger `/docs`, no screen yet) |
| Take the `TEAM_LEAD` role away | `HR_ADMIN`, only if the person leads no team (else assign a new lead first) |
| See the team list and team details | everyone |
| See a team's members | members of that team, `HR_ADMIN` (other members see names only) |
| Edit (name, description, min FTE) | the lead of that team only |
| Change the team lead | `HR_ADMIN` only |
| Deactivate / activate | `HR_ADMIN` only (deactivate: lead must be the last active member; the lead is released) |

**1. Tests** – in `backend`: `pytest` → all pass. In `frontend`: `npm test` (Team Management pages, API mocked) → all pass.

**2. Test data** – pgAdmin, Query Tool:

```sql
INSERT INTO employees (first_name, last_name, email, job_title, employment_type, working_time_share, start_date, status)
VALUES ('Ada',  'Weber',   'ada@example.com',  'Manager',   'PERMANENT', 1.0, '2025-01-01', 'ACTIVE'),
       ('Ben',  'Klein',   'ben@example.com',  'Developer', 'PERMANENT', 0.8, '2025-01-01', 'ACTIVE'),
       ('Cara', 'Schmidt', 'cara@example.com', 'Tester',    'PERMANENT', 1.0, '2025-01-01', 'ACTIVE')
RETURNING id, first_name;
```

**3. In the app** (http://localhost:5173) – log in using the appropriate test account before performing each test.

| # | Login Account | Action | Expected Result |
|---|---|---|---|
| 1 | `TEAM_LEAD` / Ada | Create team `Development`, FTE `5` | Success message, team in the list |
| 2 | `TEAM_LEAD` / Ada | Open Teams again | No **+ Create team** button, hint "You lead team “Development”…" (API: 409 "You already lead a team.") |
| 3 | `TEAM_LEAD` / Cara | Create ` development ` | "A team with this name already exists." |
| 4 | – | pgAdmin: `UPDATE employees SET team_id = (SELECT id FROM teams WHERE name = 'Development') WHERE email = 'ben@example.com';` | Ben is a member |
| 5 | anyone | Search `DEV`, then `xyz` | Development only, then "No team matches" |
| 6 | `TEAM_LEAD` / Ada | Open Development | Members with details, **Edit** (no Deactivate) |
| 7 | `EMPLOYEE` / Ben | Open Development | Member names only, no buttons |
| 8 | `EMPLOYEE` / Cara | Open Development | "Only members of this team and HR Admin can see its members." |
| 9 | `TEAM_LEAD` / Ada | **Edit** → change description → **Save** | "Team … was updated." |
| 10 | `HR_ADMIN` | Open Development → **Deactivate** → OK | "This team still has 1 active member besides its lead. Move them to other teams first." |
| 10b | `HR_ADMIN` | Move Ben to another team (or `UPDATE employees SET team_id = NULL WHERE email = 'ben@example.com';`), then **Deactivate** | Badge INACTIVE, Team lead "No team lead", Ada's role is now `EMPLOYEE` |
| 10c | `HR_ADMIN` | **Activate** | "This team has no active team lead. Assign a team lead first." → **Change team lead**, then **Activate** → ACTIVE |
| 11 | anyone | Open `/teams/999` | "Team not found" |
| 12 | `HR_ADMIN` | After 10b Ada is `EMPLOYEE`: `PATCH /api/v1/accounts/{Ada's account id}` `{"systemRole": "TEAM_LEAD"}` | 200; Ada logs in again and sees **+ Create team** |
| 13 | `HR_ADMIN` | Same call with `{"systemRole": "EMPLOYEE"}` for a lead who still leads a team | 409 "This employee leads team … Assign a new team lead first." |

**Start again:** `UPDATE employees SET team_id = NULL; DELETE FROM teams;`

**Tip:** 403 where you expected 409 → that employee id is not the lead of this team.

## 6. Start everything with Docker

**1. Settings (only once).** Copy the example file and set your own values. Never commit `.env`.

```powershell
copy .env.example .env
```

Then put a long random secret into `.env` (the secret is not shown on screen):

```powershell
backend\.venv\Scripts\python -c "import secrets,pathlib; p=pathlib.Path('.env'); p.write_text(p.read_text().replace('replace_with_a_long_random_secret_of_at_least_32_characters', secrets.token_urlsafe(48))); print('OK: secret set' if 'replace_with' not in p.read_text() else 'NOT SET')"
```

**2. Build and start:**

```powershell
docker compose up --build
```

This builds and starts PostgreSQL, the backend and the frontend. The backend container runs
`alembic upgrade head` first, so the tables are created in the (new, empty) Docker database.
The frontend is a production build served by nginx, which forwards `/api` to the backend.

- Frontend: http://localhost:5173 · Swagger UI: http://localhost:8000/docs · Health: http://localhost:8000/health
- `docker compose ps` shows `healthy` for all three containers when everything runs.
- Database data stays in the Docker volume `postgres_data` when containers restart
  (`docker compose down` keeps it; only `docker compose down -v` deletes it).
- Test data in the Docker database (local only, well-known passwords):
  `docker compose exec backend python seed_absence_types.py`,
  `docker compose exec backend python create_test_user.py` (HR Admin `testuser`) and
  `docker compose exec backend python create_test_team_lead.py` (Team Lead `teamlead`).
- The Docker database is **separate** from a PostgreSQL installed on Windows. pgAdmin: `localhost:5432`,
  user and password from your `.env`.
- **Stop the Windows PostgreSQL service first**, or both want port 5432 (`port is already allocated`).
- If a page does not open: `docker compose ps` shows which container is not running, and
  `docker compose logs backend` / `docker compose logs frontend` shows why.
- For development with hot reload, keep using `npm run dev` and `uvicorn --reload` (sections 3 and 4).

## 7. Git initialisation

If the repository is not already a Git repository:

```powershell
git init
git add .
git commit -m "Initial Phase 1 project scaffold"
```

Suggested branch workflow:
- `main`: stable shared version
- `develop`: integration branch (if the team chooses to use one)
- `feature/<short-description>`: individual tasks

Before committing, ensure `.env` and local secrets are not staged.

## Phase 1 completion checklist

- [ ] All team members can clone the repository.
- [ ] PostgreSQL starts successfully.
- [ ] Backend starts and `/health` returns `status: ok`.
- [ ] Swagger UI opens.
- [ ] Frontend starts and displays the starter page.
- [ ] Each member can run the project locally.
- [ ] Implemented JWT-Based Authentication, Secure Login, and Session Management

## Next phase

Phase 2 will add the agreed database model, SQLAlchemy models, Alembic migrations, Pydantic schemas, and the first CRUD APIs. Do not add business logic to this Phase 1 scaffold yet.

## Employee Management (Member 3)

- APIs: `/api/v1/employees` (Swagger, section Employees). Only `HR_ADMIN` can add, edit and deactivate.
- Tests: in `backend` run `pip install -r requirements-dev.txt` once, then `pytest`.

## Approval Management (Module 2, Member 3)

**Who decides a pending absence request** (agreed 09.12.2026)

| Requester | Decided by |
|---|---|
| Member of a team | the current lead of that team (after a lead change, the new lead gets the open requests) |
| A Team Lead | `HR_ADMIN` |
| No team, or the team has no active lead | `HR_ADMIN` |
| Yourself | nobody – you cannot decide your own request |

**API** (Swagger, section Approvals): `GET /api/v1/approvals/pending`, `GET /api/v1/approvals/{id}` (review with team
capacity and substitute options), `PATCH /api/v1/approvals/{id}/approve` (optional `comment`, `substituteEmployeeId`),
`PATCH /api/v1/approvals/{id}/reject` (`reason` required), `GET /api/v1/approvals/history`.
A second decision or a cancelled request → 409 `INVALID_STATUS`.

**Setup:** new table `absence_approvals` → in `backend` run `python -m alembic upgrade head` (Docker: rebuild the backend).

**Tests:** `pytest tests/test_approvals.py` (backend), `npm test` (frontend, `ApprovalPages.test.tsx`).

**In the app** (needs at least one absence type, e.g. created by HR Admin via `/api/v1/absence-types`)

| # | Login | Action | Expected result |
|---|---|---|---|
| 1 | `EMPLOYEE` (member of a team) | Absences → submit a request | Status PENDING |
| 2 | `TEAM_LEAD` of that team | **Approvals** | The request in "Pending (1)" |
| 3 | `TEAM_LEAD` | **Review** | Details, team capacity per day ("below minimum" if approving drops the team under its minimum), substitute list |
| 4 | `TEAM_LEAD` | **Reject** without a reason | "Please give a reason for the rejection." |
| 5 | `TEAM_LEAD` | **Approve** (optionally pick another substitute) | Back on Approvals: "… was approved.", request in Decision history |
| 6 | `EMPLOYEE` | Absences | Status APPROVED; it can no longer be edited or cancelled |
| 7 | another `TEAM_LEAD` / `EMPLOYEE` | open `/approvals/{id}` | 403 message / no Approvals tab |
| 8 | `TEAM_LEAD` | submit an own request; then log in as `HR_ADMIN` → Approvals | HR Admin sees and decides it |

The review page also shows the requester's **remaining entitlement** (before and after approval) and the result of the
submission checks. Approving or rejecting creates an **in-app notification** for the requester (menu: *Notifications*,
`GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`). It contains the status and the dates only,
never the absence type, comment or rejection reason.
