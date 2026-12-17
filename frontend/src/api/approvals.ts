/** Approval API calls (Member 3, Module 2). Types match backend/app/schemas/approval.py (camelCase JSON). */
import { apiRequest } from "./client";
import type { AbsenceRequestStatus } from "./absences";

export type ApprovalDecision = "APPROVED" | "REJECTED";

/** AP-01: one pending request the caller may decide. */
export interface PendingApproval {
  id: number;
  employeeId: number;
  employeeName: string;
  teamId: number | null;
  teamName: string | null;
  absenceTypeId: number;
  absenceTypeName: string;
  startDate: string;
  endDate: string;
  workingDays: number;
  substituteEmployeeId: number | null;
  substituteName: string | null;
  employeeComment: string | null;
  status: AbsenceRequestStatus;
  createdAt: string;
}

/** Team capacity on one working day of the request (FTE values arrive as JSON numbers or strings). */
export interface CapacityDay {
  date: string;
  minRequiredFte: number | string;
  availableFte: number | string;
  availableIfApprovedFte: number | string;
  belowMinimumIfApproved: boolean;
}

export interface SubstituteOption {
  employeeId: number;
  name: string;
  available: boolean;
  hasPendingAbsence: boolean;
}

export interface ApprovalDecisionRecord {
  id: number;
  absenceRequestId: number;
  decision: ApprovalDecision;
  approverEmployeeId: number;
  approverName: string;
  rejectionReason: string | null;
  approverComment: string | null;
  previousSubstituteEmployeeId: number | null;
  finalSubstituteEmployeeId: number | null;
  decidedAt: string;
}

/** Balance of the requester in one leave period touched by the request. Numbers may arrive as strings. */
export interface EntitlementPeriod {
  leavePeriod: number;
  workingDays: number;
  remainingFteDays: number | string | null;
  remainingAfterApproval: number | string | null;
  sufficient: boolean | null;
}

export interface EntitlementContext {
  /** false: this absence type does not use the annual leave. */
  deductsEntitlement: boolean;
  periods: EntitlementPeriod[];
}

/** Entitlement, blackout and working-day check as of now (null once the request is decided). */
export interface ValidationResult {
  valid: boolean;
  code: string | null;
  message: string | null;
}

/** AP-02: a request with the context the approver needs. */
export interface ApprovalDetail extends PendingApproval {
  requiresSubstitute: boolean;
  /** false: the requested substitute has an approved absence in this period; null: no substitute. */
  substituteAvailable: boolean | null;
  canDecide: boolean;
  decision: ApprovalDecisionRecord | null;
  capacity: CapacityDay[] | null;
  entitlement: EntitlementContext;
  validation: ValidationResult | null;
  substituteOptions: SubstituteOption[];
}

/** AP-05: a decision with the request it belongs to. */
export interface ApprovalHistoryItem extends ApprovalDecisionRecord {
  employeeId: number;
  employeeName: string;
  absenceTypeName: string;
  startDate: string;
  endDate: string;
  status: AbsenceRequestStatus;
}

export interface ApproveData {
  comment?: string | null;
  /** Leave out to keep the substitute; a number replaces it (AP-04). */
  substituteEmployeeId?: number | null;
}

export function listPendingApprovals(): Promise<PendingApproval[]> {
  return apiRequest<PendingApproval[]>("GET", "/api/v1/approvals/pending");
}

export function getApproval(requestId: number): Promise<ApprovalDetail> {
  return apiRequest<ApprovalDetail>("GET", `/api/v1/approvals/${requestId}`);
}

/** ApiError codes: INVALID_STATUS (already decided / cancelled), VALIDATION_ERROR (substitute), FORBIDDEN. */
export function approveRequest(requestId: number, data: ApproveData = {}): Promise<ApprovalDecisionRecord> {
  return apiRequest<ApprovalDecisionRecord>("PATCH", `/api/v1/approvals/${requestId}/approve`, data);
}

/** A reason is required (VALIDATION_ERROR otherwise). */
export function rejectRequest(requestId: number, reason: string): Promise<ApprovalDecisionRecord> {
  return apiRequest<ApprovalDecisionRecord>("PATCH", `/api/v1/approvals/${requestId}/reject`, { reason });
}

export function listApprovalHistory(): Promise<ApprovalHistoryItem[]> {
  return apiRequest<ApprovalHistoryItem[]>("GET", "/api/v1/approvals/history");
}
