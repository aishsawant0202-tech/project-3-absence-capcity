/** US-S3-01/02/03: Team Lead requests external experts from Group 6. The API is mocked. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as expertsApi from "../api/externalExperts";
import type { ExternalExpert, ExternalExpertRequest } from "../api/externalExperts";
import * as teamsApi from "../api/teams";
import * as capacityApi from "../api/capacity";
import { ApiError } from "../api/client";
import ExternalExpertsPage, { largestGap } from "./ExternalExpertsPage";

vi.mock("../api/externalExperts");
vi.mock("../api/teams");
vi.mock("../api/capacity");

const LEAD = { role: "TEAM_LEAD" as const, employeeId: 7 };
const TEAM = { id: 3, name: "Finance", teamLeadEmployeeId: 7, status: "ACTIVE" } as unknown as teamsApi.Team;

const ROW: ExternalExpertRequest = {
  id: 1, teamId: 3, gapReference: "g3-gap-ab12", positionNo: 1, sourceReference: "g3-gap-ab12-1",
  roleId: "role-java", roleName: "Java Developer", seniorityLevel: "SENIOR",
  startDate: "2027-03-01", endDate: "2027-03-31", fte: "1.00", volumePersonDays: "22.00",
  responseDeadline: "2027-02-10", status: "DRAFT", group6RequestId: "abc", lastError: null,
  rejectionReason: null, statusCheckedAt: null,
  createdAt: "2026-12-26T10:00:00Z", updatedAt: "2026-12-26T10:00:00Z",
};

const EXPERT: ExternalExpert = {
  id: 1, teamId: 3, requestId: 1, group6RequestId: "abc", orderId: "ord-1", expertId: "exp-42",
  roleId: "role-java", roleName: "Java Developer", seniorityLevel: "SENIOR",
  startDate: "2027-03-01", endDate: "2027-03-31", fte: "1.00", status: "ACTIVE",
  lastEventType: "ExternalExpertSelected", updatedAt: "2026-12-30T10:00:00Z",
};

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(teamsApi.listTeams).mockResolvedValue([TEAM]);
  vi.mocked(expertsApi.getGroup6Catalogue).mockResolvedValue({
    categories: [{ id: "c1", name: "Development", roles: [{ id: "role-java", name: "Java Developer" }] }],
  });
});

describe("largestGap", () => {
  it("rounds the worst shortage up to 0.5 FTE", () => {
    expect(largestGap([0.5, -0.3, -1.2])).toBe(1.5);
    expect(largestGap([0, 1])).toBe(0);
  });
});

describe("ExternalExpertsPage", () => {
  it("lists the team's requests with readable status", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([
      ROW,
      { ...ROW, id: 2, positionNo: 2, sourceReference: "g3-gap-ab12-2", fte: "0.50", status: "NOT_SENT",
        group6RequestId: null, lastError: "Group 6 cannot be reached at the moment." },
    ]);
    render(<ExternalExpertsPage user={LEAD} />);

    expect(await screen.findByText("g3-gap-ab12-1")).toBeInTheDocument();
    expect(screen.getByText("Received by Group 6")).toBeInTheDocument();
    expect(screen.getByText("0.5 (part-time)")).toBeInTheDocument();
    expect(screen.getByText("Group 6 cannot be reached at the moment.")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Send again" })).toHaveLength(1);
  });

  it("sends a request with the chosen role and gap", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([]);
    vi.mocked(expertsApi.createExternalExpertRequests).mockResolvedValue([ROW]);
    const { container } = render(<ExternalExpertsPage user={LEAD} />);

    await screen.findByText("No external experts requested yet.");
    const dates = container.querySelectorAll('input[type="date"]');
    await userEvent.type(dates[0] as HTMLInputElement, "2027-03-01");
    await userEvent.type(dates[1] as HTMLInputElement, "2027-03-31");
    await userEvent.type(dates[2] as HTMLInputElement, "2027-02-10");
    await userEvent.selectOptions(screen.getByLabelText("Role (from Group 6)"), "role-java");
    await userEvent.selectOptions(screen.getByLabelText("Missing capacity (FTE)"), "1.5");
    await userEvent.click(screen.getByRole("button", { name: "Request external expert" }));

    expect(expertsApi.createExternalExpertRequests).toHaveBeenCalledWith(3, {
      roleId: "role-java", roleName: "Java Developer", seniorityLevel: "SENIOR",
      startDate: "2027-03-01", endDate: "2027-03-31", fte: 1.5, responseDeadline: "2027-02-10",
    });
    expect(await screen.findByText("1 request(s) sent to Group 6.")).toBeInTheDocument();
  });

  it("suggests the FTE from the capacity gap", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([]);
    vi.mocked(capacityApi.getEmployeeCapacityForecast).mockResolvedValue({
      dailyCapacity: [{ capacityGapFte: -0.5 }, { capacityGapFte: -1.5 }],
    } as unknown as capacityApi.EmployeeCapacityForecast);
    const { container } = render(<ExternalExpertsPage user={LEAD} />);

    await screen.findByText("No external experts requested yet.");
    const dates = container.querySelectorAll('input[type="date"]');
    await userEvent.type(dates[0] as HTMLInputElement, "2027-03-01");
    await userEvent.type(dates[1] as HTMLInputElement, "2027-03-31");
    await userEvent.click(screen.getByRole("button", { name: "Check capacity gap" }));

    expect(await screen.findByText(/Largest gap in this period: 1.5 FTE/)).toBeInTheDocument();
    expect(screen.getByLabelText("Missing capacity (FTE)")).toHaveValue("1.5");
  });

  it("lets the lead type a roleId when Group 6's catalogue is down", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([]);
    vi.mocked(expertsApi.getGroup6Catalogue).mockRejectedValue(
      new ApiError(503, "GROUP6_UNAVAILABLE", "The connection to Group 6 is not configured yet."),
    );
    render(<ExternalExpertsPage user={LEAD} />);

    expect(await screen.findByPlaceholderText("roleId from Group 6")).toBeInTheDocument();
    expect(screen.getByText(/not configured yet/)).toBeInTheDocument();
  });

  it("sends a NOT_SENT request again", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([
      { ...ROW, status: "NOT_SENT", group6RequestId: null, lastError: "Group 6 cannot be reached at the moment." },
    ]);
    vi.mocked(expertsApi.retryExternalExpertRequest).mockResolvedValue(ROW);
    render(<ExternalExpertsPage user={LEAD} />);

    await userEvent.click(await screen.findByRole("button", { name: "Send again" }));

    expect(expertsApi.retryExternalExpertRequest).toHaveBeenCalledWith(1);
    expect(await screen.findByText("Request sent to Group 6.")).toBeInTheDocument();
  });

  it("gets the current status from Group 6 and shows a rejection reason", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([ROW]);
    vi.mocked(expertsApi.refreshExternalExpertStatuses).mockResolvedValue({
      checked: 1, changed: 1, failed: 0, message: null,
      requests: [{ ...ROW, status: "REJECTED", rejectionReason: "No budget",
        statusCheckedAt: "2026-12-27T09:00:00Z" }],
    });
    render(<ExternalExpertsPage user={LEAD} />);

    await userEvent.click(await screen.findByRole("button", { name: "Refresh status from Group 6" }));

    expect(expertsApi.refreshExternalExpertStatuses).toHaveBeenCalledWith(3);
    expect(await screen.findByText("Checked 1 request(s) at Group 6, 1 changed.")).toBeInTheDocument();
    expect(screen.getByText("Rejected")).toHaveClass("badge-inactive");
    expect(screen.getByText("Reason: No budget")).toBeInTheDocument();
  });

  it("tells the lead when Group 6 could not be asked", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([ROW]);
    vi.mocked(expertsApi.refreshExternalExpertStatuses).mockResolvedValue({
      checked: 1, changed: 0, failed: 1, message: "Group 6 cannot be reached at the moment.", requests: [ROW],
    });
    render(<ExternalExpertsPage user={LEAD} />);

    await userEvent.click(await screen.findByRole("button", { name: "Refresh status from Group 6" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not check 1 request(s): Group 6 cannot be reached");
    expect(screen.getByText("Received by Group 6")).toBeInTheDocument();
  });

  it("gets the selected expert from Group 6 and shows it", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([ROW]);
    vi.mocked(expertsApi.listExternalExperts).mockResolvedValueOnce([]).mockResolvedValue([EXPERT]);
    vi.mocked(expertsApi.syncGroup6Events).mockResolvedValue({
      received: 1, applied: 1, ignored: 0, duplicates: 0, message: null,
    });
    render(<ExternalExpertsPage user={LEAD} />);

    expect(await screen.findByText("No expert selected by Group 6 yet.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Get expert updates from Group 6" }));

    expect(expertsApi.syncGroup6Events).toHaveBeenCalled();
    expect(await screen.findByText("1 expert update(s) from Group 6 applied.")).toBeInTheDocument();
    expect(screen.getByText("exp-42")).toBeInTheDocument();
    expect(screen.getByText("Working in the team")).toBeInTheDocument();
    expect(screen.getByText("Experts from Group 6 (1)")).toBeInTheDocument();
  });

  it("tells the lead when the events could not be read", async () => {
    vi.mocked(expertsApi.listExternalExpertRequests).mockResolvedValue([ROW]);
    vi.mocked(expertsApi.listExternalExperts).mockResolvedValue([]);
    vi.mocked(expertsApi.syncGroup6Events).mockResolvedValue({
      received: 0, applied: 0, ignored: 0, duplicates: 0,
      message: "The connection to Group 6 is not configured yet.",
    });
    render(<ExternalExpertsPage user={LEAD} />);

    await userEvent.click(await screen.findByRole("button", { name: "Get expert updates from Group 6" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not get the updates from Group 6: The connection to Group 6 is not configured yet.");
  });
});