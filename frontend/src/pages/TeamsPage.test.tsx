/** TM-02 Team list and search (frontend). The API is mocked; the backend has its own tests. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import * as teamsApi from "../api/teams";
import { team } from "../test/teamData";
import TeamsPage from "./TeamsPage";

vi.mock("../api/teams");
const listTeams = vi.mocked(teamsApi.listTeams);

const TEAMS = [
  team({ id: 1, name: "Development", minRequiredFte: 3 }),
  team({ id: 2, name: "Marketing", status: "INACTIVE", minRequiredFte: 1.5 }),
];

function renderPage(props: Partial<Parameters<typeof TeamsPage>[0]> = {}) {
  const onOpen = vi.fn();
  const onCreate = vi.fn();
  render(<TeamsPage created={null} canCreate={false} employeeId={99} onCreate={onCreate} onOpen={onOpen} {...props} />);
  return { onOpen, onCreate };
}

describe("TeamsPage", () => {
  beforeEach(() => listTeams.mockReset());

  it("lists all teams with status and minimum FTE", async () => {
    listTeams.mockResolvedValue(TEAMS);
    renderPage();

    expect(await screen.findByText("Development")).toBeInTheDocument();
    expect(screen.getByText("Marketing")).toBeInTheDocument();
    expect(screen.getByText("INACTIVE")).toHaveClass("badge-inactive");
    expect(screen.getByText("1.5")).toBeInTheDocument();
    expect(screen.getByText("2 of 2 team(s)")).toBeInTheDocument();
  });

  it("filters by name while typing, ignoring case", async () => {
    listTeams.mockResolvedValue(TEAMS);
    renderPage();
    await screen.findByText("Development");

    await userEvent.type(screen.getByLabelText("Search teams by name"), "  DEV ");

    expect(screen.getByText("Development")).toBeInTheDocument();
    expect(screen.queryByText("Marketing")).not.toBeInTheDocument();
    expect(screen.getByText("1 of 2 team(s)")).toBeInTheDocument();
  });

  it("says when no team matches the search", async () => {
    listTeams.mockResolvedValue(TEAMS);
    renderPage();
    await screen.findByText("Development");

    await userEvent.type(screen.getByLabelText("Search teams by name"), "xyz");

    expect(screen.getByText("No team matches “xyz”.")).toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    listTeams.mockResolvedValue([]);
    renderPage({ canCreate: true });

    expect(await screen.findByText(/No teams yet\./)).toBeInTheDocument();
  });

  it("shows the server error and loads again on Retry", async () => {
    listTeams.mockRejectedValueOnce(new ApiError(500, "INTERNAL", "Server down")).mockResolvedValueOnce(TEAMS);
    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent("Server down");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));

    expect(await screen.findByText("Development")).toBeInTheDocument();
    expect(listTeams).toHaveBeenCalledTimes(2);
  });

  it("shows Create team only when allowed", async () => {
    listTeams.mockResolvedValue(TEAMS);
    const { onCreate } = renderPage({ canCreate: true });
    await screen.findByText("Development");

    await userEvent.click(screen.getByRole("button", { name: "+ Create team" }));
    expect(onCreate).toHaveBeenCalled();
  });

  it("hides Create team for other roles", async () => {
    listTeams.mockResolvedValue(TEAMS);
    renderPage({ canCreate: false });
    await screen.findByText("Development");

    expect(screen.queryByRole("button", { name: "+ Create team" })).not.toBeInTheDocument();
  });

  it("hides Create team for a lead who already leads a team", async () => {
    listTeams.mockResolvedValue(TEAMS); // Development is led by employee 10
    renderPage({ canCreate: true, employeeId: 10 });
    await screen.findByText("Development");

    expect(screen.queryByRole("button", { name: "+ Create team" })).not.toBeInTheDocument();
    expect(screen.getByText("You lead team “Development”. A team lead can lead only one team.")).toBeInTheDocument();
  });

  it("opens a team once from the row or the View button", async () => {
    listTeams.mockResolvedValue(TEAMS);
    const { onOpen } = renderPage();
    await screen.findByText("Development");

    await userEvent.click(screen.getAllByRole("button", { name: "View" })[1]);
    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onOpen).toHaveBeenCalledWith(TEAMS[1]);

    await userEvent.click(screen.getByText("Development"));
    expect(onOpen).toHaveBeenLastCalledWith(TEAMS[0]);
  });

  it("shows the success message after creating a team", async () => {
    listTeams.mockResolvedValue(TEAMS);
    renderPage({ created: TEAMS[0] });

    expect(await screen.findByText("Team “Development” was created. You are its team lead.")).toBeInTheDocument();
  });
});
