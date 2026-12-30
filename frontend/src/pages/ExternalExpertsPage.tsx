/**
 * External experts from Group 6 (Member 3, Sprint 3, US-S3-02).
 *
 * The Team Lead:
 * 1. picks a period and checks the capacity gap of the team (our capacity forecast),
 * 2. chooses a role and level from Group 6's catalogue (or types a roleId if the catalogue
 *    cannot be loaded) and sends the request,
 * 3. sees every position with its status, and can send a NOT_SENT one again.
 * 4. asks Group 6 for the current status with "Refresh status from Group 6" (US-S3-03).
 * 5. gets the experts Group 6 selected with "Get expert updates from Group 6" (US-S3-01).
 *    Their FTE is added to the team capacity by the backend.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, type DemoUser } from "../api/client";
import { getEmployeeCapacityForecast } from "../api/capacity";
import {
  createExternalExpertRequests,
  getGroup6Catalogue,
  listExternalExpertRequests,
  listExternalExperts,
  refreshExternalExpertStatuses,
  syncGroup6Events,
  retryExternalExpertRequest,
  type ExternalExpert,
  type ExternalExpertRequest,
  type Group6Catalogue,
  type SeniorityLevel,
} from "../api/externalExperts";
import { listTeams, type Team } from "../api/teams";

interface Props {
  user: DemoUser;
}

const FTE_OPTIONS = ["0.5", "1.0", "1.5", "2.0", "2.5", "3.0"];
const LEVELS: SeniorityLevel[] = ["JUNIOR", "SENIOR", "EXPERT"];

const EXPERT_STATUS_TEXT: Record<string, string> = {
  ACTIVE: "Working in the team",
  ENDED_EARLY: "Ended early",
  CANCELLED: "Cancelled",
};

const STATUS_TEXT: Record<string, string> = {
  NOT_SENT: "Not sent",
  DRAFT: "Received by Group 6",
  APPROVED: "Approved",
  REJECTED: "Rejected",
  SENT: "Sent to suppliers",
  ORDERED: "Expert ordered",
  CANCELLED: "Cancelled",
};

/** Largest shortage in the period, rounded up to the next 0.5 FTE (0 = no gap). */
export function largestGap(gaps: number[]): number {
  const worst = Math.min(0, ...gaps);
  return worst < 0 ? Math.ceil(-worst * 2) / 2 : 0;
}

