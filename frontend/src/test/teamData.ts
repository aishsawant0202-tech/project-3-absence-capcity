/** Shared test data for the Team Management frontend tests. */
import type { Team, TeamMember } from "../api/teams";
import type { Employee } from "../api/employees";

export function team(overrides: Partial<Team> = {}): Team {
  return {
    id: 1,
    teamRef: null,
    name: "Development",
    description: "Builds the product",
    minRequiredFte: 3,
    teamLeadEmployeeId: 10,
    status: "ACTIVE",
    ...overrides,
  };
}

export const LEAD: TeamMember = { id: 10, name: "Ada Weber", email: "ada@example.com", jobTitle: "Manager", workingTimeShare: 1, status: "ACTIVE" };
export const MEMBER: TeamMember = { id: 11, name: "Ben Klein", email: "ben@example.com", jobTitle: "Developer", workingTimeShare: 0.8, status: "ACTIVE" };

export function employee(overrides: Partial<Employee> = {}): Employee {
  return {
    id: 20,
    employeeRef: null,
    firstName: "Cara",
    lastName: "Schmidt",
    email: "cara@example.com",
    teamId: null,
    jobTitle: null,
    employmentType: "PERMANENT",
    workingTimeShare: 1,
    startDate: "2025-01-01",
    endDate: null,
    status: "ACTIVE",
    ...overrides,
  } as Employee;
}
