/** TM-03 Team details: team data, team lead, members. TM-04: Edit for the team's lead.
 *  TM-06 (M1-01): HR Admin changes the team lead. TM-08: HR Admin deactivates / activates the team. */
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ApiError, DemoUser } from "../api/client";
import { Employee, fullName, listEmployees } from "../api/employees";
import { Team, TeamMember, assignTeamLead, getTeam, listTeamMembers, setTeamStatus } from "../api/teams";

interface Props {
  user: DemoUser; // who is looking: decides which actions are shown
}

type Members =
  | { kind: "list"; items: TeamMember[] }
  | { kind: "forbidden"; message: string }; // 403: not a member of this team and not HR Admin

export default function TeamDetailsPage({ user }: Props) {
  const teamId = Number(useParams().teamId);
  const [team, setTeam] = useState<Team | null>(null);
  const [members, setMembers] = useState<Members | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");
  // Success message: from the edit page (via navigation state) or after a status change
  const [message, setMessage] = useState<string>((useLocation().state as { message?: string } | null)?.message ?? "");
  const [actionError, setActionError] = useState("");
  const [changingStatus, setChangingStatus] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    setNotFound(false);
    if (!Number.isInteger(teamId) || teamId <= 0) {
      setNotFound(true); // e.g. /teams/abc
      setLoading(false);
      return;
    }
    try {
      // Both requests at the same time. Members may fail with 403; that must not hide the team.
      const [teamResult, membersResult] = await Promise.allSettled([getTeam(teamId), listTeamMembers(teamId)]);
      if (teamResult.status === "rejected") throw teamResult.reason;
      setTeam(teamResult.value);

      if (membersResult.status === "fulfilled") {
        setMembers({ kind: "list", items: membersResult.value });
      } else if (membersResult.reason instanceof ApiError && membersResult.reason.code === "FORBIDDEN") {
        setMembers({ kind: "forbidden", message: membersResult.reason.message });
      } else {
        throw membersResult.reason;
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "NOT_FOUND") setNotFound(true);
      else setError(err instanceof ApiError ? err.message : "Could not load the team.");
    } finally {
      setLoading(false);
    }
  }, [teamId]);

  useEffect(() => {
    load();
  }, [load]);

  const back = <Link to="/teams" className="back">← Back to teams</Link>;

  if (loading) return <section>{back}<p className="hint" role="status">Loading team…</p></section>;
  if (notFound) {
    return (
      <section>
        {back}
        <h2>Team not found</h2>
        <p className="empty">There is no team with this id. It may have been typed wrong.</p>
      </section>
    );
  }
  if (error || !team) {
    return (
      <section>
        {back}
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      </section>
    );
  }

  // The lead's name comes from the members list; without access to it, show the id
  const leadName = members?.kind === "list" ? members.items.find((m) => m.id === team.teamLeadEmployeeId)?.name : undefined;
  const lead = team.teamLeadEmployeeId == null ? "No team lead" : leadName ?? `Employee #${team.teamLeadEmployeeId}`;

  // Only the lead of this team may edit (team decision 19.11); the backend checks again (403)
  const isLeadOfThisTeam = user.role === "TEAM_LEAD" && user.employeeId === team.teamLeadEmployeeId;
  // Only HR Admin changes the lead (M1-01) and closes / reopens the team (TM-08); the backend checks again (403)
  const isHr = user.role === "HR_ADMIN";

  function leadChanged(saved: Team, newLeadName: string) {
    setTeam(saved);
    setActionError("");
    setMessage(`${newLeadName} is now the lead of team “${saved.name}”.`);
    load(); // members list: new lead moved in, lead badge moves
  }

  async function toggleStatus(current: Team) {
    const next = current.status === "ACTIVE" ? "INACTIVE" : "ACTIVE";
    const releases = current.teamLeadEmployeeId != null ? `\n${lead} will no longer be team lead and stays in this team until you move them.` : "";
    if (next === "INACTIVE" && !window.confirm(
      `Deactivate team “${current.name}”?\nMove all other active members to their new teams first.` +
      `${releases}\nNo new employees can be assigned to it.`)) {
      return;
    }
    setChangingStatus(true);
    setMessage("");
    setActionError("");
    try {
      const saved = await setTeamStatus(current.id, next);
      setTeam(saved); // badge and button text update at once
      setMessage(`Team “${saved.name}” is now ${saved.status === "ACTIVE" ? "active" : "inactive"}.`);
      if (next === "INACTIVE") load(); // lead released: lead line and badge change
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not change the status.");
    } finally {
      setChangingStatus(false);
    }
  }

  return (
    <section className="team-details-page">
      {back}
      <div className="page-head">
        <h2>{team.name}</h2>
        {(isLeadOfThisTeam || isHr) && (
          <div className="actions">
            {isLeadOfThisTeam && <Link to={`/teams/${team.id}/edit`} className="button">Edit</Link>}
            {isHr && (
              <button onClick={() => toggleStatus(team)} disabled={changingStatus}>
                {changingStatus ? "Saving…" : team.status === "ACTIVE" ? "Deactivate" : "Activate"}
              </button>
            )}
          </div>
        )}
      </div>
      {message && <p className="success" role="status">{message}</p>}
      {actionError && <p className="form-error" role="alert">{actionError}</p>}

      <dl className="team-card">
        <dt>Status</dt>
        <dd><span className={`badge ${team.status === "ACTIVE" ? "" : "badge-inactive"}`}>{team.status}</span></dd>
        <dt>Description</dt><dd>{team.description || "—"}</dd>
        <dt>Minimum capacity</dt><dd>{team.minRequiredFte} FTE</dd>
        <dt>Team lead</dt><dd>{lead}</dd>
      </dl>

      {isHr && (
        <ChangeLeadPanel team={team} currentLeadName={team.teamLeadEmployeeId == null ? null : lead} onChanged={leadChanged} />
      )}

      <h3>Members</h3>
      {members?.kind === "forbidden" ? (
        <p className="notice">{members.message}</p>
      ) : !members || members.items.length === 0 ? (
        <p className="empty">No employees assigned yet.</p>
      ) : (
        <MembersTable members={members.items} leadId={team.teamLeadEmployeeId} />
      )}
    </section>
  );
}

