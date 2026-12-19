/** AP-02 review a request with team capacity, AP-03 approve / reject, AP-04 change the substitute. */
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { formatDate } from "../api/employees";
import { ApprovalDetail, approveRequest, getApproval, rejectRequest } from "../api/approvals";
import type { EntitlementPeriod } from "../api/approvals";
import DoctorNoteStatusRow from "../components/DoctorNoteStatusRow"; // Member 2: doctor's note status (US-E11)

interface Props {
  onDecided: (message: string) => void; // back to the list with a success message
}

const KEEP = "keep"; // substitute select: leave the substitute as requested

export default function ApprovalDetailPage({ onDecided }: Props) {
  const requestId = Number(useParams().requestId);
  const [detail, setDetail] = useState<ApprovalDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    setNotFound(false);
    if (!Number.isInteger(requestId) || requestId <= 0) {
      setNotFound(true);
      setLoading(false);
      return;
    }
    try {
      setDetail(await getApproval(requestId));
    } catch (err) {
      if (err instanceof ApiError && err.code === "NOT_FOUND") setNotFound(true);
      else setError(err instanceof ApiError ? err.message : "Could not load the request.");
    } finally {
      setLoading(false);
    }
  }, [requestId]);

  useEffect(() => {
    load();
  }, [load]);

  const back = <Link to="/approvals" className="back">← Back to approvals</Link>;

  if (loading) return <section>{back}<p className="hint" role="status">Loading request…</p></section>;
  if (notFound) {
    return (
      <section>
        {back}
        <h2>Request not found</h2>
        <p className="empty">There is no absence request with this id.</p>
      </section>
    );
  }
  if (error || !detail) {
    return (
      <section>
        {back}
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      </section>
    );
  }

  const d = detail;
  return (
    <section className="approval-detail-page">
      {back}
      <div className="page-head">
        <h2>{d.employeeName}: {d.absenceTypeName}</h2>
      </div>

      <dl className="team-card">
        <dt>Status</dt>
        <dd><span className={`badge ${d.status === "PENDING" || d.status === "APPROVED" ? "" : "badge-inactive"}`}>{d.status}</span></dd>
        <dt>Team</dt><dd>{d.teamName ?? "No team"}</dd>
        <dt>Period</dt><dd>{formatDate(d.startDate)} – {formatDate(d.endDate)} ({d.workingDays} working days)</dd>
        <dt>Substitute</dt>
        <dd>
          {d.substituteName ?? (d.requiresSubstitute ? "None – required for this type" : "—")}
          {d.substituteAvailable === false && <span className="badge badge-inactive">absent in this period</span>}
        </dd>
        <dt>Employee's comment</dt><dd>{d.employeeComment ?? "—"}</dd>
        <dt>Submitted</dt><dd>{formatDate(d.createdAt.slice(0, 10))}</dd>
        <DoctorNoteStatusRow absenceRequestId={d.id} />
      </dl>

      {d.decision && (
        <>
          <h3>Decision</h3>
          <dl className="team-card">
            <dt>Decision</dt><dd>{d.decision.decision}</dd>
            <dt>By</dt><dd>{d.decision.approverName}</dd>
            <dt>On</dt><dd>{formatDate(d.decision.decidedAt.slice(0, 10))}</dd>
            {d.decision.rejectionReason && (<><dt>Reason</dt><dd>{d.decision.rejectionReason}</dd></>)}
            {d.decision.approverComment && (<><dt>Note to the employee</dt><dd>{d.decision.approverComment}</dd></>)}
          </dl>
        </>
      )}

      <CapacityPanel detail={d} />

      <EntitlementPanel detail={d} />

      {d.canDecide && <DecisionForm detail={d} onDecided={onDecided} />}
    </section>
  );
}

