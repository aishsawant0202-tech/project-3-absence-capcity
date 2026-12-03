# Database Design â€“ Absence & Capacity Management

**Project:** Absence & Capacity Management
**Modules:** Module 1 â€“ Employee & Team Management; Module 2 â€“ Absence Management
**Database:** PostgreSQL 16
**ORM:** SQLAlchemy
**Migration Tool:** Alembic

## 1. Overview

This document describes the implemented database structure of the Absence & Capacity Management application.

The database uses PostgreSQL, with SQLAlchemy ORM models and Alembic migrations for schema versioning.

The current database contains five main tables:

| Table | Purpose | Module |
|---|---|---|
| `teams` | Stores team information and minimum FTE requirements | Module 1 |
| `employees` | Stores employee and employment information | Module 1 |
| `user_accounts` | Stores login credentials and authorization roles | Module 1 |
| `absence_types` | Stores configurable absence categories | Module 2 |
| `absence_requests` | Stores employee absence requests and their lifecycle status | Module 2 |

## 2. TEAM Table (`teams`)

Stores organizational team information.

| Field | Data type | Constraints | Description |
|---|---|---|---|
| id | Integer | Primary Key | Internal team ID |
| team_ref | String(50) | Unique, nullable | External team reference |
| name | String(100) | Not Null | Team name |
| description | Text | Nullable | Team description |
| min_required_fte | Numeric(5,2) | Not Null, Default 0.00 | Minimum required team capacity |
| team_lead_employee_id | Integer | Foreign Key, Unique, Nullable | Employee designated as team lead |
| status | Enum | ACTIVE / INACTIVE | Team status |
| created_at | DateTime with timezone | Not Null | Creation timestamp |
| updated_at | DateTime with timezone | Not Null | Last update timestamp |

**Database constraints and indexes:**
- `id` is the primary key.
- `team_ref` is unique when provided.
- `team_lead_employee_id` references `employees.id`.
- Deleting the referenced employee sets the team lead reference to NULL.
- `team_lead_employee_id` is unique, so an employee cannot be designated lead of multiple teams.
- `min_required_fte` must be greater than or equal to zero.
- Team names are unique after trimming whitespace and converting to lowercase, using the `uq_teams_name_normalized` unique index.

## 3. EMPLOYEE Table (`employees`)

Stores employee information, team assignment and employment details.

| Field | Data type | Constraints | Description |
|---|---|---|---|
| id | Integer | Primary Key | Internal employee ID |
| employee_ref | String(50) | Unique, nullable | External employee reference |
| first_name | String(100) | Not Null | Employee first name |
| last_name | String(100) | Not Null | Employee last name |
| email | String(255) | Unique, Not Null | Employee email address |
| team_id | Integer | Foreign Key, Nullable | Assigned team |
| job_title | String(100) | Nullable | Employee job title |
| employment_type | Enum | PERMANENT / CONTRACT | Employment type |
| working_time_share | Numeric(5,2) | Not Null, Default 1.00 | Employee FTE share |
| start_date | Date | Not Null | Employment start date |
| end_date | Date | Nullable | Employment end date |
| status | Enum | ACTIVE / INACTIVE | Employee status |
| created_at | DateTime with timezone | Not Null | Creation timestamp |
| updated_at | DateTime with timezone | Not Null | Last update timestamp |

**Database constraints:**
- `id` is the primary key.
- Employee email addresses must be unique.
- External employee references are unique when provided.
- `team_id` references `teams.id`.
- Deleting a referenced team sets the employee's team assignment to NULL.
- `working_time_share` must be greater than zero and at most one.
- `end_date` must not be earlier than `start_date`.
- Permanent employees must have a NULL `end_date`.
- Contract employees must have a non-NULL `end_date`.

### 3.1 Employee Business Rules

1. Permanent employees do not have a contract end date.
2. Contract employees must have a contract end date.
3. Employment end date cannot be earlier than employment start date.
4. Working time share must be greater than zero and at most 1.00.
5. Inactive employees should not contribute to available capacity.
6. Employees with expired contracts should not contribute to future capacity calculations.
7. Employee records should be retained for historical reporting.
8. An employee can be assigned to a team or remain temporarily unassigned.