function MembersTable({ members, leadId }: { members: TeamMember[]; leadId: number | null }) {
  // Ordinary members only get id and name, so the extra columns appear only when the data is there
  const full = members.some((m) => m.email !== undefined);
  return (
    <table className="data-table">
      <thead>
        <tr>
          <th>Name</th>
          {full && <th>Job title</th>}
          {full && <th>Working time</th>}
          {full && <th>Status</th>}
        </tr>
      </thead>
      <tbody>
        {members.map((m) => (
          <tr key={m.id}>
            <td>{m.name}{m.id === leadId && <span className="badge badge-lead">Lead</span>}</td>
            {full && <td>{m.jobTitle || "—"}</td>}
            {full && <td>{m.workingTimeShare === undefined ? "—" : m.workingTimeShare >= 1 ? "Full-time" : "Part-time"}</td>}
            {full && (
              <td><span className={`badge ${m.status === "ACTIVE" ? "" : "badge-inactive"}`}>{m.status}</span></td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * TM-06 (M1-01): HR Admin picks an active employee as the new lead. Replaces the current lead; a lead
 * cannot be removed. The new lead is moved into this team, the old lead stays an active member.
 */
function ChangeLeadPanel({
  team,
  currentLeadName,
  onChanged,
}: {
  team: Team;
  currentLeadName: string | null;
  onChanged: (saved: Team, newLeadName: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [candidates, setCandidates] = useState<Employee[] | null>(null);
  const [selected, setSelected] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function openPanel() {
    setOpen(true);
    setError("");
    setSelected("");
    try {
      const active = await listEmployees({ status: "ACTIVE" });
      setCandidates(active.filter((e) => e.id !== team.teamLeadEmployeeId)); // current lead is not selectable
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load employees.");
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const person = candidates?.find((e) => e.id === Number(selected));
    if (!person) return;
    const name = fullName(person);
    const keeps = currentLeadName ? `\n${currentLeadName} stays a member of the team.` : "";
    const moves = person.teamId !== team.id ? `\n${name} will be moved into this team.` : "";
    if (!window.confirm(`Make ${name} the lead of team “${team.name}”?${moves}${keeps}`)) return;

    setSaving(true);
    setError("");
    try {
      const saved = await assignTeamLead(team.id, person.id);
      setOpen(false);
      onChanged(saved, name);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not change the team lead.");
    } finally {
      setSaving(false);
    }
  }

  if (!open) {
    return (
      <div className="actions">
        <button onClick={openPanel}>Change team lead</button>
      </div>
    );
  }

  return (
    <form className="team-card" onSubmit={submit}>
      <label htmlFor="new-lead">New team lead</label>
      {candidates === null && !error ? (
        <p className="hint" role="status">Loading employees…</p>
      ) : (
        <select id="new-lead" value={selected} onChange={(e) => setSelected(e.target.value)} required>
          <option value="">Choose an active employee…</option>
          {(candidates ?? []).map((e) => (
            <option key={e.id} value={e.id}>
              {fullName(e)}{e.teamId === team.id ? " (member of this team)" : ""}
            </option>
          ))}
        </select>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="actions">
        <button type="submit" disabled={saving || !selected}>{saving ? "Saving…" : "Assign lead"}</button>
        <button type="button" onClick={() => setOpen(false)} disabled={saving}>Cancel</button>
      </div>
    </form>
  );
}
