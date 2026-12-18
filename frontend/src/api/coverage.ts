import { apiRequest } from "./client";

export type CoveragePlanStatus = "PLANNED";

export interface CoveragePlan {
  id: number;
  teamId: number;
  absenceId: number;
  substituteEmployeeId: number;
  startDate: string;
  endDate: string;
  status: CoveragePlanStatus;
  notes: string | null;
  createdAt: string;
}

export interface CoveragePlanCreate {
  teamId: number;
  absenceId: number;
  substituteEmployeeId: number;
  startDate: string;
  endDate: string;
  notes?: string | null;
}

export function createCoveragePlan(data: CoveragePlanCreate): Promise<CoveragePlan> {
  return apiRequest<CoveragePlan>("POST", "/api/v1/coverage-plans", data);
}

export function listTeamCoveragePlans(teamId: number): Promise<CoveragePlan[]> {
  return apiRequest<CoveragePlan[]>("GET", `/api/v1/teams/${teamId}/coverage-plans`);
}

export function getCoveragePlan(planId: number): Promise<CoveragePlan> {
  return apiRequest<CoveragePlan>("GET", `/api/v1/coverage-plans/${planId}`);
}
