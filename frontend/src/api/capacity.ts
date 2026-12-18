import { apiRequest } from "./client";

export interface DailyCapacity {
  date: string;
  baselineFte: number;
  absentFte: number;
  availableFte: number;
  minRequiredFte: number;
  capacityGapFte: number;
  activeEmployeeCount: number;
  absentEmployeeCount: number;
}

export interface CapacityAbsence {
  absenceId: number;
  employeeId: number;
  teamId: number;
  status: string;
  startDate: string;
  endDate: string;
  fteImpact: number;
}

export interface EmployeeCapacityForecast {
  contractVersion: string;
  teamId: number;
  periodStart: string;
  periodEnd: string;
  absences: CapacityAbsence[];
  dailyCapacity: DailyCapacity[];
}

/** Returns daily capacity after approved absences for the selected team and period. */
export function getEmployeeCapacityForecast(
  teamId: number,
  startDate: string,
  endDate: string,
): Promise<EmployeeCapacityForecast> {
  const query = new URLSearchParams({ start_date: startDate, end_date: endDate });
  return apiRequest<EmployeeCapacityForecast>(
    "GET",
    `/api/v1/integrations/employee-capacity/teams/${teamId}?${query.toString()}`,
  );
}
