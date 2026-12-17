# Module 1 and Module 2: review report, missing implementation and open gaps

| | |
|---|---|
| Review date | 17 December 2026 |
| Reviewed commit | `3a69973` (`origin/master` at `8f157ec`, plus the Group 2 receiver) |
| Checked against | Employee & Team Management – Work Division; Absence Management – Work Division v1.1 |
| Changes to code | None. This branch only adds this report. |
| Prepared with | AI support (Claude Code) |

## 1. Summary

The core flows exist in the backend: teams, employees, login, absence requests, entitlements, blackout periods, approvals and capacity calculation. **Module 2 is not yet complete**: it fails its own Definition of Done on capacity screens, cancellation of approved absences, notifications, and passing tests. Module 1 is missing the account management screen.

Fix these first:

1. **A database dump with password hashes is committed to the repository** (S-01).
2. **The backend cannot start with Docker Compose** (B-01).
3. **7 backend tests fail** on `master` (B-02).
4. **Module 2 capacity, calendar, cover planning and export have no screens** (M2-01).

## 2. Method and limits

| Check | Result |
|---|---|
| Backend tests (`pytest`, SQLite) | 308 passed, **7 failed** |
| Frontend tests (`vitest`) | 61 passed. They cover only team and approval pages. |
| Frontend production build | Passed |
| Behaviour probes against the API (in-memory SQLite) | Used to confirm findings marked **Run** |
| Migrations on the local PostgreSQL | At head. `alembic check` reports one difference, on the team-name index; it looks like expression formatting only. |
| Migrations on a clean database | **Not verified**: the database user may not create databases. SQL generation for the whole chain works. |

Not done: browser click-through of the user journeys, Docker run (not available in the review shell), dependency audit, concurrency tests, penetration test. Findings marked **Code** come from reading the source.

## 3. Findings

### Security and privacy

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| S-01 | **Critical** | `absence_capacity_backup_2026-12-15.dump` is tracked in git and present on `origin/master`. It holds 6 employee records, 4 user accounts with password hashes and 10 absence requests. Added in `8f157ec`. Breaks "no secrets or real credentials are committed". | Run |
| S-02 | High | `GET /api/v1/employees` and `GET /api/v1/employees/{id}` return email, working-time share and contract dates of everyone to any logged-in employee. The team member endpoint deliberately hides these from ordinary members. | Run |
| S-03 | Medium | The only HR Admin can demote their own account, leaving nobody able to administer the system. | Run |

**S-01 action:** remove the file, add `*.dump` to `.gitignore`, and change the passwords of the accounts in it. Deleting the file does not remove it from history; rewriting history needs agreement from the whole team. Check whether the GitHub repository is public.

### Bugs

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| B-01 | **High** | `docker-compose.yml` does not pass `JWT_SECRET_KEY` to the backend, and `.env` is excluded from the image. `app/security.py` raises at start-up without it, so the container cannot run. | Code |
| B-02 | **High** | 7 tests in `tests/test_approvals.py` fail with `NO_ENTITLEMENT`. Approval now re-checks entitlement, but the test fixtures create none. The approval path is therefore largely untested. | Run |
| B-03 | Medium | The approval review subtracts the requester's FTE even when the absence type does not affect capacity. With 3.00 available, it shows 2.00 "if approved". This can mislead a Team Lead. (`approval_service._capacity_context`) | Run |
| B-04 | Medium | The capacity forecast lists such absences with `fteImpact: 1.00` while the daily `absentFte` is 0. A consumer (Module 3) gets contradictory figures. | Run |
| B-05 | Medium | A substitute who is already on approved absence is accepted at submission. It is only rejected later, at approval. | Run |
| B-06 | Medium | Two simultaneous submissions can both pass the overlap check: there is no lock or database constraint. | Code |
| B-07 | Low | Absence requests dated in the past are accepted. Confirm whether this is intended (for example for sick leave). | Run |

## 4. Module 1: status

| Feature | Backend | Frontend | Notes |
|---|---|---|---|
| Team management | Done | Done | Create, list, search, details, edit, status, members, lead change. |
| Employee management | Done | Done | See S-02. |
| Login and password | Partly | Partly | No logout endpoint (the browser only drops the token). No way to change password voluntarily: `/change-password` redirects to Teams; it appears only when a change is forced. |
| User accounts | Done | **Missing** | No account management page: accounts cannot be listed, created, deactivated or re-assigned a role in the app. |

Progress on the earlier gap list:

| Earlier ID | Item | Status now |
|---|---|---|
| M1-01 | Team Lead reassignment | Done |
| M1-02 | Block transfer of a Team Lead | Done |
| M1-03 | Active team needs an active lead | Done |
| M1-D01 | Deactivating a Team Lead | Done (replace the lead first) |
| M1-04 | Sync employee and account status | **Open**: the account stays `ACTIVE`. Login is still blocked. |
| M1-05 | Account lifecycle | **Open** in the frontend |
| M1-06 | Forced password change | Done |

Deviations from the work division (confirm they were agreed, then update the documents):

