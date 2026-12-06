# API Contracts – Absence & Capacity

## 1. Overview

This document defines the REST API contracts for the Absence & Capacity application.

It establishes common endpoint URLs, HTTP methods, request structures, response structures, validation rules and error handling.

### 1.1 Technology Stack

- Backend: Python FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Database migrations: Alembic
- API format: REST with JSON

### 1.2 API Conventions

- Base URL: `/api`
- Request and response format: JSON
- Primary identifier: `id` (integer)
- Date format: `YYYY-MM-DD`
- Date-time format: ISO 8601
- Field names: `snake_case`
- HTTP status codes follow REST conventions.

### 1.3 Common HTTP Status Codes

| Status | Meaning |
|---|---|
| 200 | Request successful |
| 201 | Resource created |
| 204 | Request successful, no response body |
| 400 | Invalid request |
| 401 | Authentication required |
| 403 | Permission denied |
| 404 | Resource not found |
| 409 | Resource conflict |
| 422 | Validation error |
| 500 | Internal server error |

---

### 1.4 Conflict Error Codes (HTTP 409)

The following error codes identify business-rule conflicts that prevent an operation from being completed.

| Error Code | Description | Applicable Operation |
|---|---|---|
| `TEAM_NAME_TAKEN` | A team with the same name already exists (case-insensitive, ignoring leading/trailing whitespace). | Creating or updating a team |
| `ALREADY_TEAM_LEAD` | The proposed employee is already designated as the Team Lead of another team. | Assigning or changing a Team Lead |
| `LEAD_NOT_ELIGIBLE` | The proposed Team Lead is inactive, has no active user account, or has the `HR_ADMIN` role. | Assigning or changing a Team Lead |
| `TEAM_LEAD_REASSIGN_FIRST` | An employee who is currently a Team Lead must be reassigned before being moved to another team or deactivated. | Updating an employee's team assignment or deactivating an employee |
| `TEAM_HAS_NO_ACTIVE_LEAD` | A team cannot be reopened because it does not have an active, eligible Team Lead. | Reopening a team |
| `TEAM_HAS_ACTIVE_MEMBERS` | A team cannot be closed while active members other than its Team Lead remain assigned to it. | Closing a team |

All the above conflicts return HTTP `409 Conflict`.

The API response should include the corresponding error code and a descriptive message.

## 2. Team API Contracts

**Responsible implementation:** Member 2

### 2.1 Team Business Rules

1. Every team must have a unique name.
2. Team-name uniqueness is case-insensitive and ignores leading/trailing whitespace.
3. `min_required_fte` must be greater than or equal to zero.
4. New teams are created with `ACTIVE` status.
5. Teams are deactivated (closed) instead of permanently deleted.
6. A team can have at most one designated team lead.
7. A team lead must be an active employee assigned to that team.
8. A team lead must have an active user account.
9. An HR Admin cannot be designated as a team lead.
10. An employee cannot be the lead of multiple teams.
11. Team capacity is measured in FTE.
12. When a Team Lead creates a new team, the creating employee is automatically assigned as the team's lead and becomes a member of that team.
13. A Team Lead can create a team and edit their own team.
14. An HR Admin can change team leads, close or reopen teams, and move employees between teams.
15. A team can only be closed when its team lead is its last active member. Closing the team releases the team-lead assignment.
16. A team can only be reopened if it has an active, eligible team lead.

### 2.2 Team Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/teams` | Create a team |
| GET | `/api/teams` | Retrieve all teams |
| GET | `/api/teams/{team_id}` | Retrieve a team by ID |
| PUT | `/api/teams/{team_id}` | Update team details |
| PATCH | `/api/teams/{team_id}/status` | Close or reopen a team (HR Admin only) |
| PATCH | `/api/teams/{team_id}/lead` | Assign or change team lead (HR Admin only) |
| GET | `/api/teams/{team_id}/capacity` | Retrieve team capacity summary |

**Permission summary:**

- **Team Lead:** Create a team and edit their own team.
- **HR Admin:** Change team leads, close/reopen teams, and move employees between teams.
### 2.3 Create a Team

**Endpoint:** `POST /api/teams`

**Purpose:** Creates a new team in the system.

**Request Body:**

