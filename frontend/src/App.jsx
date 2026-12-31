import { AuthProvider, useAuth } from './context/AuthContext';
import AdminPortal from './pages/AdminPortal';
import AuthPage from './pages/AuthPage';
import DoctorPortal from './pages/DoctorPortal';
import PatientPortal from './pages/PatientPortal';

function AppRouter() {
  const { user, bootstrapping } = useAuth();

  if (bootstrapping) {
    return (
      <div className="auth-page">
        <div className="brand">
          <span className="brand-mark">+</span>
          <span>TeleACTIV</span>
        </div>
        <p className="muted">Restoring your secure session...</p>
      </div>
    );
  }

  if (!user) return <AuthPage />;
  if (user.role === 'doctor') return <DoctorPortal />;
  if (user.role === 'admin') return <AdminPortal />;
  return <PatientPortal />;
}

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}
