/** AP-05: the employee's in-app notifications. The API is mocked. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../api/notifications";
import type { AppNotification } from "../api/notifications";
import NotificationsPage from "./NotificationsPage";

vi.mock("../api/notifications");
const list = vi.mocked(api.listNotifications);
const markRead = vi.mocked(api.markNotificationRead);

const UNREAD: AppNotification = {
  id: 1,
  notificationType: "ABSENCE_REJECTED",
  absenceRequestId: 5,
  message: "Your absence request for 01.03.2027 – 02.03.2027 was rejected.",
  startDate: "2027-03-01",
  endDate: "2027-03-02",
  createdAt: "2026-12-02T09:00:00Z",
  readAt: null,
};

beforeEach(() => vi.resetAllMocks());

describe("NotificationsPage", () => {
  it("lists notifications with their status", async () => {
    list.mockResolvedValue([UNREAD, { ...UNREAD, id: 2, notificationType: "ABSENCE_APPROVED", message: "Approved one", readAt: "2026-12-03T08:00:00Z" }]);
    render(<NotificationsPage />);

    expect(await screen.findByText(/was rejected/)).toBeInTheDocument();
    expect(screen.getByText("Rejected")).toHaveClass("badge-inactive");
    expect(screen.getByText("Approved")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Mark as read" })).toHaveLength(1); // only the unread one
  });

  it("marks a notification as read and tells the menu", async () => {
    list.mockResolvedValue([UNREAD]);
    markRead.mockResolvedValue({ ...UNREAD, readAt: "2026-12-03T08:00:00Z" });
    const onChanged = vi.fn();
    render(<NotificationsPage onChanged={onChanged} />);

    await userEvent.click(await screen.findByRole("button", { name: "Mark as read" }));

    expect(markRead).toHaveBeenCalledWith(1);
    expect(screen.queryByRole("button", { name: "Mark as read" })).not.toBeInTheDocument();
    expect(onChanged).toHaveBeenCalled();
  });

  it("shows an empty state", async () => {
    list.mockResolvedValue([]);
    render(<NotificationsPage />);
    expect(await screen.findByText("No notifications yet.")).toBeInTheDocument();
  });

  it("shows an error with retry", async () => {
    list.mockRejectedValue(new Error("boom"));
    render(<NotificationsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load your notifications.");
  });
});
