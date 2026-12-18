/**
 * US-E11: doctor's note status for the Team Lead (and HR Admin) on the approval page.
 * Only the status is shown, never the file: medical data stays with HR Admin (GDPR art. 9).
 */
import { useEffect, useState } from "react";
import { getDoctorNoteStatus, type DoctorNoteStatus } from "../api/doctorNotes";

export default function DoctorNoteStatusRow({ absenceRequestId }: { absenceRequestId: number }) {
  const [status, setStatus] = useState<DoctorNoteStatus | null>(null);

  useEffect(() => {
    getDoctorNoteStatus(absenceRequestId).then(setStatus).catch(() => setStatus(null));
  }, [absenceRequestId]);

  if (!status || !status.needed) return null;

  const text = status.received
    ? "Confirmed by HR"
    : status.fileUploaded
      ? "Uploaded, HR will check it"
      : "Needed (more than 3 days)";
  return (
    <>
      <dt>Doctor's note</dt>
      <dd>
        <span className={`badge ${status.received || status.fileUploaded ? "" : "badge-inactive"}`}>{text}</span>
      </dd>
    </>
  );
}
