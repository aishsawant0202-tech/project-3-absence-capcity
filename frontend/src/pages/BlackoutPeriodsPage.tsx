/** US-E10 / US-E07: HR Admin manages blackout periods (no leave allowed). */
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Team, listTeams } from "../api/teams";
import {
  BlackoutPeriod,
  BlackoutPeriodInput,
  createBlackoutPeriod,
  errorText,
  listBlackoutPeriods,
  setBlackoutPeriodActive,
  updateBlackoutPeriod,
} from "../api/entitlementAdmin";

const EMPTY: BlackoutPeriodInput = { name: "", startDate: "", endDate: "", teamId: null, description: null };

export default function BlackoutPeriodsPage() {
  const [periods, setPeriods] = useState<BlackoutPeriod[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [showInactive, setShowInactive] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [editingId, setEditingId] = useState<number | null>(null); // null = closed, 0 = new
  const [form, setForm] = useState<BlackoutPeriodInput>(EMPTY);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setPeriods(await listBlackoutPeriods(showInactive));
    } catch (err) {
      setError(errorText(err, "Could not load the blackout periods."));
    } finally {
      setLoading(false);
    }
  }, [showInactive]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    listTeams().then(setTeams).catch(() => setTeams([]));
  }, []);
  const teamName = useMemo(() => new Map(teams.map((t) => [t.id, t.name])), [teams]);

  function openNew() {
    setEditingId(0);
    setForm(EMPTY);
    setFormError("");
    setMessage("");
  }

  function openEdit(p: BlackoutPeriod) {
    setEditingId(p.id);
    setForm({ name: p.name, startDate: p.startDate, endDate: p.endDate, teamId: p.teamId, description: p.description });
    setFormError("");
    setMessage("");
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError("");
    const data = { ...form, description: form.description?.trim() || null };
    try {
      const saved = editingId ? await updateBlackoutPeriod(editingId, data) : await createBlackoutPeriod(data);
      setMessage(`Blackout period "${saved.name}" was ${editingId ? "updated" : "added"}.`);
      setEditingId(null);
      await load();
    } catch (err) {
      setFormError(errorText(err, "Could not save the blackout period."));
    } finally {
      setSaving(false);
    }
  }

  async function toggleActive(p: BlackoutPeriod) {
    setMessage("");
    setError("");
    try {
      await setBlackoutPeriodActive(p.id, !p.isActive);
      setMessage(`Blackout period "${p.name}" is now ${p.isActive ? "inactive" : "active"}.`);
      await load();
    } catch (err) {
      setError(errorText(err, "Could not change the status."));
    }
  }

  return (
    <section className="blackout-periods-page">
      <div className="page-head">
        <h2>Blackout periods</h2>
        {editingId === null && <button className="primary" onClick={openNew}>+ Add blackout period</button>}
      </div>
      <p className="hint">No leave can be requested in these periods.</p>

      {message && <p className="success" role="status">{message}</p>}

      {editingId !== null && (
        <form onSubmit={save} className="notice">
          <h3>{editingId ? "Edit blackout period" : "New blackout period"}</h3>
          {formError && <p className="form-error" role="alert">{formError}</p>}
          <div className="field">
            <label htmlFor="bp-name">Name</label>
            <input id="bp-name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="bp-start">Start date</label>
            <input id="bp-start" type="date" required value={form.startDate} onChange={(e) => setForm({ ...form, startDate: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="bp-end">End date</label>
            <input id="bp-end" type="date" required value={form.endDate} onChange={(e) => setForm({ ...form, endDate: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="bp-team">Team</label>
            <select
              id="bp-team"
              value={form.teamId ?? ""}
              onChange={(e) => setForm({ ...form, teamId: e.target.value ? Number(e.target.value) : null })}
            >
              <option value="">All teams</option>
              {teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="bp-desc">Description</label>
            <input id="bp-desc" value={form.description ?? ""} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="actions">
            <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
            <button type="button" onClick={() => setEditingId(null)}>Cancel</button>
          </div>
        </form>
      )}

      <div className="filters">
        <label>
          <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} /> Show inactive
        </label>
      </div>

      {loading ? (
        <p className="hint" role="status">Loading blackout periods…</p>
      ) : error ? (
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      ) : periods.length === 0 ? (
        <p className="empty">No blackout periods.</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>From</th>
                <th>To</th>
                <th>Team</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {periods.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td>{p.startDate}</td>
                  <td>{p.endDate}</td>
                  <td>{p.teamId == null ? "All teams" : teamName.get(p.teamId) ?? `Team #${p.teamId}`}</td>
                  <td><span className={`badge ${p.isActive ? "" : "badge-inactive"}`}>{p.isActive ? "ACTIVE" : "INACTIVE"}</span></td>
                  <td>
                    <button className="link" onClick={() => openEdit(p)}>Edit</button>{" "}
                    <button className="link" onClick={() => toggleActive(p)}>{p.isActive ? "Deactivate" : "Activate"}</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