```json
{
  "name": "Development",
  "description": "Software development team",
  "min_required_fte": 5.0
}
```

**Field details:**

| Field | Type | Required | Description |
|---|---|---|---|
| name | string | Yes | Unique team name |
| description | string | No | Description of the team |
| min_required_fte | number | Yes | Minimum required team capacity in FTE |

**Successful Response: `201 Created`**

```json
{
  "id": 1,
  "team_ref": null,
  "name": "Development",
  "description": "Software development team",
  "min_required_fte": 5.0,
  "team_lead_employee_id": 3,
  "status": "ACTIVE"
}
```

**Validation Rules:**

1. `name` is mandatory and cannot be blank.
2. Leading and trailing whitespace must be removed from the name.
3. Team names must be unique, ignoring case.
4. `min_required_fte` must be greater than or equal to zero.
5. `description` is optional.
6. The system automatically generates the team ID.
7. The team status defaults to `ACTIVE`.
8. When a Team Lead creates a team, the creating employee is automatically assigned as its Team Lead and becomes a member of that team.

**Error Responses:**

| HTTP Status | Error Code | Condition |
|---|---|---|
| 400 Bad Request | — | Invalid request data |
| 401 Unauthorized | — | User is not authenticated |
| 403 Forbidden | — | User does not have permission to create a team |
| 409 Conflict | `TEAM_NAME_TAKEN` | A team with the same normalized name already exists |
| 422 Unprocessable Entity | — | Field validation failed |
| 500 Internal Server Error | — | Unexpected server error |





### 2.4 Retrieve All Teams

**Endpoint:** `GET /api/teams`

**Purpose:** Retrieves all teams from the system.

**Request Parameters:** None required.

**Successful Response: `200 OK`**

```json
[
  {
    "id": 1,
    "team_ref": null,
    "name": "Development",
    "description": "Software development team",
    "min_required_fte": 5.0,
    "team_lead_employee_id": 3,
    "status": "ACTIVE"
  },
  {
    "id": 2,
    "team_ref": null,
    "name": "Quality Assurance",
    "description": "Testing and quality team",
    "min_required_fte": 3.0,
    "team_lead_employee_id": null,
    "status": "ACTIVE"
  }
]
```

**Response Fields:**

| Field | Type | Description |
|---|---|---|
| id | integer | Unique team ID |
| name | string | Team name |
| description | string/null | Team description |
| min_required_fte | number | Minimum required FTE |
| team_lead_employee_id | integer/null | Assigned team lead employee ID |
| status | string | ACTIVE or INACTIVE |

**Business Rules:**

1. Return all teams, including active and inactive teams.
2. Return an empty array (`[]`) if no teams exist.
3. Do not include employee details in this response; use the dedicated employee endpoints when needed.

**Error Responses:**

| Status | Condition |
|---|---|
| 500 Internal Server Error | Unexpected server-side error |


### 2.5 Retrieve a Team by ID

**Endpoint:** `GET /api/teams/{team_id}`

**Purpose:** Retrieves the details of a specific team using its unique ID.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| team_id | integer | Yes | Unique ID of the team |

**Example Request:**

```http
GET /api/teams/1
```

**Successful Response: `200 OK`**

```json
{
  "id": 1,
  "team_ref": null,
  "name": "Development",
  "description": "Software development team",
  "min_required_fte": 5.0,
  "team_lead_employee_id": 3,
  "status": "ACTIVE"
}
```

**Error Responses:**

| Status | Condition | Example response |
|---|---|---|
| 404 Not Found | No team exists with the given ID | `{"detail": "Team not found."}` |
| 422 Unprocessable Entity | Invalid team ID format | FastAPI validation error |
| 500 Internal Server Error | Unexpected server-side error | Generic server error |

**Business Rules:**

1. The system must verify that the requested team exists.
2. Return only the requested team's details.
3. Inactive teams can also be retrieved.

### 2.6 Update a Team

**Endpoint:** `PUT /api/teams/{team_id}`

**Purpose:** Updates the details of an existing team.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| team_id | integer | Yes | Unique ID of the team to update |

**Request Body:**

```json
{
  "name": "Software Development",
  "description": "Application development team",
  "min_required_fte": 6.0
}
```

**Field Details:**

