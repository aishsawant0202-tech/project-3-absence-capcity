/** TM-01 Create a team and TM-04 Edit a team (frontend): shared TeamForm checks and server errors. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import * as teamsApi from "../api/teams";
import { team } from "../test/teamData";
import CreateTeamPage from "./CreateTeamPage";
import EditTeamPage from "./EditTeamPage";

vi.mock("../api/teams");
const createTeam = vi.mocked(teamsApi.createTeam);
const getTeam = vi.mocked(teamsApi.getTeam);
const updateTeam = vi.mocked(teamsApi.updateTeam);

function renderCreate(canCreate = true) {
  const onCreated = vi.fn();
  render(<CreateTeamPage canCreate={canCreate} onCreated={onCreated} onCancel={vi.fn()} />);
  return { onCreated };
}

async function fill(name: string, fte: string, description = "") {
  if (name) await userEvent.type(screen.getByLabelText("Team name *"), name);
  if (description) await userEvent.type(screen.getByLabelText("Description"), description);
  if (fte) await userEvent.type(screen.getByLabelText("Minimum required capacity (FTE) *"), fte);
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
}

describe("CreateTeamPage / TeamForm", () => {
  beforeEach(() => vi.resetAllMocks());

  it("sends trimmed values and reports the new team", async () => {
    const saved = team({ name: "Ops" });
    createTeam.mockResolvedValue(saved);
    const { onCreated } = renderCreate();

    await fill("  Ops  ", "2.5", "Runs things");

    expect(createTeam).toHaveBeenCalledWith({ name: "Ops", description: "Runs things", minRequiredFte: 2.5 });
    expect(onCreated).toHaveBeenCalledWith(saved);
  });

  it("sends an empty description as null", async () => {
    createTeam.mockResolvedValue(team());
    renderCreate();

    await fill("Ops", "1");

    expect(createTeam).toHaveBeenCalledWith({ name: "Ops", description: null, minRequiredFte: 1 });
  });

  it.each([
    ["", "1", "Team name is required."],
    ["   ", "1", "Team name is required."],
    ["Ops", "", "Minimum required capacity is required."],
    ["Ops", "-1", "Capacity must be 0 or more."],
    ["Ops", "1000", "Capacity can be at most 999.99."],
    ["Ops", "1.234", "Use at most 2 decimal places."],
  ])("rejects name %j / FTE %j without calling the API", async (name, fte, message) => {
    renderCreate();

    await fill(name, fte);

    expect(screen.getByText(message)).toBeInTheDocument();
    expect(createTeam).not.toHaveBeenCalled();
  });

  it("shows TEAM_NAME_TAKEN under the name field", async () => {
    createTeam.mockRejectedValue(new ApiError(409, "TEAM_NAME_TAKEN", "A team with this name already exists."));
    renderCreate();

    await fill("Development", "1");

    expect(await screen.findByText("A team with this name already exists.")).toHaveClass("field-error");
    expect(screen.getByLabelText("Team name *")).toHaveAttribute("aria-invalid", "true");
  });

  it("shows ALREADY_TEAM_LEAD above the form", async () => {
    createTeam.mockRejectedValue(new ApiError(409, "ALREADY_TEAM_LEAD", "You already lead a team."));
    renderCreate();

    await fill("Ops", "1");

    expect(await screen.findByRole("alert")).toHaveTextContent("You already lead a team.");
  });

  it("puts server field errors under the right field", async () => {
    createTeam.mockRejectedValue(
      new ApiError(400, "VALIDATION_ERROR", "Invalid input", [{ field: "minRequiredFte", message: "Too big." }]),
    );
    renderCreate();

    await fill("Ops", "1");

    expect(await screen.findByText("Too big.")).toHaveClass("field-error");
  });

  it("explains and disables Save for non-leads", () => {
    renderCreate(false);

    expect(screen.getByText(/Only Team Leads can create teams/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });
});

function renderEdit(role: "TEAM_LEAD" | "HR_ADMIN" | "EMPLOYEE", employeeId: number) {
  render(
    <MemoryRouter initialEntries={["/teams/1/edit"]}>
      <Routes>
        <Route path="/teams/:teamId/edit" element={<EditTeamPage user={{ role, employeeId }} />} />
        <Route path="/teams/:teamId" element={<p>Details page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("EditTeamPage", () => {
  beforeEach(() => vi.resetAllMocks());

  it("lets the lead edit with the current values filled in", async () => {
    getTeam.mockResolvedValue(team());
    updateTeam.mockResolvedValue(team({ description: "New text" }));
    renderEdit("TEAM_LEAD", 10);

    const description = await screen.findByLabelText("Description");
    expect(screen.getByLabelText("Team name *")).toHaveValue("Development");
    expect(screen.getByLabelText("Minimum required capacity (FTE) *")).toHaveValue(3);

    await userEvent.clear(description);
    await userEvent.type(description, "New text");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(updateTeam).toHaveBeenCalledWith(1, { name: "Development", description: "New text", minRequiredFte: 3 });
    expect(await screen.findByText("Details page")).toBeInTheDocument();
  });

  it.each([
    ["TEAM_LEAD", 99],   // lead of another team
    ["HR_ADMIN", 1],
    ["EMPLOYEE", 10],
  ] as const)("shows Not allowed for %s #%i", async (role, id) => {
    getTeam.mockResolvedValue(team());
    renderEdit(role, id);

    expect(await screen.findByText("Not allowed")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
  });

  it("shows an error when the team cannot be loaded", async () => {
    getTeam.mockRejectedValue(new ApiError(404, "NOT_FOUND", "Team not found."));
    renderEdit("TEAM_LEAD", 10);

    expect(await screen.findByRole("alert")).toHaveTextContent("Team not found.");
  });
});
