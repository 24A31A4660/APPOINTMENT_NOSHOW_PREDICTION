import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import AppLayout from './layouts/AppLayout';
import ProtectedRoute from './components/ProtectedRoute';
import CustomCursor from './components/CustomCursor';
import ColdStartBanner from './components/ColdStartBanner';
import { useAuth } from './contexts/AuthContext';
import { ROUTE_PERMISSION_BY_PATH } from './config/permissions';
import Login from './pages/Login';
import Signup from './pages/Signup';
import Dashboard from './pages/Dashboard';
import DatasetIntelligence from './pages/DatasetIntelligence';
import AppointmentManagement from './pages/AppointmentManagement';
import IndividualPrediction from './pages/IndividualPrediction';
import BatchPrediction from './pages/BatchPrediction';
import AIExplainability from './pages/AIExplainability';
import WhatIfAnalysis from './pages/WhatIfAnalysis';
import ModelLeaderboard from './pages/ModelLeaderboard';
import PerformanceAnalytics from './pages/PerformanceAnalytics';
import AblationStudy from './pages/AblationStudy';
import SmartIntervention from './pages/SmartIntervention';
import ImpactSimulator from './pages/ImpactSimulator';
import FairnessAnalysis from './pages/FairnessAnalysis';
import ModelLimitations from './pages/ModelLimitations';
import ModelMonitoring from './pages/ModelMonitoring';
import Documentation from './pages/Documentation';
import AboutDeveloper from './pages/AboutDeveloper';
import NotImplemented from './pages/NotImplemented';
import UserManagement from './pages/UserManagement';
import AuditLog from './pages/AuditLog';

function P({ perm, children }: { perm?: string; children: React.ReactNode }) {
  return <ProtectedRoute permission={perm}>{children}</ProtectedRoute>;
}

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth();
  const location = useLocation();
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  return <>{children}</>;
}

function LoginRoute() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();
  if (isAuthenticated) {
    const from = (location.state as { from?: { pathname?: string; search?: string } } | null)?.from;
    const dest = from?.pathname && from.pathname !== '/login'
      ? `${from.pathname}${from.search ?? ''}`
      : '/';
    return <Navigate to={dest} replace />;
  }
  return <Login />;
}

function SignupRoute() {
  const { isAuthenticated } = useAuth();
  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }
  return <Signup />;
}

export default function App() {
  return (
    <>
      <CustomCursor />
      <ColdStartBanner />
      <Routes>
        <Route path="/login" element={<LoginRoute />} />
        <Route path="/signup" element={<SignupRoute />} />
        <Route path="/dashboard" element={<Navigate to="/" replace />} />
        <Route
          path="/"
          element={
            <RequireAuth>
              <AppLayout />
            </RequireAuth>
          }
        >
          <Route index element={<P perm={ROUTE_PERMISSION_BY_PATH['/']}><Dashboard /></P>} />
          <Route path="dataset" element={<P perm={ROUTE_PERMISSION_BY_PATH['/dataset']}><DatasetIntelligence /></P>} />
          <Route path="appointments" element={<P perm={ROUTE_PERMISSION_BY_PATH['/appointments']}><AppointmentManagement /></P>} />
          <Route path="predict" element={<P perm={ROUTE_PERMISSION_BY_PATH['/predict']}><IndividualPrediction /></P>} />
          <Route path="batch" element={<P perm={ROUTE_PERMISSION_BY_PATH['/batch']}><BatchPrediction /></P>} />
          <Route path="explainability" element={<P perm={ROUTE_PERMISSION_BY_PATH['/explainability']}><AIExplainability /></P>} />
          <Route path="what-if" element={<P perm={ROUTE_PERMISSION_BY_PATH['/what-if']}><WhatIfAnalysis /></P>} />
          <Route path="uncertainty" element={<P perm={ROUTE_PERMISSION_BY_PATH['/uncertainty']}><NotImplemented title="Prediction Uncertainty" /></P>} />
          <Route path="leaderboard" element={<P perm={ROUTE_PERMISSION_BY_PATH['/leaderboard']}><ModelLeaderboard /></P>} />
          <Route path="performance" element={<P perm={ROUTE_PERMISSION_BY_PATH['/performance']}><PerformanceAnalytics /></P>} />
          <Route path="ablation" element={<P perm={ROUTE_PERMISSION_BY_PATH['/ablation']}><AblationStudy /></P>} />
          <Route path="monitoring" element={<P perm={ROUTE_PERMISSION_BY_PATH['/monitoring']}><ModelMonitoring /></P>} />
          <Route path="interventions" element={<P perm={ROUTE_PERMISSION_BY_PATH['/interventions']}><SmartIntervention /></P>} />
          <Route path="simulator" element={<P perm={ROUTE_PERMISSION_BY_PATH['/simulator']}><ImpactSimulator /></P>} />
          <Route path="fairness" element={<P perm={ROUTE_PERMISSION_BY_PATH['/fairness']}><FairnessAnalysis /></P>} />
          <Route path="limitations" element={<P perm={ROUTE_PERMISSION_BY_PATH['/limitations']}><ModelLimitations /></P>} />
          <Route path="docs" element={<P perm={ROUTE_PERMISSION_BY_PATH['/docs']}><Documentation /></P>} />
          <Route path="about" element={<P><AboutDeveloper /></P>} />
          <Route path="users" element={<P perm={ROUTE_PERMISSION_BY_PATH['/users']}><UserManagement /></P>} />
          <Route path="audit" element={<P perm={ROUTE_PERMISSION_BY_PATH['/audit']}><AuditLog /></P>} />
        </Route>
      </Routes>
    </>
  );
}