## 4. USER_ACCOUNT Table (`user_accounts`)

Stores authentication information and system roles.

| Field | Data type | Constraints | Description |
|---|---|---|---|
| id | Integer | Primary Key | Internal account ID |
| employee_id | Integer | Foreign Key, Unique, Not Null | Linked employee |
| username | String(100) | Unique, Not Null | Login username |
| password_hash | String(255) | Not Null | Hashed password |
| system_role | Enum | EMPLOYEE / TEAM_LEAD / HR_ADMIN | Authorization role |
| status | Enum | ACTIVE / INACTIVE / LOCKED | Account status |
| must_change_password | Boolean | Not Null, Default False | Password change requirement |
| last_login_at | DateTime with timezone | Nullable | Last successful login |
| created_at | DateTime with timezone | Not Null | Creation timestamp |
| updated_at | DateTime with timezone | Not Null | Last update timestamp |

**Database constraints:**
- `id` is the primary key.
- `employee_id` references `employees.id`.
- Each employee can have at most one user account.
- Deleting the referenced employee deletes the associated user account.
- Username must be unique.
- Passwords are stored as hashes, not plaintext.

### 4.1 Authorization Roles

| Role | Responsibility |
|---|---|
| EMPLOYEE | Access own employee and absence-related information |
| TEAM_LEAD | Manage permitted team-related operations and approval workflows |
| HR_ADMIN | Perform administrative employee, team and HR operations |

Account status controls whether an account is active, inactive or locked.

## 5. ABSENCE_TYPE Table (`absence_types`)

Stores the absence categories available to employees.

| Field | Data type | Constraints | Description |
|---|---|---|---|
| id | Integer | Primary Key | Internal absence type ID |
| code | String(50) | Unique, Not Null | Absence type code |
| name | String(100) | Not Null | Absence type name |
| description | Text | Nullable | Description of the absence type |
| requires_substitute | Boolean | Not Null, Default False | Indicates whether a substitute is required |
| deducts_entitlement | Boolean | Not Null, Default True | Indicates whether the absence deducts entitlement |
| is_active | Boolean | Not Null, Default True | Indicates whether the absence type is available |
| created_at | DateTime with timezone | Not Null | Creation timestamp |
| updated_at | DateTime with timezone | Not Null | Last update timestamp |

**Database constraints:**
- `id` is the primary key.
- `code` must be unique.
- Required fields cannot be NULL.
- Configuration flags are stored as Boolean values.

The absence type configuration supports the entitlement and substitute rules implemented by the corresponding Module 2 components.

## 6. ABSENCE_REQUEST Table (`absence_requests`)

Stores employee absence requests and their lifecycle information.

| Field | Data type | Constraints | Description |
|---|---|---|---|
| id | Integer | Primary Key | Internal absence request ID |
| employee_id | Integer | Foreign Key, Not Null | Employee submitting the request |
| absence_type_id | Integer | Foreign Key, Not Null | Selected absence type |
| substitute_employee_id | Integer | Foreign Key, Nullable | Proposed substitute employee |
| start_date | Date | Not Null | Absence start date |
| end_date | Date | Not Null | Absence end date |
| employee_comment | Text | Nullable | Optional employee comment |
| status | Enum | PENDING / APPROVED / REJECTED / CANCELLED | Request status |
| created_at | DateTime with timezone | Not Null | Request creation timestamp |
| updated_at | DateTime with timezone | Not Null | Last update timestamp |

**Database constraints:**
- `id` is the primary key.
- `employee_id` references `employees.id`.
- `absence_type_id` references `absence_types.id`.
- `substitute_employee_id` references `employees.id`.
- The three foreign keys use `ON DELETE RESTRICT`.
- `end_date` must not be earlier than `start_date`.
- Request status is stored using the `absence_request_status` enum.

### 6.1 Absence Request Lifecycle

The request status supports the following states:

| Status | Meaning |
|---|---|
| PENDING | Request submitted and awaiting a decision |
| APPROVED | Request approved |
| REJECTED | Request rejected |
| CANCELLED | Request cancelled |