| Field | Type | Required | Description |
|---|---|---|---|
| name | string | Yes | Updated team name |
| description | string or null | Yes | Updated team description; use null to clear the existing description |
| min_required_fte | number | Yes | Updated minimum required FTE |

**Successful Response: `200 OK`**

```json
{
  "id": 1,
  "team_ref": null,
  "name": "Software Development",
  "description": "Application development team",
  "min_required_fte": 6.0,
  "team_lead_employee_id": 3,
  "status": "ACTIVE"
}
```

**Authorization:**

- A Team Lead can update only the team they lead.
- HR Admin permissions for editing team details must be confirmed before being specified.

**Validation Rules:**

1. The team must exist before updating.
2. The requesting Team Lead must be assigned to the requested team.
3. The team name cannot be blank.
4. Team names must remain unique, ignoring case and leading/trailing whitespace.
5. `min_required_fte` must be greater than or equal to zero.
6. The existing team status and assigned team lead must remain unchanged.
7. The system must automatically update the `updated_at` timestamp.

**Error Responses:**

| Status | Error Code | Condition |
|---|---|---|
| 403 Forbidden | — | The requesting Team Lead does not lead the requested team |
| 404 Not Found | — | Team does not exist |
| 409 Conflict | `TEAM_NAME_TAKEN` | Another team already uses the requested normalized name |
| 422 Unprocessable Entity | — | Invalid request data |
| 500 Internal Server Error | — | Unexpected server-side error |

### 2.7 Activate or Deactivate a Team

**Endpoint:** `PATCH /api/teams/{team_id}/status`

**Purpose:** Closes or reopens an existing team without permanently deleting it.

**Authorization:** HR Admin only.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| team_id | integer | Yes | Unique ID of the team |

**Request Body:**

```json
{
  "status": "INACTIVE"
}
```

Allowed values: `ACTIVE`, `INACTIVE`.

- `INACTIVE`: Closes the team.
- `ACTIVE`: Reopens the team.

**Successful Response: `200 OK`**

Example when closing a team:

```json
{
  "id": 1,
  "name": "Development",
  "team_lead_employee_id": null,
  "status": "INACTIVE"
}
```

Example when reopening a team:

```json
{
  "id": 1,
  "name": "Development",
  "team_lead_employee_id": 3,
  "status": "ACTIVE"
}
```

**Validation Rules:**

1. The team must exist.
2. Only `ACTIVE` and `INACTIVE` are accepted.
3. Only an HR Admin can change the team status.
4. A team can be closed only when its designated Team Lead is its last active member.
5. A team cannot be closed while other active team members remain.
6. When a team is closed, its Team Lead assignment is released.
7. A team can only be reopened if it has an active and eligible Team Lead.
8. Closing or reopening a team must not permanently delete the team or its associated records.
9. The system automatically updates the `updated_at` timestamp.

**Error Responses:**

| Status | Error Code | Condition |
|---|---|---|
| 403 Forbidden | — | The requesting user is not an HR Admin |
| 404 Not Found | `NOT_FOUND` | Team does not exist |
| 409 Conflict | `TEAM_HAS_ACTIVE_MEMBERS` | The team has active members other than its Team Lead, so it cannot be closed |
| 409 Conflict | `TEAM_HAS_NO_ACTIVE_LEAD` | The team cannot be reopened because it does not have an active, eligible Team Lead |
| 422 Unprocessable Entity | `VALIDATION_ERROR` | Invalid status value |
| 500 Internal Server Error | `INTERNAL_SERVER_ERROR` | Unexpected server-side error |

### 2.8 Assign or Change Team Lead

**Endpoint:** `PATCH /api/teams/{team_id}/lead`

**Purpose:** Assigns a Team Lead to a team or changes the existing Team Lead.

**Authorization:** HR Admin only.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| team_id | integer | Yes | Unique ID of the team |

**Request Body:**

```json
{
  "teamLeadEmployeeId": 7
}
```

The `teamLeadEmployeeId` field identifies the employee who should become the team's Team Lead.

**Successful Response: `200 OK`**

Example:

```json
{
  "id": 1,
  "name": "Development",
  "team_lead_employee_id": 7,
  "status": "ACTIVE"
}
```

**Validation Rules:**

