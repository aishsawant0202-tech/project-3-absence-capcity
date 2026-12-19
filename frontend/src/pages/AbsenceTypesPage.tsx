/** US-E10 / US-E01: HR Admin manages absence types (list, add, edit, activate/deactivate). */
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AbsenceTypeAdmin,
  AbsenceTypeInput,
  createAbsenceType,
  errorText,
  listAllAbsenceTypes,
  setAbsenceTypeActive,
  updateAbsenceType,
} from "../api/entitlementAdmin";

const EMPTY: AbsenceTypeInput = {
  code: "",
  name: "",
  description: null,
  requiresSubstitute: false,
  deductsEntitlement: true,
  affectsCapacity: true,
  medicalCertificateAfterDays: null,
  hrOnly: false,
};

export default function AbsenceTypesPage() {
  const [types, setTypes] = useState<AbsenceTypeAdmin[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  // null = form closed, 0 = new type, otherwise the id being edited
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<AbsenceTypeInput>(EMPTY);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setTypes(await listAllAbsenceTypes());
    } catch (err) {
      setError(errorText(err, "Could not load the absence types."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function openNew() {
    setEditingId(0);
    setForm(EMPTY);
    setFormError("");
    setMessage("");
  }

  function openEdit(t: AbsenceTypeAdmin) {
    setEditingId(t.id);
    setForm({
      code: t.code,
      name: t.name,
      description: t.description,
      requiresSubstitute: t.requiresSubstitute,
      deductsEntitlement: t.deductsEntitlement,
      affectsCapacity: t.affectsCapacity,
      medicalCertificateAfterDays: t.medicalCertificateAfterDays,
      hrOnly: t.hrOnly,
    });
    setFormError("");
    setMessage("");
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError("");
    const data = { ...form, description: form.description?.trim() || null };
    try {
      const saved = editingId ? await updateAbsenceType(editingId, data) : await createAbsenceType(data);
      setMessage(`Absence type ${saved.code} was ${editingId ? "updated" : "added"}.`);
      setEditingId(null);
      await load();
    } catch (err) {
      setFormError(errorText(err, "Could not save the absence type."));
    } finally {
      setSaving(false);
    }
  }

  async function toggleActive(t: AbsenceTypeAdmin) {
    setMessage("");
    setError("");
    try {
      await setAbsenceTypeActive(t.id, !t.isActive);
      setMessage(`Absence type ${t.code} is now ${t.isActive ? "inactive" : "active"}.`);
      await load();
    } catch (err) {
      setError(errorText(err, "Could not change the status."));
    }
  }

  const yesNo = (value: boolean) => (value ? "Yes" : "No");

  return (
    <section className="absence-types-page">
      <div className="page-head">
        <h2>Absence types</h2>
        {editingId === null && <button className="primary" onClick={openNew}>+ Add absence type</button>}
      </div>

      {message && <p className="success" role="status">{message}</p>}

      {editingId !== null && (
        <form onSubmit={save} className="notice">
          <h3>{editingId ? "Edit absence type" : "New absence type"}</h3>
          {formError && <p className="form-error" role="alert">{formError}</p>}
          <div className="field">
            <label htmlFor="at-code">Code</label>
            <input id="at-code" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            <p className="hint">For example VACATION or SPECIAL. Saved in capital letters.</p>
          </div>
          <div className="field">
            <label htmlFor="at-name">Name</label>
            <input id="at-name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="at-desc">Description</label>
            <input
              id="at-desc"
              value={form.description ?? ""}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <label>
            <input
              type="checkbox"
              checked={form.deductsEntitlement}
              onChange={(e) => setForm({ ...form, deductsEntitlement: e.target.checked })}
            />{" "}
            Uses the annual entitlement
          </label>
          <br />
          <label>
            <input
              type="checkbox"
              checked={form.requiresSubstitute}
              onChange={(e) => setForm({ ...form, requiresSubstitute: e.target.checked })}
            />{" "}
            Requires a substitute
          </label>
          <br />
          <label>
            <input
              type="checkbox"
              checked={form.affectsCapacity}
              onChange={(e) => setForm({ ...form, affectsCapacity: e.target.checked })}
            />{" "}
            Reduces team capacity
          </label>
          <br />
          <label>
            <input
              type="checkbox"
              checked={form.hrOnly}
              onChange={(e) => setForm({ ...form, hrOnly: e.target.checked })}
            />{" "}
            Approved by HR instead of the Team Lead (e.g. special leave)
          </label>
          <div className="field">
            <label htmlFor="at-note">Doctor's note needed after (calendar days)</label>
            <input
              id="at-note"
              type="number"
              min={0}
              max={365}
              value={form.medicalCertificateAfterDays ?? ""}
              onChange={(e) =>
                setForm({ ...form, medicalCertificateAfterDays: e.target.value === "" ? null : Number(e.target.value) })
              }
            />
            <p className="hint">Sick leave in Germany: 3. Leave empty if no doctor's note is needed.</p>
          </div>
          <div className="actions">
            <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
            <button type="button" onClick={() => setEditingId(null)}>Cancel</button>
          </div>
        </form>
      )}

      {loading ? (
        <p className="hint" role="status">Loading absence types…</p>
      ) : error ? (
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      ) : types.length === 0 ? (
        <p className="empty">No absence types yet.</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Code</th>
                <th>Name</th>
                <th>Uses entitlement</th>
                <th>Substitute</th>
                <th>Reduces capacity</th>
                <th>Doctor's note</th>
                <th>Approved by</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {types.map((t) => (
                <tr key={t.id}>
                  <td>{t.code}</td>
                  <td>{t.name}</td>
                  <td>{yesNo(t.deductsEntitlement)}</td>
                  <td>{yesNo(t.requiresSubstitute)}</td>
                  <td>{yesNo(t.affectsCapacity)}</td>
                  <td>{t.medicalCertificateAfterDays == null ? "No" : `After ${t.medicalCertificateAfterDays} days`}</td>
                  <td>{t.hrOnly ? "HR Admin" : "Team Lead"}</td>
                  <td><span className={`badge ${t.isActive ? "" : "badge-inactive"}`}>{t.isActive ? "ACTIVE" : "INACTIVE"}</span></td>
                  <td>
                    <button className="link" onClick={() => openEdit(t)}>Edit</button>{" "}
                    <button className="link" onClick={() => toggleActive(t)}>{t.isActive ? "Deactivate" : "Activate"}</button>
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
