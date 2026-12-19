/**
 * HR Admin API calls for Entitlement Management (Member 2, US-E10).
 * Types match the backend schemas: absence_type.py, entitlement.py,
 * entitlement_history.py, blackout_period.py and special_leave.py (camelCase JSON).
 */
import { ApiError, apiRequest } from "./client";

// ===================== Absence types (US-E01) =====================

export interface AbsenceTypeAdmin {
  id: number;
  code: string;
  name: string;
  description: string | null;
  requiresSubstitute: boolean;
  deductsEntitlement: boolean;
  affectsCapacity: boolean;
  medicalCertificateAfterDays: number | null; // doctor's note needed after this many calendar days, null = never
  hrOnly: boolean; // requests of this type are approved by HR Admin, not by the Team Lead (e.g. special leave)
  isActive: boolean;
}

export interface AbsenceTypeInput {
  code: string;
  name: string;
  description: string | null;
  requiresSubstitute: boolean;
  deductsEntitlement: boolean;
  affectsCapacity: boolean;
  medicalCertificateAfterDays: number | null;
  hrOnly: boolean;
}

/** All types, including inactive ones (HR Admin only). */
export function listAllAbsenceTypes(): Promise<AbsenceTypeAdmin[]> {
  return apiRequest<AbsenceTypeAdmin[]>("GET", "/api/v1/absence-types/all");
}

export function createAbsenceType(data: AbsenceTypeInput): Promise<AbsenceTypeAdmin> {
  return apiRequest<AbsenceTypeAdmin>("POST", "/api/v1/absence-types", data);
}

export function updateAbsenceType(id: number, data: AbsenceTypeInput): Promise<AbsenceTypeAdmin> {
  return apiRequest<AbsenceTypeAdmin>("PUT", `/api/v1/absence-types/${id}`, data);
}

export function setAbsenceTypeActive(id: number, isActive: boolean): Promise<AbsenceTypeAdmin> {
  return apiRequest<AbsenceTypeAdmin>("PATCH", `/api/v1/absence-types/${id}/status`, { isActive });
}

// ===================== Entitlements (US-E02 to US-E06) =====================

export interface Entitlement {
  id: number;
  employeeId: number;
  absenceTypeId: number;
  leavePeriod: number;
  allocatedAmount: number;
  carriedOverAmount: number;
  usedAmount: number;
  remainingAmount: number;
}

export interface EntitlementInput {
  employeeId: number;
  absenceTypeId: number;
  leavePeriod: number;
  allocatedAmount: number;
}

export interface EntitlementHistoryEntry {
  id: number;
  entitlementId: number;
  changeType: "CORRECTION" | "UPDATE" | "CARRY_OVER" | "EXPIRY";
  amount: number;
  oldValue: number;
  newValue: number;
  reason: string;
  changedByEmployeeId: number;
  createdAt: string;
}

/** US-E03: list with optional filters. Empty values are not sent. */
export function listEntitlements(filters: { employeeId?: number; leavePeriod?: number }): Promise<Entitlement[]> {
  const params = new URLSearchParams();
  if (filters.employeeId) params.set("employeeId", String(filters.employeeId));
  if (filters.leavePeriod) params.set("leavePeriod", String(filters.leavePeriod));
  const query = params.toString();
  return apiRequest<Entitlement[]>("GET", `/api/v1/entitlements${query ? `?${query}` : ""}`);
}

/**
 * Get entitlement balances for one employee.
 * Backend allows HR Admin or the employee themself.
 */
export function getEmployeeEntitlements(
  employeeId: number,
  leavePeriod?: number,
): Promise<Entitlement[]> {
  const params = new URLSearchParams();

  if (leavePeriod !== undefined) {
    params.set("leavePeriod", String(leavePeriod));
  }

  const query = params.toString();

  return apiRequest<Entitlement[]>(
    "GET",
    `/api/v1/entitlements/employee/${employeeId}${query ? `?${query}` : ""}`,
  );
}

/** US-E02: allocate leave. */
export function createEntitlement(data: EntitlementInput): Promise<Entitlement> {
  return apiRequest<Entitlement>("POST", "/api/v1/entitlements", data);
}

/** US-E04: set a new total. */
export function updateEntitlement(id: number, allocatedAmount: number, reason: string): Promise<Entitlement> {
  return apiRequest<Entitlement>("PUT", `/api/v1/entitlements/${id}`, {
    allocatedAmount,
    reason: reason.trim() || null,
  });
}

/** US-E06: correct by +/- days with a reason. */
export function correctEntitlement(id: number, amount: number, reason: string): Promise<EntitlementHistoryEntry> {
  return apiRequest<EntitlementHistoryEntry>("POST", `/api/v1/entitlements/${id}/adjustments`, { amount, reason });
}