New requests are created with the PENDING status.

The current employee request API supports creation, retrieval, updating and cancellation of pending requests. Approval and rejection operations belong to the approval component.

## 7. Entity Relationships

The database uses the following foreign-key relationships:

1. One team can have multiple employees.
2. An employee can belong to zero or one team.
3. A team can reference at most one designated team lead.
4. An employee can be designated team lead of at most one team.
5. An employee can have zero or one user account.
6. One employee can submit multiple absence requests.
7. One absence type can be associated with multiple absence requests.
8. An employee can be referenced as a substitute in multiple absence requests.

### 7.1 Relationship Overview

| Parent table | Child table | Relationship |
|---|---|---|
| teams | employees | One-to-many |
| employees | user_accounts | One-to-zero-or-one |
| employees | absence_requests | One-to-many (request owner) |
| absence_types | absence_requests | One-to-many |
| employees | absence_requests | One-to-many (substitute reference) |
| employees | teams | One-to-many in the team-lead reference |

**Note:** The team-lead and employee-team consistency rules require application-level validation. The foreign keys and unique constraints alone do not guarantee that a designated team lead belongs to the corresponding team.

## 8. FTE-Based Capacity Rules

Capacity is measured using Full-Time Equivalent (FTE).

Examples:

| Working time share | FTE |
|---|---:|
| Full-time | 1.00 |
| 80% employment | 0.80 |
| Half-time | 0.50 |
| 25% employment | 0.25 |

The `working_time_share` field represents the employee's contractual FTE share.

The `min_required_fte` field represents the minimum FTE requirement of a team.

Available capacity is calculated using eligible employee FTE values and adjusted for approved absences and other applicable capacity deductions.

The actual date-based capacity calculation belongs to the capacity management component.

## 9. Enumerated Values

| Enum | Allowed values |
|---|---|
| team_status | ACTIVE, INACTIVE |
| employment_type | PERMANENT, CONTRACT |
| employee_status | ACTIVE, INACTIVE |
| system_role | EMPLOYEE, TEAM_LEAD, HR_ADMIN |
| account_status | ACTIVE, INACTIVE, LOCKED |
| absence_request_status | PENDING, APPROVED, REJECTED, CANCELLED |

## 10. Database Integrity and Constraints

The database enforces the following integrity rules:

- Primary keys on all five tables.
- Foreign-key relationships between related entities.
- Unique employee email addresses.
- Unique usernames.
- Unique employee-account associations.
- Unique external references when provided.
- Unique absence type codes.
- Unique team lead assignments.
- Normalized unique team names.
- Non-negative team minimum required FTE.
- Valid employee working-time share.
- Valid employment date ranges.
- Employment-type-specific end-date requirements.
- Valid absence request date ranges.
- Referential integrity for absence requests and their related records.

Business rules that cannot be represented directly by database constraints must also be validated by the application services.

## 11. Database Migrations

Alembic is used to manage database schema changes.

The implemented migration history includes:

| Revision | Description |
|---|---|
| `e8ef23c8351e` | Module 1 database schema baseline |
| `5ea545e8f61e` | Addition of absence types and absence requests |

Migrations are applied using:

```powershell
python -m alembic upgrade head
```

The current migration revision can be checked using:

```powershell
python -m alembic current
```

## 12. Implementation Status

### Module 1 â€“ Employee & Team Management

- Team database model implemented.
- Employee database model implemented.
- User account database model implemented.
- Database constraints and indexes implemented.
- Alembic migration applied.
- PostgreSQL database integration completed.

### Module 2 â€“ Absence Management

- Absence type database model implemented.
- Absence request database model implemented.
- Absence request status enum implemented.
- Foreign keys and date validation constraint implemented.
- Alembic migration generated and applied.
- Basic API workflow and employee-level data isolation tested.

### Remaining Module 2 Database Work

The database schema may be extended as entitlement, approval and capacity components are integrated. Additional tables and relationships should be documented when they are implemented and agreed by the team.

---

**Document status:** Updated to reflect the implemented database schema as of 3 December 2026.

**Important:** This document describes the current implementation. Proposed future features and integrations should be identified separately from implemented functionality.
