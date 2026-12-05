
/**
 * Absence API calls.
 * Types match backend/app/schemas/absence.py.
 */
import { apiRequest } from "./client";

// ===================== Types =====================

export interface AbsenceType {
  id: number;
  code: string;
  name: string;
  description: string | null;
  requiresSubstitute: boolean;
  deductsEntitlement: boolean;
}

export type AbsenceRequestStatus =
  | "PENDING"
  | "APPROVED"
  | "REJECTED"
  | "CANCELLED";

export interface AbsenceRequest {
  id: number;
  employeeId: number;
  absenceTypeId: number;
  substituteEmployeeId: number | null;
  startDate: string;
  endDate: string;
  employeeComment: string | null;
  status: AbsenceRequestStatus;
  createdAt: string;
  updatedAt: string;
}

export interface AbsenceRequestCreate {
  absenceTypeId: number;
  substituteEmployeeId?: number | null;
  startDate: string;
  endDate: string;
  employeeComment?: string | null;
}

export interface AbsenceRequestUpdate {
  absenceTypeId?: number;
  substituteEmployeeId?: number | null;
  startDate?: string;
  endDate?: string;
  employeeComment?: string | null;
}

// ===================== API functions =====================

export function listAbsenceTypes(): Promise<AbsenceType[]> {
  return apiRequest<AbsenceType[]>("GET", "/api/v1/absences/types");
}

export function listMyAbsences(): Promise<AbsenceRequest[]> {
  return apiRequest<AbsenceRequest[]>("GET", "/api/v1/absences");
}

export function getMyAbsence(id: number): Promise<AbsenceRequest> {
  return apiRequest<AbsenceRequest>("GET", `/api/v1/absences/${id}`);
}

export function createAbsence(
  data: AbsenceRequestCreate
): Promise<AbsenceRequest> {
  return apiRequest<AbsenceRequest>("POST", "/api/v1/absences", data);
}

export function updateAbsence(
  id: number,
  data: AbsenceRequestUpdate
): Promise<AbsenceRequest> {
  return apiRequest<AbsenceRequest>(
    "PATCH",
    `/api/v1/absences/${id}`,
    data
  );
}

export function cancelAbsence(id: number): Promise<AbsenceRequest> {
  return apiRequest<AbsenceRequest>(
    "DELETE",
    `/api/v1/absences/${id}`
  );
}
