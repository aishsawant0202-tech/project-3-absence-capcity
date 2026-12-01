"""Business rules for teams (Member 2 – Team Management)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.errors import (
    ALREADY_TEAM_LEAD,
    FORBIDDEN,
    LEAD_NOT_ELIGIBLE,
    NOT_FOUND,
    TEAM_HAS_ACTIVE_MEMBERS,
    TEAM_HAS_NO_ACTIVE_LEAD,
    TEAM_LEAD_REASSIGN_FIRST,
    TEAM_NAME_TAKEN,
    ApiError,
)
from app.models import AccountStatus, Employee, EmployeeStatus, SystemRole, Team, TeamStatus, UserAccount
from app.schemas.team import TeamCreate, TeamUpdate


def _name_taken(db: Session, name: str, except_team_id: int | None = None) -> bool:
    """True if a team already uses this name (ignoring case and outer spaces).

    except_team_id: when editing, the team's own name does not count.
    """
    stmt = select(Team.id).where(func.lower(func.trim(Team.name)) == name.lower())
    if except_team_id is not None:
        stmt = stmt.where(Team.id != except_team_id)
    return db.execute(stmt).first() is not None


def create_team(db: Session, data: TeamCreate, creator_employee_id: int) -> Team:
    """Create a team. The creator becomes its lead and a member of it.

    Rules (team decision 19.11.2026):
    - team names are unique, ignoring upper/lower case and outer spaces -> 409 TEAM_NAME_TAKEN
    - one person leads at most one team -> 409 ALREADY_TEAM_LEAD
    - the lead is a member of their own team; one person = one team, so the
      creator is moved out of any team they were only a member of
    """
    creator = db.get(Employee, creator_employee_id)
    if creator is None or creator.status != EmployeeStatus.ACTIVE:
        raise ApiError(403, FORBIDDEN, "Your employee record is missing or inactive.")

    if _name_taken(db, data.name):
        raise ApiError(409, TEAM_NAME_TAKEN, "A team with this name already exists.")

    already_lead = db.execute(
        select(Team.id).where(Team.team_lead_employee_id == creator.id)
    ).first()
    if already_lead is not None:
        raise ApiError(409, ALREADY_TEAM_LEAD, "You already lead a team.")

    team = Team(
        name=data.name,
        description=data.description,
        min_required_fte=data.min_required_fte,
        team_lead_employee_id=creator.id,
        status=TeamStatus.ACTIVE,
    )
    db.add(team)
    db.flush()  # gives team.id without committing yet

    creator.team_id = team.id  # creator joins (or moves to) the new team

    db.commit()  # team + membership saved together, or not at all
    db.refresh(team)
    return team


def list_teams(db: Session) -> list[Team]:
    """All teams, active and inactive, sorted by name (A before b, ignoring case). [] if there are none."""
    stmt = select(Team).order_by(func.lower(Team.name), Team.id)
    return list(db.scalars(stmt))


def get_team(db: Session, team_id: int) -> Team:
    """The team with this id (active or inactive). 404 NOT_FOUND if there is none."""
    team = db.get(Team, team_id)
    if team is None:
        raise ApiError(404, NOT_FOUND, "Team not found.")
    return team


def list_members(db: Session, team: Team, caller: CurrentUser) -> tuple[list[Employee], bool]:
    """The team's employees, sorted by last name, and whether the caller may see full details.

    Access (API contract v2): HR Admin, or a member of this team (employee.team_id == team.id;
    the team lead is a member too). Anyone else -> 403 FORBIDDEN.
    Full details (email, FTE, status, ...) only for HR Admin and the lead of this team;
    other members see only id and name.
    Read-only: employee data is changed by Member 3's feature.
    """
    is_hr = caller.role == SystemRole.HR_ADMIN
    if not is_hr:
        me = db.get(Employee, caller.employee_id)
        if me is None or me.team_id != team.id:
            raise ApiError(403, FORBIDDEN, "Only members of this team and HR Admin can see its members.")

    stmt = (
        select(Employee)
        .where(Employee.team_id == team.id)
        .order_by(func.lower(Employee.last_name), func.lower(Employee.first_name), Employee.id)
    )
    full_details = is_hr or team.team_lead_employee_id == caller.employee_id
    return list(db.scalars(stmt)), full_details


def update_team(db: Session, team: Team, data: TeamUpdate) -> Team:
    """Change only the fields that were sent (name, description, minimum FTE).

    Status and team lead are not touched. Keeping the team's own name is fine;
    the name of another team -> 409 TEAM_NAME_TAKEN. updated_at is set by the database.
    """
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and _name_taken(db, changes["name"], except_team_id=team.id):
        raise ApiError(409, TEAM_NAME_TAKEN, "A team with this name already exists.")

    for field, value in changes.items():
        setattr(team, field, value)
    db.commit()
    db.refresh(team)
    return team


def set_status(db: Session, team: Team, new_status: TeamStatus) -> Team:
    """HR Admin closes (deactivates) or reopens (activates) a team (TM-08). Teams are never deleted.

    Deactivating = the last step of a merge or closure:
    - only when no active employee other than the lead is left -> else 409 TEAM_HAS_ACTIVE_MEMBERS
      (HR moves the members to their new teams first; inactive employees may stay, they are history)
    - the lead is released: the team has no lead any more and the lead's account role becomes
      EMPLOYEE. They stay a member of the closed team until HR moves them or makes them lead elsewhere.
    Activating needs an active lead -> 409 TEAM_HAS_NO_ACTIVE_LEAD (M1-03), so HR assigns a lead
    first (PATCH /teams/{id}/lead works on inactive teams).
    Setting the status the team already has changes nothing.
    Note for Member 3: assigning employees must reject an INACTIVE team.
    """
    if new_status == team.status:
        return team

    if new_status == TeamStatus.ACTIVE:
        lead = db.get(Employee, team.team_lead_employee_id) if team.team_lead_employee_id else None
        if lead is None or lead.status != EmployeeStatus.ACTIVE:
            raise ApiError(409, TEAM_HAS_NO_ACTIVE_LEAD,
                           "This team has no active team lead. Assign a team lead first.")
    else:
        stmt = select(func.count()).select_from(Employee).where(
            Employee.team_id == team.id, Employee.status == EmployeeStatus.ACTIVE
        )
        if team.team_lead_employee_id is not None:
            stmt = stmt.where(Employee.id != team.team_lead_employee_id)
        others = db.scalar(stmt)
        if others:
            people = "1 active member" if others == 1 else f"{others} active members"
            raise ApiError(409, TEAM_HAS_ACTIVE_MEMBERS,
                           f"This team still has {people} besides its lead. Move them to other teams first.")
        _release_lead(db, team)

    team.status = new_status
    db.commit()
    db.refresh(team)
    return team


# ===================== Team lead rules (M1-01, M1-02, M1-03 / M1-D01) =====================

def team_led_by(db: Session, employee_id: int) -> Team | None:
    """The team this employee leads (active or inactive), or None. One person leads at most one team."""
    return db.scalars(select(Team).where(Team.team_lead_employee_id == employee_id)).first()


def ensure_not_leading(db: Session, employee: Employee) -> None:
    """409 TEAM_LEAD_REASSIGN_FIRST if the employee still leads a team.

    Called by Member 3's employee service before moving an employee to another team (M1-02)
    or deactivating them (M1-D01, option A): HR Admin must assign a new lead first.
    """
    team = team_led_by(db, employee.id)
    if team is not None:
        raise ApiError(
            409,
            TEAM_LEAD_REASSIGN_FIRST,
            f'This employee leads team "{team.name}". Assign a new team lead first.',
        )


def _account_of(db: Session, employee_id: int) -> UserAccount | None:
    return db.scalars(select(UserAccount).where(UserAccount.employee_id == employee_id)).first()


def _release_lead(db: Session, team: Team) -> None:
    """The team's current lead (if any) stops being its lead: account role TEAM_LEAD -> EMPLOYEE.

    Their employee record (status, team membership) is not touched. Does not commit.
    """
    if team.team_lead_employee_id is None:
        return
    account = _account_of(db, team.team_lead_employee_id)
    if account is not None and account.system_role == SystemRole.TEAM_LEAD:
        account.system_role = SystemRole.EMPLOYEE
    team.team_lead_employee_id = None


def assign_lead(db: Session, team: Team, new_lead_id: int) -> Team:
    """HR Admin assigns a new lead to the team, replacing the current one (M1-01). One transaction:

    - new lead: moved into the team (even an inactive one), account role -> TEAM_LEAD
    - old lead: stays ACTIVE and a member of the team, account role -> EMPLOYEE
    Errors: 404 unknown employee; 409 LEAD_NOT_ELIGIBLE (inactive employee, no or inactive
    account, HR Admin account); 409 ALREADY_TEAM_LEAD (already leads this or another team).
    """
    new_lead = db.get(Employee, new_lead_id)
    if new_lead is None:
        raise ApiError(404, NOT_FOUND, "Employee not found.")
    if new_lead.status != EmployeeStatus.ACTIVE:
        raise ApiError(409, LEAD_NOT_ELIGIBLE, "Only an active employee can be team lead.")

    account = _account_of(db, new_lead.id)
    if account is None or account.status != AccountStatus.ACTIVE:
        raise ApiError(409, LEAD_NOT_ELIGIBLE, "This employee has no active user account, so they cannot log in as team lead.")
    if account.system_role == SystemRole.HR_ADMIN:
        raise ApiError(409, LEAD_NOT_ELIGIBLE, "An HR Admin cannot be team lead.")

    led_team = team_led_by(db, new_lead.id)
    if led_team is not None:
        where = "this team" if led_team.id == team.id else f'team "{led_team.name}"'
        raise ApiError(409, ALREADY_TEAM_LEAD, f"This employee already leads {where}.")

    _release_lead(db, team)               # old lead stays an active member of the team
    team.team_lead_employee_id = new_lead.id
    new_lead.team_id = team.id            # a lead is always a member of their team
    account.system_role = SystemRole.TEAM_LEAD

    db.commit()
    db.refresh(team)
    return team
