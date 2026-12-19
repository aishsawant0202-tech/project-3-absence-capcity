/** US-E10 / US-E08: HR Admin grants special leave (approved at once, no entitlement used). */
import { FormEvent, useEffect, useState } from "react";
import { Employee, fullName, listEmployees } from "../api/employees";
import { AbsenceTypeAdmin, errorText, grantSpecialLeave, listAllAbsenceTypes } from "../api/entitlementAdmin";

export default function SpecialLeavePage() {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [types, setTypes] = useState<AbsenceTypeAdmin[]>([]);
  const [employeeId, setEmployeeId] = useState("");
  const [typeId, setTypeId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    listEmployees({ status: "ACTIVE" }).then(setEmployees).catch(() => setEmployees([]));
    // Only active types that do NOT use the entitlement can be special leave (not sick leave, which needs a doctor's note).
    listAllAbsenceTypes()
      .then((all) => setTypes(all.filter((t) => t.isActive && !t.deductsEntitlement && t.medicalCertificateAfterDays == null)))
      .catch(() => setTypes([]));
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const leave = await grantSpecialLeave({
        employeeId: Number(employeeId),
        absenceTypeId: Number(typeId),
        startDate,
        endDate,
        reason,
      });
      const name = employees.find((x) => x.id === leave.employeeId);
      setMessage(
        `Special leave granted${name ? ` to ${fullName(name)}` : ""}: ${leave.startDate} to ${leave.endDate}, ` +
          `${leave.workingDays} working day(s). Status: ${leave.status}.`,
      );
      setStartDate("");
      setEndDate("");
      setReason("");
    } catch (err) {
      setError(errorText(err, "Could not grant the special leave."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="special-leave-page">
      <div className="page-head">
        <h2>Special leave</h2>
      </div>
      <p className="hint">
        For example wedding, birth of a child or bereavement. The leave is approved at once and does not reduce
        the annual entitlement.
      </p>

      {message && <p className="success" role="status">{message}</p>}

      <form onSubmit={submit}>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="field">
          <label htmlFor="sl-emp">Employee</label>
          <select id="sl-emp" required value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}>
            <option value="">Choose an employee…</option>
            {employees.map((x) => <option key={x.id} value={x.id}>{fullName(x)}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="sl-type">Absence type</label>
          <select id="sl-type" required value={typeId} onChange={(e) => setTypeId(e.target.value)}>
            <option value="">Choose a type…</option>
            {types.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          {types.length === 0 && (
            <p className="hint">No special leave type yet. Add one under "Absence types" with "Uses the annual entitlement" switched off.</p>
          )}
        </div>
        <div className="field">
          <label htmlFor="sl-start">Start date</label>
          <input id="sl-start" type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="sl-end">End date</label>
          <input id="sl-end" type="date" required value={endDate} onChange={(e) => setEndDate(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="sl-reason">Reason</label>
          <input id="sl-reason" required value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
        <div className="actions">
          <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Grant special leave"}</button>
        </div>
      </form>
    </section>
  );
}
