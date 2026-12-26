import { type ComponentType, lazy } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router";
import type { Role } from "./api/types";
import { hasRole, useAuth } from "./auth/AuthContext";
import { Empty, Loading } from "./components/Feedback";
import { Layout } from "./components/Layout";
import { AskPage } from "./pages/AskPage";
import { CollectionPage } from "./pages/CollectionPage";
import { CollectionsPage } from "./pages/CollectionsPage";
import { ComparePage } from "./pages/ComparePage";
import { ImportsPage } from "./pages/ImportsPage";
import { LoginPage } from "./pages/LoginPage";
import { SearchPage } from "./pages/SearchPage";
import { TrialPage } from "./pages/TrialPage";
import { UsersPage } from "./pages/UsersPage";

// The chart library is the largest dependency, so only dashboard visitors download it.
const DashboardPage = lazy(() => import("./pages/DashboardPage"));

function Guarded({ role, page: Page }: { role: Role; page: ComponentType }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <Loading what="your account" />;
  if (!user) return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  if (!hasRole(user, role)) {
    return (
      <Empty title={`This page needs the ${role} role`}>
        <p>Ask an admin to change your role.</p>
      </Empty>
    );
  }
  return <Page />;
}

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<SearchPage />} />
        <Route path="trials/:nctId" element={<TrialPage />} />
        <Route path="compare" element={<ComparePage />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="ask" element={<AskPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="collections" element={<Guarded role="viewer" page={CollectionsPage} />} />
        <Route path="collections/:id" element={<Guarded role="viewer" page={CollectionPage} />} />
        <Route path="imports" element={<Guarded role="researcher" page={ImportsPage} />} />
        <Route path="users" element={<Guarded role="admin" page={UsersPage} />} />
        <Route
          path="*"
          element={
            <Empty title="There is no page here">
              <Link to="/">Go to search</Link>
            </Empty>
          }
        />
      </Route>
    </Routes>
  );
}
