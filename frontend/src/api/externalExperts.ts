/**
 * External expert requests to Group 6 (Member 3, Sprint 3, US-S3-02).
 * The backend talks to Group 6; the browser only talks to our backend.
 */
import { apiRequest } from "./client";

export type SeniorityLevel = "JUNIOR" | "SENIOR" | "EXPERT";

/** NOT_SENT = saved here, not at Group 6 yet. The others are Group 6's status. */
export type ExternalRequestStatus =
  | "NOT_SENT" | "DRAFT" | "APPROVED" | "REJECTED" | "SENT" | "ORDERED" | "CANCELLED";

export interface ExternalExpertRequest {
  id: number;
  teamId: number;
  gapReference: string;
  positionNo: number;
  sourceReference: string;
  roleId: string;
  roleName: string | null;
  seniorityLevel: SeniorityLevel;
  startDate: string;
  endDate: string;
  fte: string;               // decimal as text, e.g. "1.00"
  volumePersonDays: string;
  responseDeadline: string;
  status: ExternalRequestStatus;
  group6RequestId: string | null;
  lastError: string | null;
  rejectionReason: string | null;      // US-S3-03
  statusCheckedAt: string | null;      // US-S3-03: last time we asked Group 6
  createdAt: string;
  updatedAt: string;
}

export interface ExternalExpertRequestCreate {
  roleId: string;
  roleName?: string | null;
  seniorityLevel: SeniorityLevel;
  startDate: string;
  endDate: string;
  fte: number;               // whole gap: 0.5, 1.0, 1.5 ...
  responseDeadline: string;
}

export interface Group6Role {
  id: string;
  name: string;
}

export interface Group6Catalogue {
  categories: { id: string; name: string; roles: Group6Role[] }[];
}

export function listExternalExpertRequests(teamId: number): Promise<ExternalExpertRequest[]> {
  return apiRequest<ExternalExpertRequest[]>("GET", `/api/v1/teams/${teamId}/external-expert-requests`);
}

export function createExternalExpertRequests(
  teamId: number,
  data: ExternalExpertRequestCreate,
): Promise<ExternalExpertRequest[]> {
  return apiRequest<ExternalExpertRequest[]>("POST", `/api/v1/teams/${teamId}/external-expert-requests`, data);
}

export function retryExternalExpertRequest(requestId: number): Promise<ExternalExpertRequest> {
  return apiRequest<ExternalExpertRequest>("POST", `/api/v1/external-expert-requests/${requestId}/retry`);
}

export function getGroup6Catalogue(): Promise<Group6Catalogue> {
  return apiRequest<Group6Catalogue>("GET", "/api/v1/external-experts/catalogue");
}

/** US-S3-03: result of asking Group 6 for the current status. */
export interface StatusRefreshResult {
  checked: number;
  changed: number;
  failed: number;
  message: string | null;
  requests: ExternalExpertRequest[];
}

export function refreshExternalExpertStatuses(teamId: number): Promise<StatusRefreshResult> {
  return apiRequest<StatusRefreshResult>("POST", `/api/v1/teams/${teamId}/external-expert-requests/refresh-status`);
}

/** US-S3-01: an expert that Group 6 selected for one of our requests (no name, no rate). */
export type ExternalExpertStatus = "ACTIVE" | "ENDED_EARLY" | "CANCELLED";

export interface ExternalExpert {
  id: number;
  teamId: number;
  requestId: number;
  group6RequestId: string;
  orderId: string;
  expertId: string | null;
  roleId: string | null;
  roleName: string | null;
  seniorityLevel: string | null;
  startDate: string;
  endDate: string;
  fte: string;
  status: ExternalExpertStatus;
  lastEventType: string;
  updatedAt: string;
}

export interface EventSyncResult {
  received: number;
  applied: number;
  ignored: number;
  duplicates: number;
  message: string | null;
}

export function listExternalExperts(teamId: number): Promise<ExternalExpert[]> {
  return apiRequest<ExternalExpert[]>("GET", `/api/v1/teams/${teamId}/external-experts`);
}

export function syncGroup6Events(): Promise<EventSyncResult> {
  return apiRequest<EventSyncResult>("POST", "/api/v1/external-experts/sync-events");
}