1. The team must exist and be active.
2. The proposed Team Lead employee must exist and have `ACTIVE` status.
3. The proposed Team Lead must have an active user account.
4. An employee with the `HR_ADMIN` role cannot be designated as a Team Lead.
5. The proposed employee must belong to the same team.
6. An employee cannot be the Team Lead of multiple teams.
7. Only an HR Admin can assign or change a Team Lead.
8. The system automatically updates the `updated_at` timestamp.

**Error Responses:**

| Status | Error Code | Condition |
|---|---|---|
| 403 Forbidden | — | The requesting user is not an HR Admin |
| 404 Not Found | `NOT_FOUND` | Team or employee does not exist |
| 409 Conflict | `LEAD_NOT_ELIGIBLE` | Proposed Team Lead is inactive, has no active user account, or has the HR Admin role |
| 409 Conflict | `ALREADY_TEAM_LEAD` | Proposed employee is already the Team Lead of another team |
| 422 Unprocessable Entity | `VALIDATION_ERROR` | Invalid request data |
| 500 Internal Server Error | `INTERNAL_SERVER_ERROR` | Unexpected server-side error |

### 2.9 Retrieve Team Capacity Summary

**Endpoint:** `GET /api/teams/{team_id}/capacity`

**Purpose:** Retrieves the current capacity summary of a specific team, measured in Full-Time Equivalents (FTE).

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| team_id | integer | Yes | Unique ID of the team |

**Successful Response: `200 OK`**

```json
{
  "team_id": 1,
  "team_name": "Development",
  "min_required_fte": 5.0,
  "assigned_fte": 4.0,
  "capacity_gap_fte": -1.0,
  "active_employee_count": 5
}
```

**Response Fields:**

| Field | Type | Description |
|---|---|---|
| team_id | integer | Unique team ID |
| team_name | string | Team name |
| min_required_fte | number | Minimum required team capacity |
| assigned_fte | number | Total assigned FTE of eligible employees |
| capacity_gap_fte | number | Assigned FTE minus minimum required FTE |
| active_employee_count | integer | Number of eligible active employees |

**Calculation Rules:**

1. Capacity is measured in FTE, not simply employee headcount.
2. `assigned_fte` is calculated by summing the `working_time_share` of eligible active employees assigned to the team.
3. Employees with inactive status are excluded.
4. Employees whose contract end date is in the past are excluded.
5. `capacity_gap_fte` = `assigned_fte` - `min_required_fte`.
6. A negative capacity gap indicates a shortage; zero indicates sufficient capacity; a positive value indicates capacity above the minimum requirement.
7. If no eligible employees exist, `assigned_fte` and `active_employee_count` are both zero.
8. Employees whose `start_date` is in the future are excluded from the current capacity calculation.
9. An employee with an `end_date` equal to today is still counted; employees with an `end_date` before today are excluded.

**Scope Limitation:**

This is the initial capacity summary. It does not yet account for approved absences, training blocks or external experts. These can be incorporated in a later capacity calculation.

**Error Responses:**

| Status | Condition | Example response |
|---|---|---|
| 404 Not Found | Team does not exist | `{"detail": "Team not found."}` |
| 500 Internal Server Error | Unexpected server-side error | Generic server error |

---

## 3. Employee API Contracts

**Responsible implementation:** Member 3

### 3.1 Employee Business Rules

1. An employee may exist without being assigned to a team. In this case, `team_id` is `null`.
2. An employee can belong to only one team at a time.
3. An employee may be assigned only to an existing active team.
4. Employee email addresses must be unique.
5. `working_time_share` represents the employee's FTE share and must be greater than `0` and less than or equal to `1`.
6. `employment_type` must be `PERMANENT` or `CONTRACT`.
7. A permanent employee normally has `end_date` set to `null`.
8. A contract employee must have an `end_date`, and it cannot be earlier than `start_date`.
9. Deactivating an employee must not permanently delete the employee or associated records.
10. Employees whose contracts have expired remain in the system but are excluded from current capacity calculations.

