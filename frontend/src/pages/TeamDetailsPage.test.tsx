/**
 * TM-03 Team details, TM-06 change lead, TM-08 close / reopen a team (frontend).
 * The API is mocked; the backend rules (409s, roles) have their own tests in backend/tests.
 */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, Role } from "../api/client";
import * as employeesApi from "../api/employees";
import * as teamsApi from "../api/teams";
import { LEAD, MEMBER, employee, team } from "../test/teamData";
import TeamDetailsPage from "./TeamDetailsPage";

vi.mock("../api/teams");
vi.mock("../api/employees", async (importOriginal) => ({
  ...(await importOriginal<typeof employeesApi>()), // keep fullName()
  listEmployees: vi.fn(),
}));
const getTeam = vi.mocked(teamsApi.getTeam);
const listTeamMembers = vi.mocked(teamsApi.listTeamMembers);
const setTeamStatus = vi.mocked(teamsApi.setTeamStatus);
const assignTeamLead = vi.mocked(teamsApi.assignTeamLead);
const listEmployees = vi.mocked(employeesApi.listEmployees);

const HR = { role: "HR_ADMIN" as Role, employeeId: 1 };
const THE_LEAD = { role: "TEAM_LEAD" as Role, employeeId: 10 };
const OTHER_LEAD = { role: "TEAM_LEAD" as Role, employeeId: 99 };
const MEMBER_USER = { role: "EMPLOYEE" as Role, employeeId: 11 };

function renderPage(user: { role: Role; employeeId: number }, path = "/teams/1") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/teams/:teamId" element={<TeamDetailsPage user={user} />} />
      </Routes>
    </MemoryRouter>,
  );
}

function confirmWith(answer: boolean) {
  return vi.spyOn(window, "confirm").mockReturnValue(answer);
}

beforeEach(() => {
  vi.resetAllMocks();
  getTeam.mockResolvedValue(team());
  listTeamMembers.mockResolvedValue([LEAD, MEMBER]);
});

describe("TeamDetailsPage – details (TM-03)", () => {
  it("shows team data, lead and members with the lead badge", async () => {
    renderPage(HR);

    expect(await screen.findByRole("heading", { name: "Development" })).toBeInTheDocument();
    expect(screen.getByText("3 FTE")).toBeInTheDocument();
    expect(screen.getByText("Builds the product")).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Lead")).toBeInTheDocument();
    expect(within(table).getByText("Ben Klein")).toBeInTheDocument();
    expect(within(table).getByText("Developer")).toBeInTheDocument();
  });

  it("shows only names to ordinary members", async () => {
    listTeamMembers.mockResolvedValue([{ id: 10, name: "Ada Weber" }, { id: 11, name: "Ben Klein" }]);
    renderPage(MEMBER_USER);

    await screen.findByText("Ben Klein");
    expect(screen.queryByRole("columnheader", { name: "Job title" })).not.toBeInTheDocument();
  });

  it("shows the 403 message instead of members for outsiders", async () => {
    listTeamMembers.mockRejectedValue(new ApiError(403, "FORBIDDEN", "Only members of this team and HR Admin can see its members."));
    renderPage({ role: "EMPLOYEE", employeeId: 50 });

    expect(await screen.findByText("Only members of this team and HR Admin can see its members.")).toBeInTheDocument();
    expect(screen.getByText("Employee #10")).toBeInTheDocument(); // lead name unknown -> id
  });

  it("shows Team not found for an unknown id", async () => {
    getTeam.mockRejectedValue(new ApiError(404, "NOT_FOUND", "Team not found."));
    renderPage(HR, "/teams/999");

    expect(await screen.findByRole("heading", { name: "Team not found" })).toBeInTheDocument();
  });

  it("shows Team not found for a non-numeric id without calling the API", async () => {
    renderPage(HR, "/teams/abc");

    expect(await screen.findByRole("heading", { name: "Team not found" })).toBeInTheDocument();
    expect(getTeam).not.toHaveBeenCalled();
  });

  it("shows No team lead for a team without lead", async () => {
    getTeam.mockResolvedValue(team({ teamLeadEmployeeId: null, status: "INACTIVE" }));
    renderPage(HR);

    expect(await screen.findByText("No team lead")).toBeInTheDocument();
  });
});