/** US-E05: move unused days into the next year. Empty amount = all remaining days. */
export function carryOverEntitlement(id: number, amount: number | null, reason: string): Promise<Entitlement> {
  return apiRequest<Entitlement>("POST", `/api/v1/entitlements/${id}/carry-over`, {
    amount,
    reason: reason.trim() || null,
  });
}

/** US-E06: change history, newest first. */
export function getEntitlementHistory(id: number): Promise<EntitlementHistoryEntry[]> {
  return apiRequest<EntitlementHistoryEntry[]>("GET", `/api/v1/entitlements/${id}/history`);
}

// ===================== Year-end job (US-E05, German law BUrlG section 7) =====================

export interface YearEndItem {
  entitlementId: number;
  employeeId: number;
  absenceTypeId: number;
  days: number;
  status: "CARRIED" | "EXPIRED" | "SKIPPED";
  reason: string;
}

export interface YearEndReport {
  year: number;
  done: number;
  skipped: number;
  items: YearEndItem[];
}

/** Move the remaining days of ALL employees from `year` into `year + 1`. */
export function runYearEndCarryOver(year: number): Promise<YearEndReport> {
  return apiRequest<YearEndReport>("POST", "/api/v1/entitlements/carry-over/run", { year });
}

/** After 31 March of `year`: remove carried-over days that were not used. */
export function runCarryOverExpiry(year: number): Promise<YearEndReport> {
  return apiRequest<YearEndReport>("POST", "/api/v1/entitlements/carry-over/expire", { year });
}

// ===================== Blackout periods (US-E07) =====================

export interface BlackoutPeriod {
  id: number;
  name: string;
  startDate: string;
  endDate: string;
  teamId: number | null; // null = all teams
  description: string | null;
  isActive: boolean;
}

export interface BlackoutPeriodInput {
  name: string;
  startDate: string;
  endDate: string;
  teamId: number | null;
  description: string | null;
}

export function listBlackoutPeriods(includeInactive: boolean): Promise<BlackoutPeriod[]> {
  return apiRequest<BlackoutPeriod[]>(
    "GET",
    `/api/v1/blackout-periods${includeInactive ? "?includeInactive=true" : ""}`,
  );
}

export function createBlackoutPeriod(data: BlackoutPeriodInput): Promise<BlackoutPeriod> {
  return apiRequest<BlackoutPeriod>("POST", "/api/v1/blackout-periods", data);
}

export function updateBlackoutPeriod(id: number, data: BlackoutPeriodInput): Promise<BlackoutPeriod> {
  return apiRequest<BlackoutPeriod>("PUT", `/api/v1/blackout-periods/${id}`, data);
}

export function setBlackoutPeriodActive(id: number, isActive: boolean): Promise<BlackoutPeriod> {
  return apiRequest<BlackoutPeriod>("PATCH", `/api/v1/blackout-periods/${id}/status`, { isActive });
}

// ===================== Special leave (US-E08) =====================

export interface SpecialLeaveInput {
  employeeId: number;
  absenceTypeId: number;
  startDate: string;
  endDate: string;
  reason: string;
}

export interface SpecialLeave {
  absenceRequestId: number;
  employeeId: number;
  absenceTypeId: number;
  startDate: string;
  endDate: string;
  workingDays: number;
  reason: string;
  status: string;
}

export function grantSpecialLeave(data: SpecialLeaveInput): Promise<SpecialLeave> {
  return apiRequest<SpecialLeave>("POST", "/api/v1/special-leaves", data);
}

// ===================== Doctor's notes / eAU (US-E11) =====================

export interface MedicalCertificateItem {
  absenceRequestId: number;
  employeeId: number;
  absenceTypeId: number;
  startDate: string;
  endDate: string;
  calendarDays: number;
  neededAfterDays: number;
  requestStatus: string;
  received: boolean;
  fileUploaded: boolean;
  fileName: string | null;
  confirmedByEmployeeId: number | null;
  confirmedAt: string | null;
  note: string | null;
}

/** Sick leave that needs a doctor's note (more than 3 calendar days by German law). */
export function listMedicalCertificates(onlyMissing: boolean): Promise<MedicalCertificateItem[]> {
  return apiRequest<MedicalCertificateItem[]>(
    "GET",
    `/api/v1/medical-certificates${onlyMissing ? "?onlyMissing=true" : ""}`,
  );
}

/** HR Admin confirms that the eAU was received from the health insurance. */
export function confirmMedicalCertificate(absenceRequestId: number, note: string): Promise<MedicalCertificateItem> {
  return apiRequest<MedicalCertificateItem>("POST", `/api/v1/medical-certificates/${absenceRequestId}/confirm`, {
    note: note.trim() || null,
  });
}

// ===================== Helper =====================

/** Turns any error into one readable line, including field errors from the backend. */
export function errorText(err: unknown, fallback: string): string {
  if (!(err instanceof ApiError)) return fallback;
  if (err.fieldErrors.length === 0) return err.message;
  return `${err.message} ${err.fieldErrors.map((f) => `${f.field}: ${f.message}`).join("; ")}`;
}
