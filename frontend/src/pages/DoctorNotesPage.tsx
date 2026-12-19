/**
 * US-E11: HR Admin checks doctor's notes (eAU) for sick leave.
 * German law (EFZG section 5): sick leave of more than 3 calendar days needs a doctor's note.
 * Since 2023 it is electronic: HR gets it from the health insurance and confirms it here.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Employee, formatDate, fullName, listEmployees } from "../api/employees";
import { openDoctorNote } from "../api/doctorNotes";
import {
  AbsenceTypeAdmin,
  MedicalCertificateItem,
  confirmMedicalCertificate,
  errorText,
  listAllAbsenceTypes,
  listMedicalCertificates,
} from "../api/entitlementAdmin";

export default function DoctorNotesPage() {
  const [items, setItems] = useState<MedicalCertificateItem[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [types, setTypes] = useState<AbsenceTypeAdmin[]>([]);
  const [onlyMissing, setOnlyMissing] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [savingId, setSavingId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setItems(await listMedicalCertificates(onlyMissing));
    } catch (err) {
      setError(errorText(err, "Could not load the doctor's notes."));
    } finally {
      setLoading(false);
    }
  }, [onlyMissing]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    listEmployees().then(setEmployees).catch(() => setEmployees([]));
    listAllAbsenceTypes().then(setTypes).catch(() => setTypes([]));
  }, []);

  const employeeName = useMemo(() => new Map(employees.map((e) => [e.id, fullName(e)])), [employees]);
  const typeName = useMemo(() => new Map(types.map((t) => [t.id, t.name])), [types]);

  async function confirm(item: MedicalCertificateItem) {
    setSavingId(item.absenceRequestId);
    setError("");
    setMessage("");
    try {
      await confirmMedicalCertificate(item.absenceRequestId, "");
      setMessage(`Doctor's note of ${employeeName.get(item.employeeId) ?? "the employee"} was confirmed.`);
      await load();
    } catch (err) {
      setError(errorText(err, "Could not confirm the eAU."));
    } finally {
      setSavingId(null);
    }
  }

  return (
    <section className="doctor-notes-page">
      <div className="page-head">
        <h2>Doctor's notes</h2>
      </div>
      <p className="hint">
        Sick leave of more than 3 calendar days needs a doctor's note (German law). Usually it is electronic (eAU):
        get it from the employee's health insurance. Privately insured employees upload their note: open the file.
        Then confirm it here.
      </p>

      {message && <p className="success" role="status">{message}</p>}

      <div className="filters">
        <label>
          <input type="checkbox" checked={onlyMissing} onChange={(e) => setOnlyMissing(e.target.checked)} /> Only missing
        </label>
      </div>

      {loading ? (
        <p className="hint" role="status">Loading…</p>
      ) : error ? (
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      ) : items.length === 0 ? (
        <p className="empty">{onlyMissing ? "No doctor's notes are missing." : "No absence needs a doctor's note."}</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Employee</th>
                <th>Type</th>
                <th>From</th>
                <th>To</th>
                <th>Days</th>
                <th>File</th>
                <th>Doctor's note</th>
              </tr>
            </thead>
            <tbody>
              {items.map((i) => (
                <tr key={i.absenceRequestId}>
                  <td>{employeeName.get(i.employeeId) ?? `Employee #${i.employeeId}`}</td>
                  <td>{typeName.get(i.absenceTypeId) ?? `Type #${i.absenceTypeId}`}</td>
                  <td>{formatDate(i.startDate)}</td>
                  <td>{formatDate(i.endDate)}</td>
                  <td>{i.calendarDays}</td>
                  <td>
                    {i.fileUploaded ? (
                      <button
                        className="link"
                        onClick={() => openDoctorNote(i.absenceRequestId).catch((e) => setError(errorText(e, "Could not open the file.")))}
                      >
                        {i.fileName}
                      </button>
                    ) : (
                      <span className="hint">eAU (no upload)</span>
                    )}
                  </td>
                  <td>
                    {i.received ? (
                      <span className="badge">Confirmed</span>
                    ) : (
                      <>
                        <span className="badge badge-inactive">Needed</span>{" "}
                        <button className="link" disabled={savingId === i.absenceRequestId} onClick={() => confirm(i)}>
                          Confirm
                        </button>
                      </>
                    )}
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
