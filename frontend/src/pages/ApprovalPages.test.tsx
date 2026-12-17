/**
 * AP-01 – AP-05 Approval pages (frontend). The API is mocked; the backend rules (who decides,
 * 409 INVALID_STATUS, substitute checks) have their own tests in backend/tests/test_approvals.py.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import * as approvalsApi from "../api/approvals";
import type { ApprovalDetail, ApprovalHistoryItem, PendingApproval } from "../api/approvals";
import ApprovalDetailPage from "./ApprovalDetailPage";
import ApprovalsPage from "./ApprovalsPage";

vi.mock("../api/approvals");
const listPending = vi.mocked(approvalsApi.listPendingApprovals);
const listHistory = vi.mocked(approvalsApi.listApprovalHistory);
const getApproval = vi.mocked(approvalsApi.getApproval);
const approveRequest = vi.mocked(approvalsApi.approveRequest);
const rejectRequest = vi.mocked(approvalsApi.rejectRequest);

const PENDING: PendingApproval = {
  id: 5,
  employeeId: 11,
  employeeName: "Ben Klein",
  teamId: 1,
  teamName: "Development",
  absenceTypeId: 1,
  absenceTypeName: "Vacation",
  startDate: "2027-01-04",
  endDate: "2027-01-08",
  workingDays: 5,
  substituteEmployeeId: 12,
  substituteName: "Cara Schmidt",
  employeeComment: "Family trip",
  status: "PENDING",
  createdAt: "2026-12-01T10:00:00Z",
};

const HISTORY: ApprovalHistoryItem = {
  id: 1,
  absenceRequestId: 3,
  decision: "REJECTED",
  approverEmployeeId: 10,
  approverName: "Ada Weber",
  rejectionReason: "Release week",
  approverComment: null,
  previousSubstituteEmployeeId: null,
  finalSubstituteEmployeeId: null,
  decidedAt: "2026-12-02T09:00:00Z",
  employeeId: 11,
  employeeName: "Ben Klein",
  absenceTypeName: "Vacation",
  startDate: "2026-12-14",
  endDate: "2026-12-15",
  status: "REJECTED",
};

function detail(overrides: Partial<ApprovalDetail> = {}): ApprovalDetail {
  return {
    ...PENDING,
    requiresSubstitute: false,
    substituteAvailable: true,
    canDecide: true,
    decision: null,
    capacity: [
      { date: "2027-01-04", minRequiredFte: 2, availableFte: 2, availableIfApprovedFte: 1, belowMinimumIfApproved: true },
      { date: "2027-01-05", minRequiredFte: 2, availableFte: 3, availableIfApprovedFte: 2, belowMinimumIfApproved: false },
    ],
    entitlement: {
      deductsEntitlement: true,
      periods: [{ leavePeriod: 2027, workingDays: 5, remainingFteDays: "30.0", remainingAfterApproval: "25.0", sufficient: true }],
    },
    validation: { valid: true, code: null, message: null },
    substituteOptions: [
      { employeeId: 12, name: "Cara Schmidt", available: true, hasPendingAbsence: false },
      { employeeId: 13, name: "Dan Busy", available: false, hasPendingAbsence: false },
      { employeeId: 14, name: "Eva Maybe", available: true, hasPendingAbsence: true },
    ],
    ...overrides,
  };
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe("ApprovalsPage", () => {
  function renderList(props: Partial<Parameters<typeof ApprovalsPage>[0]> = {}) {
    const onOpen = vi.fn();
    render(<ApprovalsPage isHr={false} onOpen={onOpen} {...props} />);
    return { onOpen };
  }

  it("lists pending requests and the decision history", async () => {
    listPending.mockResolvedValue([PENDING]);
    listHistory.mockResolvedValue([HISTORY]);
    renderList();

    expect(await screen.findByText("Pending (1)")).toBeInTheDocument();
    expect(screen.getAllByText("Ben Klein")).toHaveLength(2);
    expect(screen.getByText("04.01.2027")).toBeInTheDocument();
    expect(screen.getByText("Cara Schmidt")).toBeInTheDocument();
    expect(screen.getByText("Release week")).toBeInTheDocument();
    expect(screen.getByText("REJECTED")).toHaveClass("badge-inactive");
  });

  it("shows empty states", async () => {
    listPending.mockResolvedValue([]);
    listHistory.mockResolvedValue([]);
    renderList({ isHr: true });

    expect(await screen.findByText("No pending requests.")).toBeInTheDocument();
    expect(screen.getByText("No decisions yet.")).toBeInTheDocument();
    expect(screen.getByText(/Requests of team leads/)).toBeInTheDocument();
  });

  it("opens a request once from the Review button", async () => {
    listPending.mockResolvedValue([PENDING]);
    listHistory.mockResolvedValue([]);
    const { onOpen } = renderList();

    await userEvent.click(await screen.findByRole("button", { name: "Review" }));

    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onOpen).toHaveBeenCalledWith(5);
  });

  it("shows the server error and loads again on Retry", async () => {
    listPending.mockRejectedValueOnce(new ApiError(403, "FORBIDDEN", "Not allowed.")).mockResolvedValueOnce([]);
    listHistory.mockResolvedValue([]);
    renderList();

    expect(await screen.findByRole("alert")).toHaveTextContent("Not allowed.");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("No pending requests.")).toBeInTheDocument();
  });

  it("shows the message after a decision", async () => {
    listPending.mockResolvedValue([]);
    listHistory.mockResolvedValue([]);
    renderList({ message: "Ben Klein's request was approved." });

    expect(await screen.findByText("Ben Klein's request was approved.")).toBeInTheDocument();
  });
});

describe("ApprovalDetailPage", () => {
  function renderDetail(path = "/approvals/5") {
    const onDecided = vi.fn();
    render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/approvals/:requestId" element={<ApprovalDetailPage onDecided={onDecided} />} />
        </Routes>
      </MemoryRouter>,
    );
    return { onDecided };
  }

  it("shows the request with its capacity impact", async () => {
    getApproval.mockResolvedValue(detail());
    renderDetail();

    expect(await screen.findByText("Ben Klein: Vacation")).toBeInTheDocument();
    expect(screen.getByText("04.01.2027 – 08.01.2027 (5 working days)")).toBeInTheDocument();
    expect(screen.getByText("Employee's comment")).toBeInTheDocument();
    expect(screen.getByText("Family trip")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("below its minimum capacity on 1 working day(s)");
    expect(screen.getByText("below minimum")).toBeInTheDocument();
  });

  it("shows the remaining entitlement before and after approval", async () => {
    getApproval.mockResolvedValue(detail());
    renderDetail();

    expect(await screen.findByRole("heading", { name: "Entitlement" })).toBeInTheDocument();
    expect(screen.getByText("Remaining if approved")).toBeInTheDocument();
    expect(screen.getByText("30")).toBeInTheDocument();
    expect(screen.getByText("25")).toBeInTheDocument();
    expect(screen.getByText("Entitlement and blackout checks passed.")).toBeInTheDocument();
    expect(screen.queryByText(/once Entitlement Management/)).not.toBeInTheDocument();
  });

  it("warns when the entitlement is not enough or missing", async () => {
    getApproval.mockResolvedValue(detail({
      entitlement: {
        deductsEntitlement: true,
        periods: [{ leavePeriod: 2027, workingDays: 5, remainingFteDays: null, remainingAfterApproval: null, sufficient: false }],
      },
      validation: { valid: false, code: "NO_ENTITLEMENT", message: "No entitlement for Vacation in 2027" },
    }));
    renderDetail();

    expect(await screen.findAllByText("no entitlement")).toHaveLength(2);
    expect(screen.getByText("not enough")).toBeInTheDocument();
    expect(screen.getByText(/Approving will be refused: No entitlement for Vacation in 2027/)).toBeInTheDocument();
  });

  it("says so when the absence type does not use the annual leave", async () => {
    getApproval.mockResolvedValue(detail({
      entitlement: { deductsEntitlement: false, periods: [] },
    }));
    renderDetail();

    expect(await screen.findByText("This absence type does not use the annual leave.")).toBeInTheDocument();
  });

  it("approves with a comment and keeps the substitute", async () => {
    getApproval.mockResolvedValue(detail());
    approveRequest.mockResolvedValue({} as never);
    const { onDecided } = renderDetail();

    await userEvent.type(await screen.findByLabelText("Note to the employee (optional)"), "Enjoy");
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));

    expect(approveRequest).toHaveBeenCalledWith(5, { comment: "Enjoy" });
    expect(onDecided).toHaveBeenCalledWith("Ben Klein's request (04.01.2027 – 08.01.2027) was approved.");
  });

  it("approves with another substitute; absent colleagues cannot be chosen", async () => {
    getApproval.mockResolvedValue(detail());
    approveRequest.mockResolvedValue({} as never);
    renderDetail();

    const select = await screen.findByLabelText("Substitute");
    expect(screen.getByRole("option", { name: "Dan Busy (absent then)" })).toBeDisabled();
    expect(screen.getByRole("option", { name: "Eva Maybe (has a pending request then)" })).toBeEnabled();
    await userEvent.selectOptions(select, "14");
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));

    expect(approveRequest).toHaveBeenCalledWith(5, { comment: null, substituteEmployeeId: 14 });
  });

  it("warns when the requested substitute is absent", async () => {
    getApproval.mockResolvedValue(detail({ substituteAvailable: false }));
    renderDetail();

    expect(await screen.findByText("absent in this period")).toBeInTheDocument();
    expect(screen.getByText(/Cara Schmidt is absent in this period\. Choose another substitute/)).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Keep: Cara Schmidt (absent then)" })).toBeInTheDocument();
  });

  it("requires a reason to reject", async () => {
    getApproval.mockResolvedValue(detail());
    rejectRequest.mockResolvedValue({} as never);
    const { onDecided } = renderDetail();

    await userEvent.click(await screen.findByRole("button", { name: "Reject" }));
    expect(screen.getByText("Please give a reason for the rejection.")).toBeInTheDocument();
    expect(rejectRequest).not.toHaveBeenCalled();

    await userEvent.type(screen.getByLabelText("Reason for rejection"), " Release week ");
    await userEvent.click(screen.getByRole("button", { name: "Reject" }));

    expect(rejectRequest).toHaveBeenCalledWith(5, "Release week");
    expect(onDecided).toHaveBeenCalledWith("Ben Klein's request (04.01.2027 – 08.01.2027) was rejected.");
  });

  it("shows the server error when the request was decided meanwhile", async () => {
    getApproval.mockResolvedValue(detail());
    approveRequest.mockRejectedValue(new ApiError(409, "INVALID_STATUS", "This request has already been decided."));
    const { onDecided } = renderDetail();

    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));

    expect(await screen.findByText("This request has already been decided.")).toBeInTheDocument();
    expect(onDecided).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Approve" })).toBeEnabled();
  });

  it("shows a decided request without decision buttons", async () => {
    getApproval.mockResolvedValue(detail({
      status: "REJECTED",
      canDecide: false,
      decision: { ...HISTORY, absenceRequestId: 5 },
    }));
    renderDetail();

    expect(await screen.findByRole("heading", { name: "Decision" })).toBeInTheDocument();
    expect(screen.getByText("Ada Weber")).toBeInTheDocument();
    expect(screen.getByText("Release week")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  });

  it("says when the employee has no team", async () => {
    getApproval.mockResolvedValue(detail({ capacity: null, teamName: null }));
    renderDetail();

    expect(await screen.findByText(/has no team, so there is no team capacity/)).toBeInTheDocument();
  });

  it("shows not found for an unknown id", async () => {
    getApproval.mockRejectedValue(new ApiError(404, "NOT_FOUND", "Absence request not found."));
    renderDetail("/approvals/999");

    expect(await screen.findByText("Request not found")).toBeInTheDocument();
  });
});