function message(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

export default function ExternalExpertsPage({ user }: Props) {
  const [team, setTeam] = useState<Team | null>(null);
  const [requests, setRequests] = useState<ExternalExpertRequest[]>([]);
  const [catalogue, setCatalogue] = useState<Group6Catalogue | null>(null);
  const [catalogueError, setCatalogueError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [experts, setExperts] = useState<ExternalExpert[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [roleId, setRoleId] = useState("");
  const [level, setLevel] = useState<SeniorityLevel>("SENIOR");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [fte, setFte] = useState("1.0");
  const [deadline, setDeadline] = useState("");
  const [gapInfo, setGapInfo] = useState("");

  async function loadExperts(ownTeam: Team | null) {
    try {
      setExperts(ownTeam ? (await listExternalExperts(ownTeam.id)) ?? [] : []);
    } catch {
      setExperts([]);   // the requests are still shown
    }
  }

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const teams = await listTeams();
      const ownTeam = teams.find(
        (item) => item.teamLeadEmployeeId === user.employeeId && item.status === "ACTIVE",
      ) ?? null;
      setTeam(ownTeam);
      setRequests(ownTeam ? await listExternalExpertRequests(ownTeam.id) : []);
      await loadExperts(ownTeam);
    } catch (err) {
      setError(message(err, "Could not load the external expert requests."));
    } finally {
      setLoading(false);
    }
    try {
      setCatalogue(await getGroup6Catalogue());
      setCatalogueError("");
    } catch (err) {
      setCatalogue(null);
      setCatalogueError(message(err, "The role catalogue of Group 6 cannot be loaded."));
    }
  }, [user.employeeId]);

  useEffect(() => { void load(); }, [load]);

  const roles = useMemo(
    () => catalogue?.categories.flatMap((category) =>
      category.roles.map((role) => ({ ...role, category: category.name }))) ?? [],
    [catalogue],
  );
  const roleName = roles.find((role) => role.id === roleId)?.name ?? null;

  async function checkGap() {
    if (!team || !startDate || !endDate) {
      setGapInfo("Choose the start and end date first.");
      return;
    }
    try {
      const forecast = await getEmployeeCapacityForecast(team.id, startDate, endDate);
      const gap = largestGap(forecast.dailyCapacity.map((day) => Number(day.capacityGapFte)));
      if (gap === 0) {
        setGapInfo("No capacity gap in this period.");
      } else {
        setGapInfo(`Largest gap in this period: ${gap.toFixed(1)} FTE.`);
        setFte(gap.toFixed(1));
      }
    } catch (err) {
      setGapInfo(message(err, "Could not check the capacity gap."));
    }
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    if (!team) return;
    if (endDate <= startDate) {
      setError("The end date must be after the start date.");
      return;
    }
    if (deadline >= startDate) {
      setError("The answer deadline must be before the start date.");
      return;
    }
    setSaving(true);
    try {
      const created = await createExternalExpertRequests(team.id, {
        roleId: roleId.trim(),
        roleName,
        seniorityLevel: level,
        startDate,
        endDate,
        fte: Number(fte),
        responseDeadline: deadline,
      });
      const notSent = created.filter((row) => row.status === "NOT_SENT");
      setSuccess(
        notSent.length === 0
          ? `${created.length} request(s) sent to Group 6.`
          : `${created.length} request(s) saved, ${notSent.length} not sent yet: ${notSent[0].lastError ?? ""} You can send them again below.`,
      );
      setGapInfo("");
      await load();
    } catch (err) {
      setError(message(err, "Could not create the request."));
    } finally {
      setSaving(false);
    }
  }

  async function handleRetry(id: number) {
    setError("");
    setSuccess("");
    try {
      const row = await retryExternalExpertRequest(id);
      setSuccess(row.status === "NOT_SENT" ? `Still not sent: ${row.lastError ?? ""}` : "Request sent to Group 6.");
      await load();
    } catch (err) {
      setError(message(err, "Could not send the request again."));
    }
  }

  async function handleRefreshStatus() {
    if (!team) return;
    setError("");
    setSuccess("");
    setRefreshing(true);
    try {
      const result = await refreshExternalExpertStatuses(team.id);
      setRequests(result.requests);
      if (result.checked === 0) {
        setSuccess("No open requests to check.");
      } else if (result.failed > 0) {
        setError(`Could not check ${result.failed} request(s): ${result.message ?? ""}`);
      } else {
        setSuccess(`Checked ${result.checked} request(s) at Group 6, ${result.changed} changed.`);
      }
    } catch (err) {
      setError(message(err, "Could not get the status from Group 6."));
    } finally {
      setRefreshing(false);
    }
  }

  async function handleSyncEvents() {
    if (!team) return;
    setError("");
    setSuccess("");
    setSyncing(true);
    try {
      const result = await syncGroup6Events();
      if (result.message) {
        setError(`Could not get the updates from Group 6: ${result.message}`);
      } else if (result.applied === 0) {
        setSuccess("No new expert updates from Group 6.");
      } else {
        setSuccess(`${result.applied} expert update(s) from Group 6 applied.`);
      }
      setRequests(await listExternalExpertRequests(team.id));
      await loadExperts(team);
    } catch (err) {
      setError(message(err, "Could not get the updates from Group 6."));
    } finally {
      setSyncing(false);
    }
  }

  if (user.role !== "TEAM_LEAD") {
    return (
      <section className="cover-planning-page">
        <div className="page-head"><h2>External experts</h2></div>
        <p className="hint">Only the Team Lead of a team can request external experts.</p>
      </section>
    );
  }

  return (
    <section className="cover-planning-page">
      <div className="page-head">
        <div>
          <h2>External experts</h2>
          <p className="hint">Ask Group 6 (External Recruiting) for an external expert when your team has a capacity gap.</p>
        </div>
        <button type="button" onClick={() => void load()} disabled={loading}>Refresh</button>
      </div>

      {loading ? <p className="hint" role="status">Loading…</p> : !team ? (
        error ? <div className="form-error" role="alert">{error}</div>
          : <p className="empty">No active team is assigned to your Team Lead account.</p>
      ) : (
        <>
          <p><strong>Team:</strong> {team.name}</p>
          {error && <p className="form-error" role="alert">{error}</p>}
          {success && <p className="success" role="status">{success}</p>}

          <h3>New request</h3>
          <form className="form-grid" onSubmit={handleSubmit}>
            <label>
              Start date
              <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
            </label>
            <label>
              End date
              <input type="date" value={endDate} min={startDate} onChange={(e) => setEndDate(e.target.value)} required />
            </label>

            <div className="full-width">
              <button type="button" onClick={() => void checkGap()}>Check capacity gap</button>
              {gapInfo && <span className="hint"> {gapInfo}</span>}
            </div>

            <label>
              Role (from Group 6)
              {catalogue ? (
                <select value={roleId} onChange={(e) => setRoleId(e.target.value)} required>
                  <option value="">Select a role</option>
                  {roles.map((role) => (
                    <option key={role.id} value={role.id}>{role.category} · {role.name}</option>
                  ))}
                </select>
              ) : (
                <input value={roleId} onChange={(e) => setRoleId(e.target.value)} maxLength={100}
                  placeholder="roleId from Group 6" required />
              )}
            </label>
            <label>
              Seniority level
              <select value={level} onChange={(e) => setLevel(e.target.value as SeniorityLevel)}>
                {LEVELS.map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </label>
            <label>
              Missing capacity (FTE)
              <select value={fte} onChange={(e) => setFte(e.target.value)}>
                {FTE_OPTIONS.map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </label>
            <label>
              Answer deadline for suppliers
              <input type="date" value={deadline} max={startDate || undefined}
                onChange={(e) => setDeadline(e.target.value)} required />
            </label>

            {catalogueError && (
              <p className="hint full-width">{catalogueError} You can type the roleId by hand.</p>
            )}
            <p className="hint full-width">
              Group 6 takes one position per request: 1.5 FTE is sent as one full-time (1.0) and one part-time (0.5) request.
            </p>

            <div className="full-width">
              <button className="primary" type="submit" disabled={saving}>
                {saving ? "Sending…" : "Request external expert"}
              </button>
            </div>
          </form>

          <div className="page-head">
            <h3>Requests ({requests.length})</h3>
            {requests.length > 0 && (
              <button type="button" onClick={() => void handleRefreshStatus()} disabled={refreshing}>
                {refreshing ? "Checking…" : "Refresh status from Group 6"}
              </button>
            )}
          </div>
          {requests.length === 0 ? <p className="empty">No external experts requested yet.</p> : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Reference</th><th>Role</th><th>Level</th><th>Period</th>
                    <th>FTE</th><th>Person-days</th><th>Answer by</th><th>Status</th><th></th>
                  </tr>
                </thead>
                <tbody>
                  {requests.map((row) => (
                    <tr key={row.id}>
                      <td>{row.sourceReference}</td>
                      <td>{row.roleName ?? row.roleId}</td>
                      <td>{row.seniorityLevel}</td>
                      <td>{row.startDate} – {row.endDate}</td>
                      <td>{Number(row.fte) === 1 ? "1.0 (full-time)" : "0.5 (part-time)"}</td>
                      <td>{Number(row.volumePersonDays)}</td>
                      <td>{row.responseDeadline}</td>
                      <td>
                        <span className={row.status === "NOT_SENT" || row.status === "REJECTED" ? "badge badge-inactive" : "badge"}>
                          {STATUS_TEXT[row.status] ?? row.status}
                        </span>
                        {row.lastError && <div className="hint">{row.lastError}</div>}
                        {row.rejectionReason && <div className="hint">Reason: {row.rejectionReason}</div>}
                        {row.statusCheckedAt && (
                          <div className="hint">Checked {new Date(row.statusCheckedAt).toLocaleString()}</div>
                        )}
                      </td>
                      <td>
                        {row.status === "NOT_SENT" && (
                          <button type="button" onClick={() => void handleRetry(row.id)}>Send again</button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="page-head">
            <h3>Experts from Group 6 ({experts.length})</h3>
            <button type="button" onClick={() => void handleSyncEvents()} disabled={syncing}>
              {syncing ? "Getting updates…" : "Get expert updates from Group 6"}
            </button>
          </div>
          <p className="hint">Selected experts are added to the team capacity (full-time 1.0, part-time 0.5).</p>
          {experts.length === 0 ? <p className="empty">No expert selected by Group 6 yet.</p> : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr><th>Expert</th><th>Role</th><th>Level</th><th>Period</th><th>FTE</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {experts.map((expert) => (
                    <tr key={expert.id}>
                      <td>{expert.expertId ?? expert.orderId}</td>
                      <td>{expert.roleName ?? expert.roleId ?? "–"}</td>
                      <td>{expert.seniorityLevel ?? "–"}</td>
                      <td>{expert.startDate} – {expert.endDate}</td>
                      <td>{Number(expert.fte) === 1 ? "1.0 (full-time)" : "0.5 (part-time)"}</td>
                      <td>
                        <span className={expert.status === "CANCELLED" ? "badge badge-inactive" : "badge"}>
                          {EXPERT_STATUS_TEXT[expert.status] ?? expert.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}