### 3.2 Employee Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/employees` | Create a new employee |
| GET | `/api/employees` | Retrieve employees |
| GET | `/api/employees/{employee_id}` | Retrieve an employee by ID |
| PATCH | `/api/employees/{employee_id}` | Update employee details |
| PATCH | `/api/employees/{employee_id}/status` | Activate or deactivate an employee |
| GET | `/api/employees/{employee_id}/team` | Retrieve an employee's team information |

### 3.3 Create an Employee

**Endpoint:** `POST /api/employees`

**Purpose:** Creates a new employee. The employee may be created without a team assignment.

**Request Body:**

```json
{
  "employee_ref": null,
  "first_name": "Alex",
  "last_name": "Miller",
  "email": "alex.miller@example.com",
  "team_id": 1,
  "job_title": "Software Engineer",
  "employment_type": "PERMANENT",
  "working_time_share": 1.0,
  "start_date": "2026-11-01",
  "end_date": null
}
```

To create an employee without a team, set `"team_id": null`.

**Field Details:**

| Field | Type | Required | Description |
|---|---|---|---|
| employee_ref | string or null | No | Optional external/business reference |
| first_name | string | Yes | Employee's first name |
| last_name | string | Yes | Employee's last name |
| email | string | Yes | Unique employee email address |
| team_id | integer or null | No | Assigned team; null if not yet assigned |
| job_title | string or null | No | Employee's job title |
| employment_type | string | Yes | PERMANENT or CONTRACT |
| working_time_share | number | Yes | FTE share, greater than 0 and at most 1 |
| start_date | date | Yes | Employment start date |
| end_date | date or null | Conditional | Required for CONTRACT; normally null for PERMANENT |

**Successful Response: `201 Created`**

```json
{
  "id": 1,
  "employee_ref": null,
  "first_name": "Alex",
  "last_name": "Miller",
  "email": "alex.miller@example.com",
  "team_id": 1,
  "job_title": "Software Engineer",
  "employment_type": "PERMANENT",
  "working_time_share": 1.0,
  "start_date": "2026-11-01",
  "end_date": null,
  "status": "ACTIVE"
}
```

**Validation Rules:**

1. `first_name`, `last_name` and `email` are mandatory and cannot be blank.
2. The email address must be unique.
3. If `team_id` is provided, the team must exist and have `ACTIVE` status.
4. `employment_type` must be `PERMANENT` or `CONTRACT`.
5. `working_time_share` must be greater than `0` and less than or equal to `1`.
6. `start_date` is mandatory.
7. For `CONTRACT`, `end_date` is mandatory and must not be earlier than `start_date`.
8. For `PERMANENT`, `end_date` should be `null`.
9. The employee ID is generated by the system.
10. The employee status defaults to `ACTIVE`.

**Error Responses:**

| Status | Condition | Example response |
|---|---|---|
| 404 Not Found | Supplied team ID does not exist | `{"detail": "Team not found."}` |
| 409 Conflict | Email address or employee reference already exists | `{"detail": "An employee with this email already exists."}` |
| 422 Unprocessable Entity | Invalid employment type, FTE share or dates | FastAPI validation error |
| 500 Internal Server Error | Unexpected server-side error | Generic server error |

### 3.4 Retrieve All Employees

**Endpoint:** `GET /api/employees`

**Purpose:** Retrieves employees from the system.

**Optional Query Parameters:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| team_id | integer | No | Return employees assigned to the specified team |
| status | string | No | Filter by ACTIVE or INACTIVE |

**Example Request:**

```http
GET /api/employees?team_id=1&status=ACTIVE
```

**Successful Response: `200 OK`**

```json
[
  {
    "id": 1,
    "employee_ref": null,
    "first_name": "Alex",
    "last_name": "Miller",
    "email": "alex.miller@example.com",
    "team_id": 1,
    "job_title": "Software Engineer",
    "employment_type": "PERMANENT",
    "working_time_share": 1.0,
    "start_date": "2026-11-01",
    "end_date": null,
    "status": "ACTIVE"
  },
  {
    "id": 2,
    "employee_ref": null,
    "first_name": "Sam",
    "last_name": "Taylor",
    "email": "sam.taylor@example.com",
    "team_id": null,
    "job_title": "QA Engineer",
    "employment_type": "CONTRACT",
    "working_time_share": 0.5,
    "start_date": "2026-10-01",
    "end_date": "2027-03-31",
    "status": "ACTIVE"
  }
]
```

