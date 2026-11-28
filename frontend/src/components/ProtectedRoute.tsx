/* frontend/src/components/ProtectedRoute.tsx — Route guard by permission */
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import AccessDenied from '../pages/AccessDenied';

interface Props {
  permission?: string;
  children: React.ReactNode;
}

export default function ProtectedRoute({ permission, children }: Props) {
  const { isAuthenticated, hasPermission } = useAuth();
  const location = useLocation();

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (permission && !hasPermission(permission)) {
    return <AccessDenied />;
  }

  return <>{children}</>;
}
