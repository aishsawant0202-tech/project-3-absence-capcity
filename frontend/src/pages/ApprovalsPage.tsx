/** AP-01 pending requests to decide, AP-05 recorded decisions. For Team Leads and HR Admin. */
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import { formatDate } from "../api/employees";
import {
  ApprovalHistoryItem,
  PendingApproval,
  listApprovalHistory,
  listPendingApprovals,
} from "../api/approvals";

interface Props {
  isHr: boolean; // HR Admin decides Team Leads' requests (and those without an active lead)
  message?: string; // e.g. "Request … was approved." after deciding on the detail page
  onOpen: (requestId: number) => void;
}

export default function ApprovalsPage({ isHr, message, onOpen }: Props) {
  const [pending, setPending] = useState<PendingApproval[]>([]);
  const [history, setHistory] = useState<ApprovalHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [p, h] = await Promise.all([listPendingApprovals(), listApprovalHistory()]);
      setPending(p);
      setHistory(h);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the approvals.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section className="approvals-page">
      <div className="page-head">
        <h2>Approvals</h2>
      </div>
      <p className="hint">
        {isHr
          ? "Requests of team leads, and of employees whose team has no active lead."
          : "Pending absence requests of your team. Your own requests are decided by HR Admin."}
      </p>

      {message && <p className="success" role="status">{message}</p>}

      {loading ? (
        <p className="hint" role="status">Loading approvals…</p>
      ) : error ? (
        <div className="form-error" role="alert">
          {error} <button onClick={load}>Retry</button>
        </div>
      ) : (
        <>
          <h3>Pending ({pending.length})</h3>
          {pending.length === 0 ? (
            <p className="empty">No pending requests.</p>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Type</th>
                    <th>From</th>
                    <th>To</th>
                    <th className="num">Working days</th>
                    <th>Substitute</th>
                    <th>Submitted</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {pending.map((p) => (
                    <tr key={p.id} className="clickable" onClick={() => onOpen(p.id)}>
                      <td>{p.employeeName}</td>
                      <td>{p.absenceTypeName}</td>
                      <td>{formatDate(p.startDate)}</td>
                      <td>{formatDate(p.endDate)}</td>
                      <td className="num">{p.workingDays}</td>
                      <td>{p.substituteName ?? "—"}</td>
                      <td>{formatDate(p.createdAt.slice(0, 10))}</td>
                      <td>
                        <button
                          onClick={(e) => {
                            e.stopPropagation(); // the row click would open it a second time
                            onOpen(p.id);
                          }}
                        >
                          Review
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h3>Decision history</h3>
          {history.length === 0 ? (
            <p className="empty">No decisions yet.</p>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Type</th>
                    <th>Period</th>
                    <th>Decision</th>
                    <th>By</th>
                    <th>On</th>
                    <th>Reason / comment</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((h) => (
                    <tr key={h.id}>
                      <td>{h.employeeName}</td>
                      <td>{h.absenceTypeName}</td>
                      <td>{formatDate(h.startDate)} – {formatDate(h.endDate)}</td>
                      <td>
                        <span className={`badge ${h.decision === "APPROVED" ? "" : "badge-inactive"}`}>{h.decision}</span>
                      </td>
                      <td>{h.approverName}</td>
                      <td>{formatDate(h.decidedAt.slice(0, 10))}</td>
                      <td>{h.rejectionReason ?? h.approverComment ?? "—"}</td>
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
