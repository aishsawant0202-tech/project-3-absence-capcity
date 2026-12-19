import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, type DemoUser } from "../api/client";
import { listApprovalHistory, type ApprovalHistoryItem } from "../api/approvals";
import { listEmployees, type Employee } from "../api/employees";
import { listTeams, type Team } from "../api/teams";
import {
  createCoveragePlan,
  listTeamCoveragePlans,
  type CoveragePlan,
} from "../api/coverage";

interface Props {
  user: DemoUser;
}

export default function CoverPlanningPage({ user }: Props) {
  const [team, setTeam] = useState<Team | null>(null);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [approvedAbsences, setApprovedAbsences] = useState<ApprovalHistoryItem[]>([]);
  const [plans, setPlans] = useState<CoveragePlan[]>([]);
  const [absenceId, setAbsenceId] = useState("");
  const [substituteId, setSubstituteId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [teams, activeEmployees, history] = await Promise.all([
        listTeams(),
        listEmployees({ status: "ACTIVE" }),
        listApprovalHistory(),
      ]);
      const ownTeam = teams.find(
        (item) => item.teamLeadEmployeeId === user.employeeId && item.status === "ACTIVE"
      ) ?? null;
      setTeam(ownTeam);
      setEmployees(activeEmployees);

      if (ownTeam) {
        const teamApprovedAbsences = history.filter((item) => {
          const absentEmployee = activeEmployees.find((employee) => employee.id === item.employeeId);
          return item.status === "APPROVED" && absentEmployee?.teamId === ownTeam.id;
        });
        setApprovedAbsences(teamApprovedAbsences);
        const currentPlans = await listTeamCoveragePlans(ownTeam.id);
        setPlans(currentPlans);
      } else {
        setApprovedAbsences([]);
        setPlans([]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load cover planning data.");
    } finally {
      setLoading(false);
    }
  }, [user.employeeId]);

  useEffect(() => { void load(); }, [load]);

  const selectedAbsence = approvedAbsences.find((item) => item.absenceRequestId === Number(absenceId));
  const selectedEmployee = selectedAbsence
    ? employees.find((employee) => employee.id === selectedAbsence.employeeId)
    : undefined;

  const substitutes = useMemo(() => employees.filter((employee) =>
    team !== null &&
    employee.teamId === team.id &&
    employee.status === "ACTIVE" &&
    employee.id !== selectedEmployee?.id
  ), [employees, team, selectedEmployee?.id]);

  useEffect(() => {
    if (!selectedAbsence) return;
    setStartDate(selectedAbsence.startDate);
    setEndDate(selectedAbsence.endDate);
  }, [selectedAbsence]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!team || !selectedAbsence) {
      setError("Select an approved absence.");
      return;
    }
    if (!substituteId || !startDate || !endDate) {
      setError("Select a substitute and both coverage dates.");
      return;
    }
    if (endDate < startDate || startDate < selectedAbsence.startDate || endDate > selectedAbsence.endDate) {
      setError("Coverage dates must fall within the approved absence period.");
      return;
    }

    setSaving(true);
    try {
      await createCoveragePlan({
        teamId: team.id,
        absenceId: selectedAbsence.absenceRequestId,
        substituteEmployeeId: Number(substituteId),
        startDate,
        endDate,
        notes: notes.trim() || null,
      });
      setSuccess("Coverage plan created.");
      setAbsenceId("");
      setSubstituteId("");
      setStartDate("");
      setEndDate("");
      setNotes("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create the coverage plan.");
    } finally {
      setSaving(false);
    }
  }

  if (user.role !== "TEAM_LEAD") {
    return (
  <section className="cover-planning-page">
    <div className="page-head">
      <h2>Cover Planning</h2>
    </div>
    <p className="hint">Cover plans can only be managed by the Team Lead of the team.</p>
  </section>
   );
  }

  return (
    <section className="cover-planning-page">
      <div className="page-head">
        <div>
          <h2>Cover Planning</h2>
          <p className="hint">Assign an available team member to cover an approved absence.</p>
        </div>
        <button type="button" onClick={() => void load()} disabled={loading}>Refresh</button>
      </div>

      {loading ? <p className="hint" role="status">Loading cover planning…</p> : error && !team ? (
        <div className="form-error" role="alert">{error}</div>
      ) : !team ? (
        <p className="empty">No active team is assigned to your Team Lead account.</p>
      ) : (
        <>
          <p><strong>Team:</strong> {team.name}</p>
          {error && <p className="form-error" role="alert">{error}</p>}
          {success && <p className="success" role="status">{success}</p>}

          <h3>Create coverage plan</h3>
          {approvedAbsences.length === 0 ? (
            <p className="empty">There are no approved absences in your team to plan coverage for.</p>
          ) : (
            <form className="form-grid" onSubmit={handleSubmit}>
              <label>
                Approved absence
                <select value={absenceId} onChange={(event) => { setAbsenceId(event.target.value); setSubstituteId(""); }} required>
                  <option value="">Select an approved absence</option>
                  {approvedAbsences.map((absence) => (
                    <option key={absence.absenceRequestId} value={absence.absenceRequestId}>
                      {absence.employeeName} · {absence.startDate} – {absence.endDate}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Substitute employee
                <select value={substituteId} onChange={(event) => setSubstituteId(event.target.value)} required>
                  <option value="">Select a substitute</option>
                  {substitutes.map((employee) => (
                    <option key={employee.id} value={employee.id}>
                      {employee.firstName} {employee.lastName}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Coverage start date
                <input type="date" value={startDate} min={selectedAbsence?.startDate} max={selectedAbsence?.endDate} onChange={(event) => setStartDate(event.target.value)} required />
              </label>

              <label>
                Coverage end date
                <input type="date" value={endDate} min={startDate || selectedAbsence?.startDate} max={selectedAbsence?.endDate} onChange={(event) => setEndDate(event.target.value)} required />
              </label>

              <label className="full-width">
                Notes (optional)
                <textarea value={notes} maxLength={1000} rows={3} onChange={(event) => setNotes(event.target.value)} placeholder="Add handover or coverage details…" />
              </label>

              <div className="full-width">
                <button className="primary" type="submit" disabled={saving}>
                  {saving ? "Creating…" : "Create coverage plan"}
                </button>
              </div>
            </form>
          )}

          <h3>Existing coverage plans ({plans.length})</h3>
          {plans.length === 0 ? <p className="empty">No coverage plans have been created.</p> : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Absence ID</th><th>Substitute</th><th>Coverage period</th><th>Status</th><th>Notes</th></tr></thead>
                <tbody>
                  {plans.map((plan) => {
                    const substitute = employees.find((employee) => employee.id === plan.substituteEmployeeId);
                    return (
                      <tr key={plan.id}>
                        <td>{plan.absenceId}</td>
                        <td>{substitute ? `${substitute.firstName} ${substitute.lastName}` : `Employee ${plan.substituteEmployeeId}`}</td>
                        <td>{plan.startDate} – {plan.endDate}</td>
                        <td>{plan.status}</td>
                        <td>{plan.notes || "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}