**Business Rules:**

1. Without query parameters, return all employees, including active and inactive employees.
2. Employees without a team assignment must also be included unless a `team_id` filter is supplied.
3. If no employees match the filters, return an empty array (`[]`).
4. The `status` filter accepts only `ACTIVE` or `INACTIVE`.

**Error Responses:**

| Status | Condition |
|---|---|
| 422 Unprocessable Entity | Invalid query parameter |
| 500 Internal Server Error | Unexpected server-side error |

### 3.5 Retrieve an Employee by ID

**Endpoint:** `GET /api/employees/{employee_id}`

**Purpose:** Retrieves the details of a specific employee using the employee ID.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| employee_id | integer | Yes | Unique employee ID |

**Example Request:**

```http
GET /api/employees/1
```

**Successful Response: `200 OK`**

```json
{
  "id": 1,
  "employee_ref": null,
  "first_name": "Alex",
  "last_name": "Miller",
  "email": "alex.miller@example.com",
  "team_id": 1,
  "job_title": "Software Engineer",
  "employment_type": "PERMANENT",
  "working_time_share": 1.0,
  "start_date": "2026-11-01",
  "end_date": null,
  "status": "ACTIVE"
}
```

**Error Responses:**

| Status | Condition | Example response |
|---|---|---|
| 404 Not Found | Employee does not exist | `{"detail": "Employee not found."}` |
| 422 Unprocessable Entity | Invalid employee ID format | FastAPI validation error |
| 500 Internal Server Error | Unexpected server-side error | Generic server error |

**Business Rules:**

1. The system must verify that the employee exists.
2. Inactive employees can also be retrieved.
3. The response includes `team_id`, which is `null` when the employee is not assigned to a team.


### 3.6 Update Employee Details

**Endpoint:** `PATCH /api/employees/{employee_id}`

**Purpose:** Updates an existing employee's details.

**Authorization:** As defined by the employee-management role permissions.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| employee_id | integer | Yes | Unique ID of the employee |

**Request Body:**

The request body contains the employee fields to be updated.

**Note:** Whether the endpoint accepts partial fields or requires all editable fields is pending confirmation from the implementation team.

**Validation Rules:**

1. The employee must exist.
2. Submitted field values must satisfy the employee validation rules.
3. If the employee is currently a Team Lead, changing their team assignment requires the Team Lead to be reassigned first.
4. An employee who is currently a Team Lead cannot be moved to another team until their Team Lead assignment has been reassigned.
5. The system automatically updates the `updated_at` timestamp.

**Error Responses:**

| Status | Error Code | Condition |
|---|---|---|
| 403 Forbidden | — | The requesting user is not authorized to update the employee |
| 404 Not Found | `NOT_FOUND` | Employee does not exist |
| 409 Conflict | `TEAM_LEAD_REASSIGN_FIRST` | Employee is currently a Team Lead and must be reassigned before being moved to another team |
| 422 Unprocessable Entity | `VALIDATION_ERROR` | Submitted employee data is invalid |
| 500 Internal Server Error | `INTERNAL_SERVER_ERROR` | Unexpected server-side error |


### 3.7 Activate or Deactivate an Employee

**Endpoint:** `PATCH /api/employees/{employee_id}/status`

**Purpose:** Changes an employee's status without permanently deleting their record.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| employee_id | integer | Yes | Unique ID of the employee |

**Request Body:**

```json
{
  "status": "INACTIVE"
}
```

Allowed values: `ACTIVE`, `INACTIVE`.

- `ACTIVE`: Activates the employee.
- `INACTIVE`: Deactivates the employee.

**Validation Rules:**

1. The employee must exist.
2. Only `ACTIVE` and `INACTIVE` are accepted.
3. An employee who is currently a Team Lead cannot be deactivated until their Team Lead assignment has been reassigned.
4. Deactivation must not permanently delete the employee or their associated records.
5. The system automatically updates the `updated_at` timestamp.

**Error Responses:**

