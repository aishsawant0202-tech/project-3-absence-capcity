/** AP-05: the employee's in-app notifications (approval / rejection of their requests). */
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import { formatDate } from "../api/employees";
import { AppNotification, listNotifications, markNotificationRead } from "../api/notifications";

interface Props {
  onChanged?: () => void; // tell the menu to refresh its unread count
}

export default function NotificationsPage({ onChanged }: Props) {
  const [items, setItems] = useState<AppNotification[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setItems(await listNotifications());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load your notifications.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function markRead(id: number) {
    try {
      const saved = await markNotificationRead(id);
      setItems((current) => current.map((n) => (n.id === id ? saved : n)));
      onChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not mark the notification as read.");
    }
  }

  if (loading) return <section className="notifications-page"><h2>Notifications</h2><p className="hint" role="status">Loading notifications…</p></section>;
  if (error && items.length === 0) {
    return (
      <section className="notifications-page">
        <h2>Notifications</h2>
        <div className="form-error" role="alert">{error} <button onClick={load}>Retry</button></div>
      </section>
    );
  }

  return (
    <section className="notifications-page">
      <h2>Notifications</h2>
      {error && <div className="form-error" role="alert">{error}</div>}
      {items.length === 0 ? (
        <p className="empty">No notifications yet.</p>
      ) : (
        <ul className="notification-list">
          {items.map((n) => (
            <li key={n.id} className={n.readAt ? "notification" : "notification unread"}>
              <span className={`badge ${n.notificationType === "ABSENCE_REJECTED" ? "badge-inactive" : ""}`}>
                {n.notificationType === "ABSENCE_REJECTED" ? "Rejected" : "Approved"}
              </span>{" "}
              {n.message}
              <span className="hint"> {formatDate(n.createdAt.slice(0, 10))}</span>
              {!n.readAt && (
                <button type="button" className="secondary" onClick={() => void markRead(n.id)}>
                  Mark as read
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
