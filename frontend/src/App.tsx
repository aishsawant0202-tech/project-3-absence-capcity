import { useEffect, useState } from "react";
import {
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";

import {
  clearToken,
  getCurrentUser,
  getToken,
  type CurrentUser,
  type DemoUser,
} from "./api/client";

import { Team } from "./api/teams";
import LoginPage from "./pages/LoginPage";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import CreateEmployeePage from "./pages/CreateEmployeePage";
import EditEmployeePage from "./pages/EditEmployeePage";
import EmployeeDetailsPage from "./pages/EmployeeDetailsPage";
import EmployeesPage from "./pages/EmployeesPage";
import MyProfilePage from "./pages/MyProfilePage";
import CreateTeamPage from "./pages/CreateTeamPage";
import EditTeamPage from "./pages/EditTeamPage";
import TeamDetailsPage from "./pages/TeamDetailsPage";
import TeamsPage from "./pages/TeamsPage";
import AbsencesPage from "./pages/AbsencesPage";
import TeamAbsenceCalendarPage from "./pages/TeamAbsenceCalendarPage";
import CoverPlanningPage from "./pages/CoverPlanningPage";
import ExternalExpertsPage from "./pages/ExternalExpertsPage";
import CapacityOverviewPage from "./pages/CapacityOverviewPage";
import "./pages/cover-planning.css";
import ApprovalsPage from "./pages/ApprovalsPage";
import ApprovalDetailPage from "./pages/ApprovalDetailPage";
import AbsenceTypesPage from "./pages/AbsenceTypesPage";
import EntitlementsPage from "./pages/EntitlementsPage";
import BlackoutPeriodsPage from "./pages/BlackoutPeriodsPage";
import SpecialLeavePage from "./pages/SpecialLeavePage";
import DoctorNotesPage from "./pages/DoctorNotesPage";
import NotificationsPage from "./pages/NotificationsPage";
import { listNotifications } from "./api/notifications";

function App() {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [unread, setUnread] = useState(0);
  const location = useLocation();

  async function loadCurrentUser() {
    const token = getToken();

    if (!token) {
      setUser(null);
      setCheckingAuth(false);
      return;
    }

    try {
      const currentUser = await getCurrentUser();
      setUser(currentUser);
    } catch {
      clearToken();
      setUser(null);
    } finally {
      setCheckingAuth(false);
    }
  }

  useEffect(() => {
    void loadCurrentUser();
  }, []);

  useEffect(() => {
    if (!user) {
      setUnread(0);
      return;
    }

    listNotifications(true)
      .then((items) => setUnread(items.length))
      .catch(() => setUnread(0));
  }, [user, location.pathname]);

  function handleLoginSuccess() {
    setCheckingAuth(true);
    void loadCurrentUser();
  }

  function handlePasswordChanged() {
    setCheckingAuth(true);
    void loadCurrentUser();
  }

  function handleLogout() {
    clearToken();
    setUser(null);
  }

  if (checkingAuth) {
    return (
      <main className="container">
        <p>Loading...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route
          path="/login"
          element={<LoginPage onLoginSuccess={handleLoginSuccess} />}
        />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  if (user.must_change_password) {
    return (
      <ChangePasswordPage
        onPasswordChanged={handlePasswordChanged}
      />
    );
  }

  const demoUser: DemoUser = {
    role: user.role,
    employeeId: user.employee_id,
  };

  const canCreate = user.role === "TEAM_LEAD";

  const canViewEmployeeDirectory =
    user.role === "HR_ADMIN" || user.role === "TEAM_LEAD";

  const canApprove =
    user.role === "HR_ADMIN" || user.role === "TEAM_LEAD";

  const isHrAdmin = user.role === "HR_ADMIN";

  return (
    <div className="app-shell">

      {/* LEFT SIDEBAR */}
      <aside className="app-sidebar">

        <div className="sidebar-brand">
          <p className="eyebrow">PROJECT 3</p>
          <h2>Absence &amp; Capacity</h2>
        </div>

        <nav className="main-nav" aria-label="Main">

          <NavLink to="/teams">Teams</NavLink>

          {canViewEmployeeDirectory && (
            <NavLink to="/employees">Employees</NavLink>
          )}

          <NavLink to="/absences">Absences</NavLink>

          {(user.role === "HR_ADMIN" || user.role === "TEAM_LEAD") && (
            <NavLink to="/team-absence-calendar">
              Team Absence Calendar
            </NavLink>
          )}
        {(user.role === "HR_ADMIN" || user.role === "TEAM_LEAD") && (
  <NavLink to="/capacity-overview">
    Capacity Overview
  </NavLink>
)}

          {user.role === "TEAM_LEAD" && (
            <NavLink to="/cover-planning">
              Cover Planning
            </NavLink>
          )}

          {user.role === "TEAM_LEAD" && (
            <NavLink to="/external-experts">
              External experts
            </NavLink>
          )}

          {canApprove && (
            <NavLink to="/approvals">Approvals</NavLink>
          )}

          <NavLink to="/notifications">
            Notifications
            {unread > 0 && (
              <span className="badge"> {unread}</span>
            )}
          </NavLink>

          {isHrAdmin && (
            <>
              <NavLink to="/entitlements">Entitlements</NavLink>
              <NavLink to="/absence-types">Absence types</NavLink>
              <NavLink to="/blackout-periods">Blackout periods</NavLink>
              <NavLink to="/special-leave">Special leave</NavLink>
              <NavLink to="/doctor-notes">Doctor's notes</NavLink>
            </>
          )}

          <NavLink to="/my-profile">My profile</NavLink>

        </nav>

        <div className="sidebar-user">
          <div className="sidebar-user-info">
            <span>Logged in as</span>
            <strong>
              {user.first_name} {user.last_name}
            </strong>
            <small>{user.role}</small>
          </div>

          <button onClick={handleLogout}>Logout</button>
        </div>

      </aside>

      {/* RIGHT MAIN CONTENT */}
      <div className="app-main">

        <main className="app-content">
          <Routes>

            <Route
              path="/"
              element={<Navigate to="/teams" replace />}
            />

            <Route
              path="/login"
              element={<Navigate to="/teams" replace />}
            />

            <Route
              path="/change-password"
              element={<Navigate to="/teams" replace />}
            />

            {/* Teams */}
            <Route
              path="/teams"
              element={
                <TeamsRoute
                  canCreate={canCreate}
                  employeeId={user.employee_id}
                />
              }
            />

            <Route
              path="/teams/new"
              element={<CreateTeamRoute canCreate={canCreate} />}
            />

            <Route
              path="/teams/:teamId"
              element={
                <TeamDetailsPage
                  key={`${user.role}-${user.employee_id}`}
                  user={demoUser}
                />
              }
            />

            <Route
              path="/teams/:teamId/edit"
              element={<EditTeamPage user={demoUser} />}
            />

            {/* Employee Management */}
            <Route
              path="/employees"
              element={<EmployeesPage user={demoUser} />}
            />

            <Route
              path="/employees/new"
              element={<CreateEmployeePage user={demoUser} />}
            />

            <Route
              path="/employees/:employeeId"
              element={
                <EmployeeDetailsPage
                  key={`${user.role}-${user.employee_id}`}
                  user={demoUser}
                />
              }
            />

            <Route
              path="/employees/:employeeId/edit"
              element={<EditEmployeePage user={demoUser} />}
            />

            {/* Profile */}
            <Route
              path="/my-profile"
              element={
                <MyProfilePage
                  key={`${user.role}-${user.employee_id}`}
                />
              }
            />

            {/* Absences */}
            <Route
              path="/absences"
              element={<AbsencesPage employeeId={user.employee_id} />}
            />

            <Route
              path="/team-absence-calendar"
              element={<TeamAbsenceCalendarPage />}
            />

{(user.role === "HR_ADMIN" || user.role === "TEAM_LEAD") && (
  <Route
    path="/capacity-overview"
    element={
      <CapacityOverviewPage
        role={user.role}
        employeeId={user.employee_id}
      />
    }
  />
)}
            {user.role === "TEAM_LEAD" && (
              <Route
                path="/cover-planning"
                element={<CoverPlanningPage user={demoUser} />}
              />
            )}

            {/* External experts from Group 6 (Member 3, Sprint 3, US-S3-02) */}
            {user.role === "TEAM_LEAD" && (
              <Route
                path="/external-experts"
                element={<ExternalExpertsPage user={demoUser} />}
              />
            )}

            {/* Notifications */}
            <Route
              path="/notifications"
              element={
                <NotificationsPage
                  onChanged={() =>
                    setUnread((n) => Math.max(0, n - 1))
                  }
                />
              }
            />

            {/* Approvals */}
            {canApprove && (
              <>
                <Route
                  path="/approvals"
                  element={
                    <ApprovalsRoute
                      key={`${user.role}-${user.employee_id}`}
                      isHr={user.role === "HR_ADMIN"}
                    />
                  }
                />

                <Route
                  path="/approvals/:requestId"
                  element={<ApprovalDetailRoute />}
                />
              </>
            )}

            {/* HR Administration */}
            {isHrAdmin && (
              <>
                <Route
                  path="/entitlements"
                  element={<EntitlementsPage />}
                />

                <Route
                  path="/absence-types"
                  element={<AbsenceTypesPage />}
                />

                <Route
                  path="/blackout-periods"
                  element={<BlackoutPeriodsPage />}
                />

                <Route
                  path="/special-leave"
                  element={<SpecialLeavePage />}
                />

                <Route
                  path="/doctor-notes"
                  element={<DoctorNotesPage />}
                />
              </>
            )}

            <Route path="*" element={<PageNotFound />} />

          </Routes>
        </main>

      </div>
    </div>
  );
}

function ApprovalsRoute({ isHr }: { isHr: boolean }) {
  const navigate = useNavigate();
  const message = (useLocation().state as { message?: string } | null)?.message;

  return (
    <ApprovalsPage
      isHr={isHr}
      message={message}
      onOpen={(id) => navigate(`/approvals/${id}`)}
    />
  );
}

function ApprovalDetailRoute() {
  const navigate = useNavigate();

  return (
    <ApprovalDetailPage
      onDecided={(message) =>
        navigate("/approvals", { state: { message } })
      }
    />
  );
}

function TeamsRoute({
  canCreate,
  employeeId,
}: {
  canCreate: boolean;
  employeeId: number;
}) {
  const navigate = useNavigate();

  const created =
    (useLocation().state as { created?: Team } | null)?.created ?? null;

  return (
    <TeamsPage
      created={created}
      canCreate={canCreate}
      employeeId={employeeId}
      onCreate={() => navigate("/teams/new")}
      onOpen={(team) => navigate(`/teams/${team.id}`)}
    />
  );
}

function CreateTeamRoute({ canCreate }: { canCreate: boolean }) {
  const navigate = useNavigate();

  return (
    <CreateTeamPage
      canCreate={canCreate}
      onCreated={(team) =>
        navigate("/teams", { state: { created: team } })
      }
      onCancel={() => navigate("/teams")}
    />
  );
}

function PageNotFound() {
  return (
    <section>
      <h2>Page not found</h2>
      <p>
        <Link to="/teams">← Back to teams</Link>
      </p>
    </section>
  );
}

export default App;