/** Remaining leave of the requester and the result of the submission checks (AP-02). */
function EntitlementPanel({ detail }: { detail: ApprovalDetail }) {
  const { entitlement, validation } = detail;
  const decided = detail.status !== "PENDING";
  return (
    <>
      <h3>Entitlement</h3>
      {!entitlement.deductsEntitlement ? (
        <p className="notice">This absence type does not use the annual leave.</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Leave period</th>
                <th className="num">Working days requested</th>
                <th className="num">Remaining {decided ? "now" : "before"}</th>
                {!decided && <th className="num">Remaining if approved</th>}
              </tr>
            </thead>
            <tbody>
              {entitlement.periods.map((p) => (
                <tr key={p.leavePeriod}>
                  <td>{p.leavePeriod}</td>
                  <td className="num">{p.workingDays}</td>
                  <td className="num">{remaining(p.remainingFteDays)}</td>
                  {!decided && (
                    <td className="num">
                      {remaining(p.remainingAfterApproval)}
                      {p.sufficient === false && <span className="badge badge-inactive">not enough</span>}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {validation && !validation.valid && (
        <p className="form-error" role="alert">Approving will be refused: {validation.message}</p>
      )}
      {validation?.valid && <p className="hint">Entitlement and blackout checks passed.</p>}
    </>
  );
}

function remaining(value: EntitlementPeriod["remainingFteDays"]): string {
  return value === null ? "no entitlement" : String(Number(value));
}

function CapacityPanel({ detail }: { detail: ApprovalDetail }) {
  if (detail.capacity === null) {
    return <p className="notice">The employee has no team, so there is no team capacity to check.</p>;
  }
  const critical = detail.capacity.filter((c) => c.belowMinimumIfApproved);
  const approved = detail.status === "APPROVED";
  return (
    <>
      <h3>Team capacity in this period</h3>
      {detail.capacity.length === 0 ? (
        <p className="empty">No working days in this period.</p>
      ) : (
        <>
          {!approved && critical.length > 0 && (
            <p className="form-error" role="alert">
              If approved, the team is below its minimum capacity on {critical.length} working day(s).
            </p>
          )}
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th className="num">Minimum (FTE)</th>
                  <th className="num">Available now</th>
                  <th className="num">{approved ? "Available" : "If approved"}</th>
                </tr>
              </thead>
              <tbody>
                {detail.capacity.map((c) => (
                  <tr key={c.date}>
                    <td>{formatDate(c.date)}</td>
                    <td className="num">{Number(c.minRequiredFte)}</td>
                    <td className="num">{Number(c.availableFte)}</td>
                    <td className="num">
                      {Number(c.availableIfApprovedFte)}
                      {c.belowMinimumIfApproved && <span className="badge badge-inactive">below minimum</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}

function DecisionForm({ detail, onDecided }: { detail: ApprovalDetail; onDecided: (message: string) => void }) {
  const [substitute, setSubstitute] = useState(KEEP);
  const [comment, setComment] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [error, setError] = useState("");
  const [reasonError, setReasonError] = useState("");

  const label = `${detail.employeeName}'s request (${formatDate(detail.startDate)} – ${formatDate(detail.endDate)})`;

  async function approve(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy("approve");
    try {
      await approveRequest(detail.id, {
        comment: comment.trim() || null,
        // AP-04: only send the substitute when the approver changed it
        ...(substitute === KEEP ? {} : { substituteEmployeeId: substitute === "" ? null : Number(substitute) }),
      });
      onDecided(`${label} was approved.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not approve the request.");
      setBusy(null);
    }
  }

  async function reject(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (!reason.trim()) {
      setReasonError("Please give a reason for the rejection.");
      return;
    }
    setReasonError("");
    setBusy("reject");
    try {
      await rejectRequest(detail.id, reason.trim());
      onDecided(`${label} was rejected.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reject the request.");
      setBusy(null);
    }
  }

  return (
    <>
      <h3>Decide</h3>
      {error && <p className="form-error" role="alert">{error}</p>}
      {detail.substituteAvailable === false && substitute === KEEP && (
        <p className="notice">
          {detail.substituteName} is absent in this period. Choose another substitute to approve, or reject the request.
        </p>
      )}

      <form className="team-card" onSubmit={approve} aria-label="Approve">
        <div className="field">
          <label htmlFor="substitute">Substitute</label>
          <select id="substitute" value={substitute} onChange={(e) => setSubstitute(e.target.value)}>
            <option value={KEEP}>
              Keep: {detail.substituteName ?? "no substitute"}
              {detail.substituteAvailable === false ? " (absent then)" : ""}
            </option>
            {!detail.requiresSubstitute && detail.substituteEmployeeId !== null && <option value="">No substitute</option>}
            {detail.substituteOptions
              .filter((o) => o.employeeId !== detail.substituteEmployeeId)
              .map((o) => (
                <option key={o.employeeId} value={o.employeeId} disabled={!o.available}>
                  {o.name}
                  {!o.available ? " (absent then)" : o.hasPendingAbsence ? " (has a pending request then)" : ""}
                </option>
              ))}
          </select>
          <p className="hint">Only active colleagues of the same team who are not absent in this period.</p>
        </div>
        <div className="field">
          <label htmlFor="approve-comment">Note to the employee (optional)</label>
          <textarea id="approve-comment" value={comment} maxLength={1000} onChange={(e) => setComment(e.target.value)} />
        </div>
        <div className="actions">
          <button type="submit" className="primary" disabled={busy !== null}>
            {busy === "approve" ? "Approving…" : "Approve"}
          </button>
        </div>
      </form>

      <form className="team-card" onSubmit={reject} aria-label="Reject" noValidate>
        <div className="field">
          <label htmlFor="reject-reason">Reason for rejection</label>
          <textarea
            id="reject-reason"
            value={reason}
            maxLength={1000}
            aria-invalid={reasonError ? "true" : undefined}
            onChange={(e) => setReason(e.target.value)}
          />
          {reasonError && <p className="field-error">{reasonError}</p>}
        </div>
        <div className="actions">
          <button type="submit" disabled={busy !== null}>
            {busy === "reject" ? "Rejecting…" : "Reject"}
          </button>
        </div>
      </form>
    </>
  );
}
