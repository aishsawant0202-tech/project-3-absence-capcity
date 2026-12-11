
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import {
  AbsenceRequest,
  AbsenceType,
  listAbsenceTypes,
  listMyAbsences,
  createAbsence,
  updateAbsence,
  cancelAbsence,
} from "../api/absences";
import { getEmployee, listEmployees, fullName } from "../api/employees";
import type { Employee } from "../api/employees";
import { listApprovalHistory } from "../api/approvals";
import type { ApprovalHistoryItem } from "../api/approvals";

interface AbsencesPageProps {
  employeeId: number;
}

export default function AbsencesPage({ employeeId }: AbsencesPageProps) {
  const [requests, setRequests] = useState<AbsenceRequest[]>([]);
  const [absenceTypes, setAbsenceTypes] = useState<AbsenceType[]>([]);
  const [currentEmployee, setCurrentEmployee] = useState<Employee | null>(null);
  const [employees, setEmployees] = useState<Employee[]>([]);
  // Approval decisions on my requests (Member 3), by request id: shows who decided and the rejection reason
  const [decisions, setDecisions] = useState<Record<number, ApprovalHistoryItem>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [selectedAbsenceTypeId, setSelectedAbsenceTypeId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [employeeComment, setEmployeeComment] = useState("");
  const [selectedSubstituteEmployeeId, setSelectedSubstituteEmployeeId] =
  useState("");

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [formSuccess, setFormSuccess] = useState("");

  const [editingRequestId, setEditingRequestId] = useState<number | null>(
    null
  );
  const [isUpdating, setIsUpdating] = useState(false);
  const [isCancelling, setIsCancelling] = useState<number | null>(null);

  // Load absence requests, absence types, and employee information.
  const load = useCallback(async () => {
  setLoading(true);
  setError("");

  try {
    const [
      loadedRequests,
      loadedTypes,
      loadedCurrentEmployee,
      loadedEmployees,
    ] = await Promise.all([
      listMyAbsences(),
      listAbsenceTypes(),
      getEmployee(employeeId),
      listEmployees({ status: "ACTIVE" }),
    ]);

    setRequests(loadedRequests);
    setAbsenceTypes(loadedTypes);
    setCurrentEmployee(loadedCurrentEmployee);
    setEmployees(loadedEmployees);

    // Separate from the rest: if the history cannot be loaded, the requests are still shown
    const history = await listApprovalHistory().catch(() => [] as ApprovalHistoryItem[]);
    setDecisions(
      Object.fromEntries(
        history
          .filter((item) => item.employeeId === employeeId) // leads / HR also get other people's decisions
          .map((item) => [item.absenceRequestId, item])
      )
    );
  } catch (err) {
    setError(
      err instanceof ApiError
        ? err.message
        : "Could not load your absence requests."
    );
  } finally {
    setLoading(false);
  }
}, [employeeId]);

 const eligibleSubstitutes = employees.filter(
  (employee) =>
    employee.id !== employeeId &&
    employee.teamId !== null &&
    employee.teamId === currentEmployee?.teamId &&
    employee.status === "ACTIVE"
);


  // Reset the form.
  const resetForm = () => {
    setEditingRequestId(null);
    setSelectedAbsenceTypeId("");
    setStartDate("");
    setEndDate("");
    setEmployeeComment("");
    setFormError("");
    setSelectedSubstituteEmployeeId("");
  };

  // Create a new absence request.
  const handleCreateAbsence = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    setFormError("");
    setFormSuccess("");

    if (!selectedAbsenceTypeId || !startDate || !endDate) {
      setFormError("Please select an absence type and both dates.");
      return;
    }

    if (endDate < startDate) {
      setFormError("End date cannot be before the start date.");
      return;
    }

    setIsSubmitting(true);

    try {
      await createAbsence({
       absenceTypeId: Number(selectedAbsenceTypeId),
      startDate,
      endDate,
      substituteEmployeeId: selectedSubstituteEmployeeId
        ? Number(selectedSubstituteEmployeeId)
        : null,
      employeeComment: employeeComment.trim() || null,
      });

      setFormSuccess(
        "Your absence request was submitted successfully."
      );

      resetForm();
      setShowCreateForm(false);

      await load();
    } catch (err) {
      setFormError(
        err instanceof ApiError
          ? err.message
          : "Could not submit your absence request."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  // Open the form with an existing request's details.
const handleEditClick = (request: AbsenceRequest) => {
  setEditingRequestId(request.id);
  setSelectedAbsenceTypeId(String(request.absenceTypeId));
  setStartDate(request.startDate);
  setEndDate(request.endDate);
  setEmployeeComment(request.employeeComment || "");
  setSelectedSubstituteEmployeeId(
    request.substituteEmployeeId
      ? String(request.substituteEmployeeId)
      : ""
  );

  setFormError("");
  setFormSuccess("");
  setShowCreateForm(true);
};

  // Update an existing pending request.
  const handleUpdateAbsence = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    if (editingRequestId === null) return;

    setFormError("");
    setFormSuccess("");

    if (!selectedAbsenceTypeId || !startDate || !endDate) {
      setFormError("Please select an absence type and both dates.");
      return;
    }

    if (endDate < startDate) {
      setFormError("End date cannot be before the start date.");
      return;
    }

    setIsUpdating(true);

    try {
      await updateAbsence(editingRequestId, {
  absenceTypeId: Number(selectedAbsenceTypeId),
  startDate,
  endDate,
  substituteEmployeeId: selectedSubstituteEmployeeId
    ? Number(selectedSubstituteEmployeeId)
    : null,
  employeeComment: employeeComment.trim() || null,
});

      setFormSuccess(
        "Your absence request was updated successfully."
      );

      resetForm();
      setShowCreateForm(false);

      await load();
    } catch (err) {
      setFormError(
        err instanceof ApiError
          ? err.message
          : "Could not update your absence request."
      );
    } finally {
      setIsUpdating(false);
    }
  };

  // Cancel an existing pending request.
  const handleCancelAbsence = async (requestId: number) => {
    const confirmed = window.confirm(
      "Are you sure you want to cancel this absence request?"
    );

    if (!confirmed) return;

    setIsCancelling(requestId);
    setFormError("");
    setFormSuccess("");
    setError("");

    try {
      await cancelAbsence(requestId);

      setFormSuccess(
        "Your absence request was cancelled successfully."
      );

      await load();
    } catch (err) {
      setFormError(
        err instanceof ApiError
          ? err.message
          : "Could not cancel your absence request."
      );
    } finally {
      setIsCancelling(null);
    }
  };

  useEffect(() => {
    void load();
  }, [load]);

  // Loading state.
  if (loading) {
    return (
      <section className="absences-page">
        <h2>My absences</h2>
        <p className="hint" role="status">
          Loading your absence requests...
        </p>
      </section>
    );
  }

  // Error state.
  if (error) {
    return (
      <section className="absences-page">
        <h2>My absences</h2>

        <div className="form-error" role="alert">
          {error}
          <button
            type="button"
            className="primary"
            onClick={() => void load()}
          >
            Retry
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="absences-page">
      {/* Page heading */}
      <div className="absences-heading">
        <div>
          <h2>My Absences</h2>

          <p className="page-description">
            View and manage your absence requests in one place.
          </p>
        </div>

        <button
          type="button"
          className="primary"
          onClick={() => {
            if (showCreateForm) {
              resetForm();
            }

            setShowCreateForm(!showCreateForm);
            setFormError("");
            setFormSuccess("");
          }}
        >
          {showCreateForm
            ? "Close form"
            : "+ New absence request"}
        </button>
      </div>

      {/* Create or edit form */}
      {showCreateForm && (
        <form
          onSubmit={
            editingRequestId !== null
              ? handleUpdateAbsence
              : handleCreateAbsence
          }
          className="form absence-form-card"
        >
          <h3>
            {editingRequestId !== null
              ? "Edit absence request"
              : "Submit an absence request"}
          </h3>

          <div className="field">
            <label htmlFor="absenceType">
              Absence type
            </label>

            <select
              id="absenceType"
              value={selectedAbsenceTypeId}
             onChange={(event) => {
                   setSelectedAbsenceTypeId(event.target.value);
                   setSelectedSubstituteEmployeeId("");
                  }}
              required
            >
              <option value="">
                Select an absence type
              </option>

              {absenceTypes.map((type) => (
                <option key={type.id} value={type.id}>
                  {type.name}
                </option>
              ))}
            </select>
          </div>

          {absenceTypes.find(
  (type) => type.id === Number(selectedAbsenceTypeId)
)?.requiresSubstitute && (
  <div className="field">
    <label htmlFor="substituteEmployee">
      Substitute employee
    </label>

    <select
      id="substituteEmployee"
      value={selectedSubstituteEmployeeId}
      onChange={(event) =>
        setSelectedSubstituteEmployeeId(event.target.value)
      }
      required
    >
      <option value="">
        Select a substitute employee
      </option>

      {eligibleSubstitutes.map((employee) => (
        <option key={employee.id} value={employee.id}>
          {fullName(employee)}
        </option>
      ))}
    </select>

    {eligibleSubstitutes.length === 0 && (
      <p className="hint">
        No eligible substitute employees are available in your team.
      </p>
    )}
  </div>
)}

          <div className="form-row">
            <div className="field">
              <label htmlFor="startDate">
                Start date
              </label>

              <input
                id="startDate"
                type="date"
                value={startDate}
                onChange={(event) =>
                  setStartDate(event.target.value)
                }
                required
              />
            </div>

            <div className="field">
              <label htmlFor="endDate">
                End date
              </label>

              <input
                id="endDate"
                type="date"
                value={endDate}
                onChange={(event) =>
                  setEndDate(event.target.value)
                }
                min={startDate || undefined}
                required
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="employeeComment">
              Comment for your approver (optional)
            </label>

            <textarea
              id="employeeComment"
              value={employeeComment}
              onChange={(event) =>
                setEmployeeComment(event.target.value)
              }
              rows={3}
              placeholder="Add a comment if needed"
            />
          </div>

          {formError && (
            <div className="form-error" role="alert">
              {formError}
            </div>
          )}

          <div className="form-actions">
            <button
              type="submit"
              className="primary"
              disabled={isSubmitting || isUpdating}
            >
              {isUpdating
                ? "Updating..."
                : isSubmitting
                  ? "Submitting..."
                  : editingRequestId !== null
                    ? "Save changes"
                    : "Submit request"}
            </button>

            {editingRequestId !== null && (
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  resetForm();
                  setShowCreateForm(false);
                }}
              >
                Cancel editing
              </button>
            )}
          </div>
        </form>
      )}

      {/* Success message */}
      {formSuccess && (
        <div className="success" role="status">
          {formSuccess}
        </div>
      )}


      {/* Absence requests */}
      {requests.length === 0 ? (
        <div className="empty">
          <h3>No absence requests yet</h3>
          <p>
            You have not submitted any absence requests.
            Select "New absence request" to get started.
          </p>
        </div>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Absence type</th>
                <th>Start date</th>
                <th>End date</th>
                <th>Status</th>
                <th>My comment</th>
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>
              {requests.map((request) => {
                const type = absenceTypes.find(
                  (item) => item.id === request.absenceTypeId
                );

                return (
                  <tr key={request.id}>
                    <td>
                      <strong>
                        {type?.name ?? "Unknown"}
                      </strong>
                    </td>

                    <td>{request.startDate.split("-").reverse().join("-")}</td>
                    <td>{request.endDate.split("-").reverse().join("-")}</td>

                    <td>
                      <span
                        className={`status-badge status-${request.status.toLowerCase()}`}
                      >
                        {request.status}
                      </span>
                      {decisions[request.id] && (
                        <p className="hint">
                          by {decisions[request.id].approverName}
                          {decisions[request.id].rejectionReason &&
                            ` – Reason: ${decisions[request.id].rejectionReason}`}
                          {decisions[request.id].approverComment &&
                            ` – “${decisions[request.id].approverComment}”`}
                        </p>
                      )}
                    </td>

                    <td>
                      {request.employeeComment || "—"}
                    </td>

                    <td>
                      {request.status === "PENDING" ? (
                        <div className="request-actions">
                          <button
                            type="button"
                            className="secondary"
                            onClick={() =>
                              handleEditClick(request)
                            }
                          >
                            Edit
                          </button>

                          <button
                            type="button"
                            className="danger"
                            onClick={() =>
                              handleCancelAbsence(request.id)
                            }
                            disabled={
                              isCancelling === request.id
                            }
                          >
                            {isCancelling === request.id
                              ? "Cancelling..."
                              : "Cancel"}
                          </button>
                        </div>
                      ) : (
                        <span className="hint">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
