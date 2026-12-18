/**
 * US-E11: the employee's sick leave that needs a doctor's note, with an upload button.
 * German law: sick leave of more than 3 calendar days needs a note. Most employees have the
 * electronic eAU (nothing to upload); privately insured employees upload their paper note here.
 */
import { useCallback, useEffect, useState } from "react";
import { formatDate } from "../api/employees";
import { listMyDoctorNotes, openDoctorNote, uploadDoctorNote } from "../api/doctorNotes";
import { errorText, type MedicalCertificateItem } from "../api/entitlementAdmin";

interface Props {
  reloadKey?: number; // changes when the page reloads its requests
}

export default function MyDoctorNotes({ reloadKey }: Props) {
  const [items, setItems] = useState<MedicalCertificateItem[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setItems(await listMyDoctorNotes());
    } catch {
      setItems([]); // this box is optional: the page still works without it
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  async function upload(item: MedicalCertificateItem, file: File | undefined) {
    if (!file) return;
    setBusyId(item.absenceRequestId);
    setError("");
    setMessage("");
    try {
      await uploadDoctorNote(item.absenceRequestId, file);
      setMessage(`"${file.name}" was uploaded. HR Admin will check it.`);
      await load();
    } catch (err) {
      setError(errorText(err, "The file could not be uploaded."));
    } finally {
      setBusyId(null);
    }
  }

  if (items.length === 0) return null;

  return (
    <div className="notice">
      <h3>Doctor's notes</h3>
      <p className="hint">
        Sick leave of more than 3 days needs a doctor's note. With public health insurance the note is sent
        electronically (eAU), you do not need to upload anything. With private insurance, upload it here
        (PDF, JPG or PNG, max 5 MB). Only HR Admin can open it.
      </p>
      {message && <p className="success" role="status">{message}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <table className="data-table">
        <thead>
          <tr><th>From</th><th>To</th><th>Days</th><th>Status</th><th>Upload</th></tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.absenceRequestId}>
              <td>{formatDate(i.startDate)}</td>
              <td>{formatDate(i.endDate)}</td>
              <td>{i.calendarDays}</td>
              <td>
                {i.received ? (
                  <span className="badge">Confirmed by HR</span>
                ) : i.fileUploaded ? (
                  <>
                    <span className="badge">Uploaded</span>{" "}
                    <button className="link" onClick={() => openDoctorNote(i.absenceRequestId)}>{i.fileName}</button>
                  </>
                ) : (
                  <span className="badge badge-inactive">Needed</span>
                )}
              </td>
              <td>
                {!i.received && (
                  <input
                    type="file"
                    accept="application/pdf,image/jpeg,image/png"
                    aria-label="Upload doctor's note"
                    disabled={busyId === i.absenceRequestId}
                    onChange={(e) => upload(i, e.target.files?.[0])}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
