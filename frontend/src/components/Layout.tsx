import { Suspense } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { hasRole, useAuth } from "../auth/AuthContext";
import { useQuestionsEnabled } from "../pages/AskPage";
import { CompareTray } from "./CompareTray";
import { Loading } from "./Feedback";

export function Layout() {
  const { user, ready, logOut } = useAuth();
  const navigate = useNavigate();
  const questions = useQuestionsEnabled();
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="masthead">
        <Link to="/" className="brand">
          ClinicalTrials Intelligence
        </Link>
        <nav aria-label="Main">
          <NavLink to="/" end>
            Search
          </NavLink>
          <NavLink to="/dashboard">Dashboard</NavLink>
          {questions.data?.enabled && <NavLink to="/ask">Ask</NavLink>}
          {user && <NavLink to="/collections">Collections</NavLink>}
          {hasRole(user, "researcher") && <NavLink to="/imports">Imports</NavLink>}
          {hasRole(user, "admin") && <NavLink to="/users">Users</NavLink>}
        </nav>
        <div className="account">
          {user ? (
            <>
              <span title={user.email}>{user.full_name}</span>
              <button
                type="button"
                onClick={() => {
                  void logOut().then(() => navigate("/"));
                }}
              >
                Log out
              </button>
            </>
          ) : (
            ready && <NavLink to="/login">Log in</NavLink>
          )}
        </div>
      </header>
      <main id="main">
        <Suspense fallback={<Loading what="page" />}>
          <Outlet />
        </Suspense>
      </main>
      <CompareTray />
      <footer>
        Data from <a href="https://clinicaltrials.gov">ClinicalTrials.gov</a>, U.S. National Library of
        Medicine, which does not endorse this site. For research and education only. This is not medical
        advice.
      </footer>
    </>
  );
}