| Status | Error Code | Condition |
|---|---|---|
| 403 Forbidden | — | The requesting user is not authorized to change employee status |
| 404 Not Found | `NOT_FOUND` | Employee does not exist |
| 409 Conflict | `TEAM_LEAD_REASSIGN_FIRST` | Employee is currently a Team Lead and must be reassigned before deactivation |
| 422 Unprocessable Entity | `VALIDATION_ERROR` | Invalid status value |
| 500 Internal Server Error | `INTERNAL_SERVER_ERROR` | Unexpected server-side error |



### 3.8 Retrieve an Employee's Team

**Endpoint:** `GET /api/employees/{employee_id}/team`

**Purpose:** Retrieves the team assigned to a specific employee.

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| employee_id | integer | Yes | Unique employee ID |

**Example Request:**

```http
GET /api/employees/1/team
```

**Successful Response when the employee has a team: `200 OK`**

```json
{
  "employee_id": 1,
  "team": {
    "id": 1,
    "team_ref": null,
    "name": "Development",
    "description": "Software development team",
    "status": "ACTIVE"
  }
}
```

**Successful Response when the employee has no team: `200 OK`**

```json
{
  "employee_id": 1,
  "team": null
}
```

**Business Rules:**

1. The employee must exist.
2. If the employee has a team assignment, return the assigned team's details.
3. If the employee is not assigned to a team, return `team: null`.
4. An inactive employee's existing team assignment can still be retrieved.

**Error Responses:**

| Status | Condition | Example response |
|---|---|---|
| 404 Not Found | Employee does not exist | `{"detail": "Employee not found."}` |
| 500 Internal Server Error | Unexpected server-side error | Generic server error |


## 4. Absence API Contracts

**Responsible implementation:** Member 1

### 4.1 Absence Business Rules

1. An employee must be active to submit an absence request.
2. Only active absence types can be selected.
3. An absence request is created with the `PENDING` status.
4. Absence types with `requiresSubstitute = true` require a substitute employee.
5. A substitute employee must be active and belong to the same team as the requesting employee.
6. An employee cannot select themselves as their substitute.
7. The end date must not be before the start date.
8. An employee cannot submit an absence request that overlaps an existing `PENDING` or `APPROVED` request.
9. Only the employee who owns a request can retrieve, update or cancel it.
10. Only `PENDING` requests can be updated or cancelled.
11. Cancellation is a soft cancellation. The record remains in the database with the `CANCELLED` status.
12. Absence requests are ordered by creation date, newest first.

### 4.2 Absence Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/absences/types` | Retrieve active absence types |
| POST | `/api/v1/absences` | Submit an absence request |
| GET | `/api/v1/absences` | Retrieve the authenticated employee's requests |
| GET | `/api/v1/absences/{absence_request_id}` | Retrieve one of the employee's requests |
| PATCH | `/api/v1/absences/{absence_request_id}` | Update a pending request |
| DELETE | `/api/v1/absences/{absence_request_id}` | Cancel a pending request |

All endpoints require authentication.

### 4.3 Retrieve Active Absence Types

**Endpoint:** `GET /api/v1/absences/types`

**Successful Response: `200 OK`**

Returns a list of active absence types.

```json
[
  {
    "id": 1,
    "code": "VACATION",
    "name": "Vacation",
    "description": null,
    "requiresSubstitute": true,
    "deductsEntitlement": true
  },
  {
    "id": 2,
    "code": "SICK_LEAVE",
    "name": "Sick Leave",
    "description": null,
    "requiresSubstitute": false,
    "deductsEntitlement": false
  }
]
```

**Business Rules:**

1. Only active absence types are returned.
2. Results are ordered by absence type name.
3. The endpoint requires an authenticated user.

### 4.4 Submit an Absence Request

**Endpoint:** `POST /api/v1/absences`

**Request Body:**

| Field | Type | Required | Description |
|---|---|---|---|
| absenceTypeId | integer | Yes | Selected absence type ID |
| substituteEmployeeId | integer or null | No | Substitute employee ID |
| startDate | date | Yes | First day of absence (`YYYY-MM-DD`) |
| endDate | date | Yes | Last day of absence (`YYYY-MM-DD`) |
| employeeComment | string or null | No | Optional comment, maximum 1000 characters |

**Example Request:**

```json
{
  "absenceTypeId": 1,
  "substituteEmployeeId": 3,
  "startDate": "2027-01-20",
  "endDate": "2027-01-22",
  "employeeComment": "Winter vacation"
}
```