- Teams are created by a Team Lead and closed by HR Admin, not managed fully by HR Admin.
- Authentication paths are `/api/auth/...`, not `/api/v1/auth/...`.
- Account status and role use one `PATCH /accounts/{id}`, not separate `/status` and `/role`.

## 5. Module 2: status

| Area (owner) | Backend | Frontend | Missing |
|---|---|---|---|
| Absence requests (Member 1) | Mostly done | Done | Cancelling an approved absence; entitlement balance for the employee. |
| Entitlements (Member 2) | Done | HR screens done | Employee's own balance view (API exists). |
| Approvals (Member 3) | Partly | Partly | Remaining entitlement in the review; real notifications. |
| Capacity (Member 4) | Mostly done | **Missing** | All screens. |

### Missing implementation

| ID | Priority | Missing item | Owner |
|---|---|---|---|
| M2-01 | **High** | Screens for capacity overview, team absence calendar, cover planning and calendar export. The frontend calls none of these APIs. | Member 4 |
| M2-02 | **High** | Cancel or amend an **approved** absence. The API refuses it, so capacity and balance are never restored. `revert_approved_absence()` exists but nothing calls it. | Members 1 and 3 |
| M2-03 | High | Remaining entitlement and validation result on the approval review. The page still says it will come "once Entitlement Management is available", which it now is. A Team Lead also gets 403 on a member's entitlement. | Members 2 and 3 |
| M2-04 | Medium | Approval and rejection notifications. There is only a log call, and no logging is configured to show it. The employee sees the result only by opening the absences page. | Member 3 |
| M2-05 | Medium | Employee view of their own entitlement balance. | Members 1 and 2 |
| M2-06 | Medium | Critical periods: daily figures include a capacity gap, but nothing lists or highlights critical periods. | Member 4 |
| M2-07 | Medium | Documentation of the Module 3 handover (`GET /api/v1/integrations/employee-capacity/teams/{id}`), including how cancellations reach the consumer. | Member 4 |
| M2-08 | Low | Half-day absences: not supported. Needs a team decision. | All |

### Endpoint deviations

| Work division | Implemented |
|---|---|
| `GET /absences/my` | `GET /absences` |
| `PUT /absences/{id}` | `PATCH /absences/{id}` |
| `PATCH /absences/{id}/cancel` | `DELETE /absences/{id}` (keeps the record) |
| `GET /entitlements/{employeeId}` | `GET /entitlements/employee/{employeeId}` |
| `/capacity/teams/{id}`, `/absences`, `/overview` | `/teams/{id}/capacity`, `/teams/{id}/absences`, `/integrations/employee-capacity/teams/{id}` |

### Definition of Done

| Criterion | Status |
|---|---|
| Submit, validate and view own requests; no access to others' | Met |
| Modify and cancel by status rules | Partly (pending only) |
| Entitlement allocation, carry-over, corrections, audit, blackouts | Met in backend and HR screens |
| Special leave | Met |
| Team Lead decides own team only, with history | Met in code; tests failing (B-02) |
| Entitlement and capacity shown before deciding | Partly (capacity only, see B-03) |
| Notifications | Not met |
| Capacity reflects approved absences only | Met in the daily calculation |
| Capacity updates after cancellation | Not met (M2-02) |
| Calendar and cover planning usable by Team Leads | Not met (no screens) |
| Export and colleague view reveal no reason or type | Met. Colleagues see names and "ABSENT". The export says only "Absent", so a Team Lead cannot tell who is away from it. |
| Feature tests pass | Not met |
| Another teammate can follow setup | At risk with Docker (B-01) |

## 6. Work outside Module 2: Group 2 receiver

`PATCH /api/v1/integrations/employees/{personId}` belongs to Module 3 and is not merged into `master`. It was written with the same AI tool as this report, so a teammate should review it independently.

- It stores whatever Group 2 sends, without checking field names, types or size. No employee is created.
- Group 2's specification v0.3 describes an HTTPS `POST` event, while their message asks for `PATCH`. **Unresolved.** If they send `POST`, the calls will fail.
- Their event has no name, email, team or working-time share, which an employee record needs.
- A temporary tunnel exposes the **whole** local backend, including `/docs` and login. Stop it when not testing, and do not use it while test accounts have known default passwords.

## 7. Open decisions

1. May approved absences be cancelled or changed, and does that need Team Lead approval?
2. Should pending requests reserve entitlement? (Code says no.)
3. Which notification channel: in-app, email or both?
4. Who may see the employee directory, and which fields?
5. What counts as a critical period?
6. Are past-dated requests and half days allowed?
7. Should deactivating an employee deactivate the account?
8. Group 2: `POST` or `PATCH`, and which fields will they send?

## 8. Suggested order

1. S-01: remove the dump and change passwords.
2. B-01 and B-02, then add automatic test runs on pull requests (the repository has none).
3. M2-02 and M2-03.
4. M2-01, starting with the capacity overview and calendar.
5. S-02, S-03, B-03 to B-05.
6. Module 1 account management page.
7. Notifications, documentation and the end-to-end user journeys.
