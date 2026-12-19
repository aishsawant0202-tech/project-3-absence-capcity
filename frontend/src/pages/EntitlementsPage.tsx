/**
 * US-E10: HR Admin manages leave entitlements.
 * List and filter (US-E03), allocate (US-E02), update (US-E04),
 * carry-over (US-E05), correct and view history (US-E06).
 */
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Employee, fullName, listEmployees } from "../api/employees";
import {
  AbsenceTypeAdmin,
  Entitlement,
  EntitlementHistoryEntry,
  carryOverEntitlement,
  correctEntitlement,
  createEntitlement,
  errorText,
  getEntitlementHistory,
  listAllAbsenceTypes,
  listEntitlements,
  updateEntitlement,
} from "../api/entitlementAdmin";

type ActionKind = "update" | "correct" | "carry" | "history";

const ACTION_TITLE: Record<ActionKind, string> = {
  update: "Set a new total",
  correct: "Correct (+/- days)",
  carry: "Carry over to next year",
  history: "Change history",
};

export default function EntitlementsPage() {
  const [entitlements, setEntitlements] = useState<Entitlement[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [types, setTypes] = useState<AbsenceTypeAdmin[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  // Filters
  const [filterEmployee, setFilterEmployee] = useState("");
  const [filterYear, setFilterYear] = useState(String(new Date().getFullYear()));

  // "+ Add entitlement" form
  const [showAdd, setShowAdd] = useState(false);
  const [newEmployee, setNewEmployee] = useState("");
  const [newType, setNewType] = useState("");
  const [newYear, setNewYear] = useState(String(new Date().getFullYear()));
  const [newAmount, setNewAmount] = useState("");

  // Action panel for one row
  const [selected, setSelected] = useState<Entitlement | null>(null);
  const [action, setAction] = useState<ActionKind | null>(null);
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [history, setHistory] = useState<EntitlementHistoryEntry[]>([]);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setEntitlements(
        await listEntitlements({
          employeeId: filterEmployee ? Number(filterEmployee) : undefined,
          leavePeriod: filterYear ? Number(filterYear) : undefined,
        }),
      );
    } catch (err) {
      setError(errorText(err, "Could not load the entitlements."));
    } finally {
      setLoading(false);
    }
  }, [filterEmployee, filterYear]);

  useEffect(() => {
    const timer = setTimeout(load, 300);
    return () => clearTimeout(timer);
  }, [load]);

  useEffect(() => {
    listEmployees().then(setEmployees).catch(() => setEmployees([]));
    listAllAbsenceTypes().then(setTypes).catch(() => setTypes([]));
  }, []);

  const employeeName = useMemo(() => new Map(employees.map((e) => [e.id, fullName(e)])), [employees]);
  const typeName = useMemo(() => new Map(types.map((t) => [t.id, t.name])), [types]);
  // Only active types that use the entitlement can get an allocation.
  const entitlementTypes = types.filter((t) => t.isActive && t.deductsEntitlement);
  const activeEmployees = employees.filter((e) => e.status === "ACTIVE");

  function openAction(ent: Entitlement, kind: ActionKind) {
    setSelected(ent);
    setAction(kind);
    setAmount(kind === "update" ? String(ent.allocatedAmount) : "");
    setReason("");
    setFormError("");
    setMessage("");
    if (kind === "history") {
      getEntitlementHistory(ent.id)
        .then(setHistory)
        .catch((err) => setFormError(errorText(err, "Could not load the history.")));
    }
  }

  function closeAction() {
    setSelected(null);
    setAction(null);
    setHistory([]);
  }

  async function addEntitlement(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError("");
    try {
      await createEntitlement({
        employeeId: Number(newEmployee),
        absenceTypeId: Number(newType),
        leavePeriod: Number(newYear),
        allocatedAmount: Number(newAmount),
      });
      setMessage(`Entitlement of ${newAmount} days for ${newYear} was added.`);
      setShowAdd(false);
      setNewAmount("");
      await load();
    } catch (err) {
      setFormError(errorText(err, "Could not add the entitlement."));
    } finally {
      setSaving(false);
    }
  }

  async function runAction(e: FormEvent) {
    e.preventDefault();
    if (!selected || !action) return;
    setSaving(true);
    setFormError("");
    try {
      if (action === "update") {
        await updateEntitlement(selected.id, Number(amount), reason);
        setMessage(`New total for ${selected.leavePeriod}: ${amount} days.`);
      } else if (action === "correct") {
        await correctEntitlement(selected.id, Number(amount), reason);
        setMessage(`Correction of ${amount} days was saved.`);
      } else if (action === "carry") {
        const target = await carryOverEntitlement(selected.id, amount ? Number(amount) : null, reason);
        setMessage(`Carried over to ${target.leavePeriod}. Carried-over days there: ${target.carriedOverAmount}.`);
      }
      closeAction();
      await load();
    } catch (err) {
      setFormError(errorText(err, "Could not save the change."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="entitlements-page">
      <div className="page-head">
        <h2>Entitlements</h2>
        {!showAdd && (
          <button className="primary" onClick={() => { setShowAdd(true); setFormError(""); setMessage(""); }}>
            + Add entitlement
          </button>
        )}
      </div>

      {message && <p className="success" role="status">{message}</p>}

      {showAdd && (
        <form onSubmit={addEntitlement} className="notice">
          <h3>New entitlement</h3>
          {formError && !action && <p className="form-error" role="alert">{formError}</p>}
          <div className="field">
            <label htmlFor="ne-emp">Employee</label>
            <select id="ne-emp" required value={newEmployee} onChange={(e) => setNewEmployee(e.target.value)}>
              <option value="">Choose an employee…</option>
              {activeEmployees.map((x) => <option key={x.id} value={x.id}>{fullName(x)}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="ne-type">Absence type</label>
            <select id="ne-type" required value={newType} onChange={(e) => setNewType(e.target.value)}>
              <option value="">Choose a type…</option>
              {entitlementTypes.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="ne-year">Year</label>
            <input id="ne-year" type="number" min={2000} max={2100} required value={newYear} onChange={(e) => setNewYear(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="ne-amount">Days</label>
            <input id="ne-amount" type="number" min={0} max={365} step={0.5} required value={newAmount} onChange={(e) => setNewAmount(e.target.value)} />
          </div>
          <div className="actions">
            <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
            <button type="button" onClick={() => setShowAdd(false)}>Cancel</button>
          </div>
        </form>
      )}

      <div className="notice">
        <h3>Carry-over is automatic</h3>
        <p className="hint">
          On 1 January, up to 5 unused days of last year move into the new year (German law, BUrlG section 7).
          They must be taken by 31 March. On 1 April, carried-over days that were not used expire.
          Every change is shown in the history of the entitlement (CARRY_OVER, EXPIRY).
        </p>
      </div>

      <div className="filters">
        <label>
          Employee{" "}
          <select value={filterEmployee} onChange={(e) => setFilterEmployee(e.target.value)}>
            <option value="">All employees</option>
            {employees.map((x) => <option key={x.id} value={x.id}>{fullName(x)}</option>)}
          </select>
        </label>
        <label>
          Year{" "}
          <input type="number" min={2000} max={2100} value={filterYear} onChange={(e) => setFilterYear(e.target.value)} />
        </label>
      </div>

      {loading ? (
        <p className="hint" role="status">Loading entitlements…</p>
      ) : error ? (
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      ) : entitlements.length === 0 ? (
        <p className="empty">No entitlements for these filters.</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Employee</th>
                <th>Type</th>
                <th>Year</th>
                <th>Allocated</th>
                <th>Carried over</th>
                <th>Used</th>
                <th>Remaining</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {entitlements.map((ent) => (
                <tr key={ent.id}>
                  <td>{employeeName.get(ent.employeeId) ?? `Employee #${ent.employeeId}`}</td>
                  <td>{typeName.get(ent.absenceTypeId) ?? `Type #${ent.absenceTypeId}`}</td>
                  <td>{ent.leavePeriod}</td>
                  <td>{ent.allocatedAmount}</td>
                  <td>{ent.carriedOverAmount}</td>
                  <td>{ent.usedAmount}</td>
                  <td><strong>{ent.remainingAmount}</strong></td>
                  <td>
                    <button className="link" onClick={() => openAction(ent, "update")}>Update</button>{" "}
                    <button className="link" onClick={() => openAction(ent, "correct")}>Correct</button>{" "}
                    <button className="link" onClick={() => openAction(ent, "carry")}>Carry over</button>{" "}
                    <button className="link" onClick={() => openAction(ent, "history")}>History</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selected && action && (
        <div className="notice">
          <h3>
            {ACTION_TITLE[action]}: {employeeName.get(selected.employeeId) ?? `Employee #${selected.employeeId}`},{" "}
            {selected.leavePeriod}
          </h3>
          {formError && <p className="form-error" role="alert">{formError}</p>}

          {action === "history" ? (
            history.length === 0 ? (
              <p className="empty">No changes yet.</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr><th>Date</th><th>Change</th><th>Days</th><th>Before</th><th>After</th><th>Reason</th></tr>
                </thead>
                <tbody>
                  {history.map((h) => (
                    <tr key={h.id}>
                      <td>{h.createdAt.slice(0, 10)}</td>
                      <td>{h.changeType}</td>
                      <td>{h.amount > 0 ? `+${h.amount}` : h.amount}</td>
                      <td>{h.oldValue}</td>
                      <td>{h.newValue}</td>
                      <td>{h.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
          ) : (
            <form onSubmit={runAction}>
              <div className="field">
                <label htmlFor="act-amount">
                  {action === "update" ? "New total (days)" : action === "correct" ? "Days (+ add, − remove)" : "Days to carry over"}
                </label>
                <input
                  id="act-amount"
                  type="number"
                  step={0.5}
                  required={action !== "carry"}
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                />
                {action === "carry" && (
                  <p className="hint">
                    Leave empty to carry over all {selected.remainingAmount} remaining days into {selected.leavePeriod + 1}.
                    The entitlement for {selected.leavePeriod + 1} must already exist.
                  </p>
                )}
              </div>
              <div className="field">
                <label htmlFor="act-reason">Reason{action === "correct" ? "" : " (optional)"}</label>
                <input id="act-reason" required={action === "correct"} value={reason} onChange={(e) => setReason(e.target.value)} />
              </div>
              <div className="actions">
                <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Save"}</button>
              </div>
            </form>
          )}
          <div className="actions">
            <button type="button" onClick={closeAction}>Close</button>
          </div>
        </div>
      )}
    </section>
  );
}
