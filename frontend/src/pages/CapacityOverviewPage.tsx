
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import {
  getEmployeeCapacityForecast,
  type EmployeeCapacityForecast,
  type DailyCapacity,
} from "../api/capacity";
import { listTeams, type Team } from "../api/teams";

interface Props {
  role: "EMPLOYEE" | "TEAM_LEAD" | "HR_ADMIN";
  employeeId: number;
}

function localDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatFte(value: number): string {
  return `${value.toFixed(2)} FTE`;
}

function formatDate(value: string): string {
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export default function CapacityOverviewPage({ role, employeeId }: Props) {
  const today = useMemo(() => new Date(), []);

  const [teams, setTeams] = useState<Team[]>([]);
  const [teamId, setTeamId] = useState("");
  const [startDate, setStartDate] = useState(localDate(today));
  const [endDate, setEndDate] = useState(() => {
    const end = new Date(today);
    end.setDate(end.getDate() + 13);
    return localDate(end);
  });

  const [forecast, setForecast] =
    useState<EmployeeCapacityForecast | null>(null);

  const [loadingTeams, setLoadingTeams] = useState(true);
  const [loadingForecast, setLoadingForecast] = useState(false);
  const [error, setError] = useState("");

  const availableTeams = useMemo(() => {
    const active = teams.filter((team) => team.status === "ACTIVE");

    return role === "TEAM_LEAD"
      ? active.filter((team) => team.teamLeadEmployeeId === employeeId)
      : active;
  }, [teams, role, employeeId]);

  useEffect(() => {
    let cancelled = false;

    listTeams()
      .then((items) => {
        if (cancelled) return;

        setTeams(items);

        const active = items.filter((team) => team.status === "ACTIVE");
        const permitted =
          role === "TEAM_LEAD"
            ? active.filter(
                (team) => team.teamLeadEmployeeId === employeeId,
              )
            : active;

        if (permitted.length > 0) {
          setTeamId(String(permitted[0].id));
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load teams.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingTeams(false);
      });

    return () => {
      cancelled = true;
    };
  }, [role, employeeId]);

  useEffect(() => {
    if (!teamId || !startDate || !endDate || endDate < startDate) {
      setForecast(null);
      return;
    }

    let cancelled = false;

    setLoadingForecast(true);
    setError("");

    getEmployeeCapacityForecast(
      Number(teamId),
      startDate,
      endDate,
    )
      .then((result) => {
        if (!cancelled) setForecast(result);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setForecast(null);
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load the capacity forecast.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingForecast(false);
      });

    return () => {
      cancelled = true;
    };
  }, [teamId, startDate, endDate]);

  const dailyCapacity = forecast?.dailyCapacity ?? [];

  // A critical period is a working day when available FTE
  // is below the team's minimum required FTE.
  const criticalPeriods = useMemo(
    () =>
      dailyCapacity
        .filter((day) => day.capacityGapFte < 0)
        .sort((a, b) => a.date.localeCompare(b.date)),
    [dailyCapacity],
  );

  const totals = useMemo(() => {
    if (dailyCapacity.length === 0) return null;

    const average = (
      selector: (value: DailyCapacity) => number,
    ) =>
      dailyCapacity.reduce(
        (sum, day) => sum + selector(day),
        0,
      ) / dailyCapacity.length;

    return {
      baseline: average((day) => day.baselineFte),
      absent: average((day) => day.absentFte),
      available: average((day) => day.availableFte),
      required: average((day) => day.minRequiredFte),
    };
  }, [dailyCapacity]);

  if (loadingTeams) {
    return (
      <section>
        <p role="status">Loading teams…</p>
      </section>
    );
  }

  return (
    <section className="capacity-page">
      <div className="page-head">
        <div>
          <h2>Capacity Overview</h2>
          <p className="intro">
            Review team availability, critical periods and
            approved absence impact over a selected period.
          </p>
        </div>
      </div>

      <div className="capacity-filters">
        <label>
          Team
          <select
            value={teamId}
            onChange={(event) => setTeamId(event.target.value)}
            disabled={availableTeams.length === 0}
          >
            {availableTeams.length === 0 && (
              <option value="">No available teams</option>
            )}

            {availableTeams.map((team) => (
              <option key={team.id} value={team.id}>
                {team.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          From
          <input
            type="date"
            value={startDate}
            max={endDate}
            onChange={(event) => setStartDate(event.target.value)}
          />
        </label>

        <label>
          To
          <input
            type="date"
            value={endDate}
            min={startDate}
            onChange={(event) => setEndDate(event.target.value)}
          />
        </label>
      </div>

      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}

      {availableTeams.length === 0 && !error && (
        <p className="notice">
          There are no active teams available for your account.
        </p>
      )}

      {loadingForecast && (
        <p role="status">Loading capacity data…</p>
      )}

      {forecast && totals && !loadingForecast && (
        <>
          <div className="capacity-summary-grid">
            <article className="capacity-summary-card">
              <span>Average baseline</span>
              <strong>{formatFte(totals.baseline)}</strong>
              <small>Team capacity before absences</small>
            </article>

            <article className="capacity-summary-card">
              <span>Average absent</span>
              <strong>{formatFte(totals.absent)}</strong>
              <small>Approved absence impact</small>
            </article>

            <article className="capacity-summary-card">
              <span>Average available</span>
              <strong>{formatFte(totals.available)}</strong>
              <small>Capacity after absences</small>
            </article>

            <article className="capacity-summary-card">
              <span>Average required</span>
              <strong>{formatFte(totals.required)}</strong>
              <small>Minimum required capacity</small>
            </article>
          </div>

          {/* Critical Periods */}
          <div className="capacity-section-heading">
            <h3>Critical Periods</h3>
            <span>
              {criticalPeriods.length} day
              {criticalPeriods.length === 1 ? "" : "s"} below minimum
            </span>
          </div>

          {criticalPeriods.length > 0 ? (
            <div className="critical-period-list">
              {criticalPeriods.map((day) => (
                <article
                  className="critical-period-card"
                  key={day.date}
                >
                  <div className="critical-period-date">
                    <strong>{formatDate(day.date)}</strong>
                    <span className="critical-period-status">
                      Below minimum
                    </span>
                  </div>

                  <div className="critical-period-details">
                    <span>
                      Available:{" "}
                      <strong>{formatFte(day.availableFte)}</strong>
                    </span>

                    <span>
                      Required:{" "}
                      <strong>{formatFte(day.minRequiredFte)}</strong>
                    </span>

                    <span>
                      Shortfall:{" "}
                      <strong>
                        {formatFte(Math.abs(day.capacityGapFte))}
                      </strong>
                    </span>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <div className="critical-period-empty">
              No critical periods found. Available capacity meets
              the minimum requirement on every working day in
              this period.
            </div>
          )}

          {/* Daily Capacity */}
          <div className="capacity-section-heading">
            <h3>Daily Capacity</h3>
            <span>
              {dailyCapacity.length} days · {forecast.absences.length}{" "}
              approved absence records
            </span>
          </div>

          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th className="num">Baseline</th>
                  <th className="num">Absent</th>
                  <th className="num">Available</th>
                  <th className="num">Required</th>
                  <th className="num">Gap</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {dailyCapacity.map((day) => {
                  const shortfall = day.capacityGapFte < 0;

                  return (
                    <tr
                      key={day.date}
                      className={
                        shortfall ? "capacity-critical-row" : ""
                      }
                    >
                      <td>{formatDate(day.date)}</td>
                      <td className="num">
                        {day.baselineFte.toFixed(2)}
                      </td>
                      <td className="num">
                        {day.absentFte.toFixed(2)}
                      </td>
                      <td className="num">
                        {day.availableFte.toFixed(2)}
                      </td>
                      <td className="num">
                        {day.minRequiredFte.toFixed(2)}
                      </td>
                      <td className="num">
                        {day.capacityGapFte > 0 ? "+" : ""}
                        {day.capacityGapFte.toFixed(2)}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            shortfall ? "badge-inactive" : ""
                          }`}
                        >
                          {shortfall ? "Below minimum" : "Sufficient"}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <p className="capacity-footnote">
            A negative capacity gap means available FTE is below
            the team's minimum requirement. Critical periods are
            identified using the backend forecast calculation.
          </p>
        </>
      )}
    </section>
  );
}
