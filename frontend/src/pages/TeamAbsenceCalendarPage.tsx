
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { listTeams, type Team } from "../api/teams";
import {
  getTeamAbsenceCalendar,
  downloadTeamAbsenceCalendar,
  type TeamAbsenceCalendarEntry,
} from "../api/capacityCalendar";
import "../styles/team-absence-calendar.css";

type ViewMode = "month" | "range";

function dateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function parseDateKey(value: string): Date {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function monthStart(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

function monthEnd(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth() + 1, 0);
}

function eachDay(start: Date, end: Date): Date[] {
  const days: Date[] = [];
  const cursor = new Date(start.getFullYear(), start.getMonth(), start.getDate());

  while (cursor <= end) {
    days.push(new Date(cursor));
    cursor.setDate(cursor.getDate() + 1);
  }

  return days;
}

function overlaps(entry: TeamAbsenceCalendarEntry, day: string): boolean {
  return entry.startDate <= day && entry.endDate >= day;
}

export default function TeamAbsenceCalendarPage() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [teamId, setTeamId] = useState<number | "">("");
  const [month, setMonth] = useState(() => new Date());

  const [viewMode, setViewMode] = useState<ViewMode>("month");
  const [rangeStart, setRangeStart] = useState(() =>
    dateKey(monthStart(new Date())),
  );
  const [rangeEnd, setRangeEnd] = useState(() =>
    dateKey(monthEnd(new Date())),
  );

  const [entries, setEntries] = useState<TeamAbsenceCalendarEntry[]>([]);
  const [loadingTeams, setLoadingTeams] = useState(true);
  const [loadingCalendar, setLoadingCalendar] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    listTeams()
      .then((items) => {
        if (!active) return;

        setTeams(items);

        if (items.length) {
          setTeamId(items[0].id);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Unable to load teams.",
          );
        }
      })
      .finally(() => {
        if (active) setLoadingTeams(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const firstDay = useMemo(
    () =>
      viewMode === "month"
        ? monthStart(month)
        : parseDateKey(rangeStart),
    [viewMode, month, rangeStart],
  );

  const lastDay = useMemo(
    () =>
      viewMode === "month"
        ? monthEnd(month)
        : parseDateKey(rangeEnd),
    [viewMode, month, rangeEnd],
  );

  const validDateRange =
    viewMode === "month" || rangeStart <= rangeEnd;

  const loadCalendar = useCallback(async () => {
    if (teamId === "" || !validDateRange) {
      setEntries([]);

      if (!validDateRange) {
        setError("The end date must be on or after the start date.");
      }

      return;
    }

    setLoadingCalendar(true);
    setError("");

    try {
      const result = await getTeamAbsenceCalendar(
        teamId,
        dateKey(firstDay),
        dateKey(lastDay),
      );

      setEntries(result.entries);
    } catch (err) {
      setEntries([]);

      if (err instanceof ApiError && err.status === 403) {
        setError(
          "You do not have permission to view this team's absence calendar.",
        );
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load the absence calendar.",
        );
      }
    } finally {
      setLoadingCalendar(false);
    }
  }, [teamId, firstDay, lastDay, validDateRange]);

  useEffect(() => {
    void loadCalendar();
  }, [loadCalendar]);

  const handleExport = async () => {
    if (teamId === "" || !validDateRange) return;

    setExporting(true);
    setError("");

    try {
      await downloadTeamAbsenceCalendar(
        teamId,
        dateKey(firstDay),
        dateKey(lastDay),
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to export the calendar.",
      );
    } finally {
      setExporting(false);
    }
  };

  const calendarDays = useMemo(() => {
    const offset = (firstDay.getDay() + 6) % 7;
    const gridStart = new Date(firstDay);

    gridStart.setDate(gridStart.getDate() - offset);

    const final = new Date(lastDay);
    const trailing = 6 - ((final.getDay() + 6) % 7);

    final.setDate(final.getDate() + trailing);

    return eachDay(gridStart, final);
  }, [firstDay, lastDay]);

  const monthLabel =
    viewMode === "month"
      ? month.toLocaleDateString(undefined, {
          month: "long",
          year: "numeric",
        })
      : `${rangeStart} to ${rangeEnd}`;

  const selectedTeam = teams.find((team) => team.id === teamId);

  return (
    <section className="team-calendar-page">
      <div className="page-head">
        <div>
          <h2>Team Absence Calendar</h2>
          <p className="team-calendar-subtitle">
            {viewMode === "month"
              ? "Approved team absences for the selected month."
              : "Approved team absences for your selected date range."}
          </p>
        </div>

        <div className="team-calendar-actions">
          <button
            type="button"
            className="secondary-button"
            onClick={() => void handleExport()}
            disabled={
              loadingTeams ||
              exporting ||
              teamId === "" ||
              !validDateRange
            }
          >
            {exporting ? "Exporting..." : "Export .ics"}
          </button>

          <button
            type="button"
            className="secondary-button"
            onClick={() => void loadCalendar()}
            disabled={
              loadingCalendar ||
              teamId === "" ||
              !validDateRange
            }
          >
            Refresh
          </button>
        </div>
      </div>

      <div className="team-calendar-toolbar">
        <label>
          <span>Team</span>

          <select
            value={teamId}
            onChange={(event) =>
              setTeamId(
                event.target.value ? Number(event.target.value) : "",
              )
            }
            disabled={loadingTeams || teams.length === 0}
          >
            {teams.length === 0 && (
              <option value="">No teams available</option>
            )}

            {teams.map((team) => (
              <option key={team.id} value={team.id}>
                {team.name}
              </option>
            ))}
          </select>
        </label>

        <div className="team-calendar-view-controls">
          <button
            type="button"
            className={
              viewMode === "month"
                ? "secondary-button active"
                : "secondary-button"
            }
            onClick={() => setViewMode("month")}
          >
            Month
          </button>

          <button
            type="button"
            className={
              viewMode === "range"
                ? "secondary-button active"
                : "secondary-button"
            }
            onClick={() => setViewMode("range")}
          >
            Date Range
          </button>
        </div>

        {viewMode === "range" ? (
          <div className="team-calendar-date-range">
            <label>
              <span>From</span>
              <input
                type="date"
                value={rangeStart}
                onChange={(event) => setRangeStart(event.target.value)}
              />
            </label>

            <label>
              <span>To</span>
              <input
                type="date"
                min={rangeStart}
                value={rangeEnd}
                onChange={(event) => setRangeEnd(event.target.value)}
              />
            </label>
          </div>
        ) : (
          <div className="team-calendar-month-controls">
            <button
              type="button"
              className="secondary-button"
              aria-label="Previous month"
              onClick={() =>
                setMonth(
                  (current) =>
                    new Date(
                      current.getFullYear(),
                      current.getMonth() - 1,
                      1,
                    ),
                )
              }
            >
              ‹
            </button>

            <strong>{monthLabel}</strong>

            <button
              type="button"
              className="secondary-button"
              aria-label="Next month"
              onClick={() =>
                setMonth(
                  (current) =>
                    new Date(
                      current.getFullYear(),
                      current.getMonth() + 1,
                      1,
                    ),
                )
              }
            >
              ›
            </button>

            <button
              type="button"
              className="secondary-button"
              onClick={() => setMonth(new Date())}
            >
              Today
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="team-calendar-alert" role="alert">
          {error}
        </div>
      )}

      {!loadingTeams && teams.length === 0 && !error && (
        <div className="team-calendar-empty">
          No teams are available yet. Create a team and assign employees
          before using the calendar.
        </div>
      )}

      <div className="team-calendar-legend">
        <span className="team-calendar-dot" />
        Approved absence
      </div>

      <div
        className="team-calendar-grid"
        aria-label={`${monthLabel} absence calendar`}
      >
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day) => (
          <div className="team-calendar-weekday" key={day}>
            {day}
          </div>
        ))}

        {calendarDays.map((day) => {
          const key = dateKey(day);
          const dayEntries = entries.filter((entry) =>
            overlaps(entry, key),
          );

          const inDisplayedPeriod =
            key >= dateKey(firstDay) && key <= dateKey(lastDay);

          return (
            <div
              className={`team-calendar-cell${
                inDisplayedPeriod ? "" : " is-outside"
              }${key === dateKey(new Date()) ? " is-today" : ""}`}
              key={key}
            >
              <span className="team-calendar-date">
                {day.getDate()}
              </span>

              <div className="team-calendar-events">
                {dayEntries.map((entry) => (
                  <div
                    className="team-calendar-event"
                    key={`${entry.employeeId}-${entry.startDate}-${entry.endDate}`}
                    title={`${entry.displayName}${
                      entry.absenceType
                        ? ` · ${entry.absenceType}`
                        : " · Absent"
                    }`}
                  >
                    <strong>{entry.displayName}</strong>

                    {entry.absenceType && (
                      <small>{entry.absenceType}</small>
                    )}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      <div className="team-calendar-footer">
        {loadingTeams || loadingCalendar
          ? "Loading calendar..."
          : `${entries.length} approved absence record${
              entries.length === 1 ? "" : "s"
            } · ${selectedTeam?.name ?? "No team selected"}`}
      </div>
    </section>
  );
}
