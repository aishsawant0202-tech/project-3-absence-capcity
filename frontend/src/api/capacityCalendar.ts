
import { apiRequest, getToken, ApiError } from "./client";

export interface TeamAbsenceCalendarEntry {
  employeeId: number;
  displayName: string;
  startDate: string;
  endDate: string;
  availability: string;
  absenceType?: string | null;
}

export interface TeamAbsenceCalendarResponse {
  teamId: number;
  entries: TeamAbsenceCalendarEntry[];
}

export function getTeamAbsenceCalendar(
  teamId: number,
  startDate: string,
  endDate: string,
): Promise<TeamAbsenceCalendarResponse> {
  const query = new URLSearchParams({
    start_date: startDate,
    end_date: endDate,
  });

  return apiRequest<TeamAbsenceCalendarResponse>(
    "GET",
    `/api/v1/teams/${teamId}/absences?${query.toString()}`,
  );
}

/**
 * Downloads approved team absences as an iCalendar (.ics) file.
 */
export async function downloadTeamAbsenceCalendar(
  teamId: number,
  startDate: string,
  endDate: string,
): Promise<void> {
  const query = new URLSearchParams({
    start_date: startDate,
    end_date: endDate,
  });

  const token = getToken();

  const headers: Record<string, string> = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;

  try {
    response = await fetch(
      `/api/v1/teams/${teamId}/absences/export?${query.toString()}`,
      {
        method: "GET",
        headers,
      },
    );
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  if (!response.ok) {
    let message = `Calendar export failed (${response.status}).`;

    try {
      const body = await response.json();
      message = body?.error?.message ?? message;
    } catch {
      // Keep the default error message.
    }

    throw new ApiError(
      response.status,
      "CALENDAR_EXPORT_FAILED",
      message,
    );
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = `team_${teamId}_absences.ics`;

  document.body.appendChild(link);
  link.click();
  link.remove();

  URL.revokeObjectURL(objectUrl);
}