**Successful Response: `201 Created`**

```json
{
  "id": 11,
  "employeeId": 5,
  "absenceTypeId": 1,
  "substituteEmployeeId": 3,
  "startDate": "2027-01-20",
  "endDate": "2027-01-22",
  "employeeComment": "Winter vacation",
  "status": "PENDING",
  "createdAt": "2026-12-06T10:00:00",
  "updatedAt": "2026-12-06T10:00:00"
}
```

**Business Rules:**

1. The employee ID is obtained from the authenticated user's account and must not be supplied in the request body.
2. The requesting employee must be active.
3. The selected absence type must exist and be active.
4. A substitute is mandatory when the absence type requires one.
5. A substitute must be active, belong to the same team and must not be the requesting employee.
6. The end date must not be before the start date.
7. The requested period must not overlap another pending or approved request belonging to the employee.
8. A successfully created request receives the `PENDING` status.

### 4.5 Retrieve My Absence Requests

**Endpoint:** `GET /api/v1/absences`

**Successful Response: `200 OK`**

Returns all absence requests belonging to the authenticated employee.

The response is an array of absence request objects using the structure defined in Section 4.4.

**Business Rules:**

1. Only the authenticated employee's requests are returned.
2. Requests are ordered by creation date in descending order.

### 4.6 Retrieve One Absence Request

**Endpoint:** `GET /api/v1/absences/{absence_request_id}`

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| absence_request_id | integer | Yes | Unique absence request ID |

**Successful Response: `200 OK`**

Returns the absence request object using the structure defined in Section 4.4.

**Business Rules:**

1. The request must belong to the authenticated employee.
2. A request belonging to another employee is not accessible through this endpoint.

### 4.7 Update a Pending Absence Request

**Endpoint:** `PATCH /api/v1/absences/{absence_request_id}`

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| absence_request_id | integer | Yes | Unique absence request ID |

**Request Body:**

All fields are optional. Only supplied fields are updated.

| Field | Type | Nullable | Description |
|---|---|---|---|
| absenceTypeId | integer | No | New absence type ID |
| substituteEmployeeId | integer | Yes | New substitute employee ID |
| startDate | date | No | Updated start date |
| endDate | date | No | Updated end date |
| employeeComment | string | Yes | Updated comment, maximum 1000 characters |

**Example Request:**

```json
{
  "startDate": "2027-01-21",
  "endDate": "2027-01-23",
  "substituteEmployeeId": 3
}
```

**Successful Response: `200 OK`**

Returns the updated absence request object using the structure defined in Section 4.4.

**Business Rules:**

1. The request must belong to the authenticated employee.
2. Only requests with `PENDING` status can be updated.
3. The selected absence type must exist and be active.
4. Substitute requirements and eligibility rules must be satisfied.
5. The final start date must not be after the final end date.
6. The updated period must not overlap another pending or approved request belonging to the employee.
7. The request being updated is excluded from the overlap check.
8. Fields not supplied in the request body retain their existing values.
9. `substituteEmployeeId` and `employeeComment` can explicitly be set to null.

### 4.8 Cancel a Pending Absence Request

**Endpoint:** `DELETE /api/v1/absences/{absence_request_id}`

**Path Parameter:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| absence_request_id | integer | Yes | Unique absence request ID |

**Successful Response: `200 OK`**

Returns the updated absence request object with:

```json
{
  "status": "CANCELLED"
}
```

**Business Rules:**

1. The request must belong to the authenticated employee.
2. Only requests with `PENDING` status can be cancelled.
3. Cancellation does not physically delete the database record.
4. The request status is changed to `CANCELLED`.

### 4.9 Absence API Error Responses

All errors follow the common API error structure:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Descriptive error message.",
    "details": {}
  }
}
```

| HTTP Status | Error Code | Condition |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Invalid absence type, substitute, date range or request status |
| 401 | `UNAUTHENTICATED` | Missing or invalid authentication |
| 404 | `NOT_FOUND` | Absence request not found or does not belong to the authenticated employee |
| 409 | `VALIDATION_ERROR` | Requested period overlaps an existing pending or approved request |

For request body validation errors, the `details` object may contain a `fields` array identifying invalid fields.