describe("TeamDetailsPage – actions per role", () => {
  it("lead of this team: Edit only, no status or lead change", async () => {
    renderPage(THE_LEAD);
    await screen.findByRole("heading", { name: "Development" });

    expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute("href", "/teams/1/edit");
    expect(screen.queryByRole("button", { name: "Deactivate" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Change team lead" })).not.toBeInTheDocument();
  });

  it("HR Admin: Deactivate and Change team lead, no Edit", async () => {
    renderPage(HR);
    await screen.findByRole("heading", { name: "Development" });

    expect(screen.getByRole("button", { name: "Deactivate" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Change team lead" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
  });

  it.each([["other lead", OTHER_LEAD], ["member", MEMBER_USER]])("%s: no actions", async (_, user) => {
    renderPage(user);
    await screen.findByRole("heading", { name: "Development" });

    expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Deactivate|Activate|Change team lead/ })).not.toBeInTheDocument();
  });
});

describe("TeamDetailsPage – close / reopen (TM-08)", () => {
  it("asks first, warns about members and the lead, then deactivates", async () => {
    const confirm = confirmWith(true);
    setTeamStatus.mockResolvedValue(team({ status: "INACTIVE", teamLeadEmployeeId: null }));
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Deactivate" }));

    const question = confirm.mock.calls[0][0];
    expect(question).toContain("Move all other active members to their new teams first.");
    expect(question).toContain("Ada Weber will no longer be team lead");
    expect(setTeamStatus).toHaveBeenCalledWith(1, "INACTIVE");
    expect(await screen.findByText("Team “Development” is now inactive.")).toBeInTheDocument();
  });

  it("does nothing when the confirmation is cancelled", async () => {
    confirmWith(false);
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Deactivate" }));

    expect(setTeamStatus).not.toHaveBeenCalled();
  });

  it("shows TEAM_HAS_ACTIVE_MEMBERS from the server", async () => {
    confirmWith(true);
    setTeamStatus.mockRejectedValue(new ApiError(409, "TEAM_HAS_ACTIVE_MEMBERS",
      "This team still has 1 active member besides its lead. Move them to other teams first."));
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Deactivate" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("This team still has 1 active member besides its lead.");
    expect(screen.getByRole("button", { name: "Deactivate" })).toBeInTheDocument(); // still active
  });

  it("reopens without a confirmation and shows TEAM_HAS_NO_ACTIVE_LEAD", async () => {
    const confirm = confirmWith(true);
    getTeam.mockResolvedValue(team({ status: "INACTIVE", teamLeadEmployeeId: null }));
    setTeamStatus.mockRejectedValue(new ApiError(409, "TEAM_HAS_NO_ACTIVE_LEAD",
      "This team has no active team lead. Assign a team lead first."));
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Activate" }));

    expect(confirm).not.toHaveBeenCalled();
    expect(setTeamStatus).toHaveBeenCalledWith(1, "ACTIVE");
    expect(await screen.findByRole("alert")).toHaveTextContent("Assign a team lead first.");
  });

  it("reopens a team that has a lead", async () => {
    getTeam.mockResolvedValue(team({ status: "INACTIVE" }));
    setTeamStatus.mockResolvedValue(team({ status: "ACTIVE" }));
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Activate" }));

    expect(await screen.findByText("Team “Development” is now active.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Deactivate" })).toBeInTheDocument();
  });
});

describe("TeamDetailsPage – change lead (TM-06)", () => {
  const cara = employee({ id: 20, firstName: "Cara", lastName: "Schmidt", teamId: 2 });
  const ben = employee({ id: 11, firstName: "Ben", lastName: "Klein", teamId: 1 });
  const ada = employee({ id: 10, firstName: "Ada", lastName: "Weber", teamId: 1 });

  it("offers active employees except the current lead", async () => {
    listEmployees.mockResolvedValue([ada, ben, cara]);
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Change team lead" }));

    expect(listEmployees).toHaveBeenCalledWith({ status: "ACTIVE" });
    const select = await screen.findByLabelText("New team lead");
    const options = within(select).getAllByRole("option").map((o) => o.textContent);
    expect(options).toEqual(["Choose an active employee…", "Ben Klein (member of this team)", "Cara Schmidt"]);
  });

  it("confirms, assigns the new lead and shows a message", async () => {
    listEmployees.mockResolvedValue([ben, cara]);
    const confirm = confirmWith(true);
    assignTeamLead.mockResolvedValue(team({ teamLeadEmployeeId: 20 }));
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Change team lead" }));
    await userEvent.selectOptions(await screen.findByLabelText("New team lead"), "20");
    await userEvent.click(screen.getByRole("button", { name: "Assign lead" }));

    const question = confirm.mock.calls[0][0];
    expect(question).toContain("Make Cara Schmidt the lead of team “Development”?");
    expect(question).toContain("Cara Schmidt will be moved into this team.");
    expect(question).toContain("Ada Weber stays a member of the team.");
    expect(assignTeamLead).toHaveBeenCalledWith(1, 20);
    expect(await screen.findByText("Cara Schmidt is now the lead of team “Development”.")).toBeInTheDocument();
  });

  it("does not assign when the confirmation is cancelled", async () => {
    listEmployees.mockResolvedValue([cara]);
    confirmWith(false);
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Change team lead" }));
    await userEvent.selectOptions(await screen.findByLabelText("New team lead"), "20");
    await userEvent.click(screen.getByRole("button", { name: "Assign lead" }));

    expect(assignTeamLead).not.toHaveBeenCalled();
  });

  it("shows the server message, e.g. LEAD_NOT_ELIGIBLE", async () => {
    listEmployees.mockResolvedValue([cara]);
    confirmWith(true);
    assignTeamLead.mockRejectedValue(new ApiError(409, "LEAD_NOT_ELIGIBLE",
      "This employee has no active user account, so they cannot log in as team lead."));
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Change team lead" }));
    await userEvent.selectOptions(await screen.findByLabelText("New team lead"), "20");
    await userEvent.click(screen.getByRole("button", { name: "Assign lead" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("has no active user account");
  });

  it("keeps Assign disabled until someone is chosen, and Cancel closes the picker", async () => {
    listEmployees.mockResolvedValue([cara]);
    renderPage(HR);

    await userEvent.click(await screen.findByRole("button", { name: "Change team lead" }));
    expect(await screen.findByRole("button", { name: "Assign lead" })).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("button", { name: "Change team lead" })).toBeInTheDocument();
  });
});
