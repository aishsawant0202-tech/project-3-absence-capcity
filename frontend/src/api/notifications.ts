/** In-app notifications (Member 3, AP-05). Types match backend/app/schemas/approval.py (NotificationRead). */
import { apiRequest } from "./client";

export interface AppNotification {
  id: number;
  notificationType: "ABSENCE_APPROVED" | "ABSENCE_REJECTED" | string;
  absenceRequestId: number | null;
  message: string;
  startDate: string | null;
  endDate: string | null;
  createdAt: string;
  readAt: string | null;
}

export function listNotifications(unreadOnly = false): Promise<AppNotification[]> {
  return apiRequest<AppNotification[]>("GET", `/api/v1/notifications${unreadOnly ? "?unreadOnly=true" : ""}`);
}

export function markNotificationRead(id: number): Promise<AppNotification> {
  return apiRequest<AppNotification>("PATCH", `/api/v1/notifications/${id}/read`);
}
