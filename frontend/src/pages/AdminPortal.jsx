import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, LogOut, ShieldCheck, XCircle } from 'lucide-react';
import { apiFetch } from '../api/client';
import { TopbarControls } from '../components/NotificationBell';
import { StatusBadge } from '../components/UrgencyBadge';
import { useAuth } from '../context/AuthContext';

export default function AdminPortal() {
  const { user, logout, refreshUser } = useAuth();
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadDoctors = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await apiFetch('/api/admin/doctors');
      setDoctors(data.doctors || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDoctors();
  }, [loadDoctors]);

  async function decide(doctorId, status) {
    setBusyId(doctorId);
    setError('');
    setMessage('');
    try {
      const res = await apiFetch(`/api/admin/doctors/${doctorId}/approval`, {
        method: 'POST',
        body: { status },
      });
      setMessage(res.message);
      await loadDoctors();
      await refreshUser();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  const pending = doctors.filter((d) => d.approval_status === 'pending');
  const approved = doctors.filter((d) => d.approval_status === 'approved');

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">+</span>
          <span>TeleACTIV</span>
        </div>
        <button type="button" className="nav-item active">
          <span className="nav-item-left"><ShieldCheck size={17} /> Doctor Approvals</span>
          {pending.length > 0 && <span className="nav-pill">{pending.length}</span>}
        </button>
        <div className="sidebar-footer">
          <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
            <LogOut size={15} /> Log out
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div>
            <strong>Administrator Console</strong>
            <span className="muted" style={{ marginLeft: 10 }}>Doctor Verification & Access Control</span>
          </div>
          <div className="topbar-right">
            <TopbarControls />
            <span className="chip">{user.full_name}</span>
          </div>
        </header>

        <main className="page-content">
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Pending Verification</div>
              <div className="kpi-value">{pending.length}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Approved Doctors</div>
              <div className="kpi-value">{approved.length}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Total Doctor Accounts</div>
              <div className="kpi-value">{doctors.length}</div>
            </div>
          </div>

          {error && <div className="banner banner-error" role="alert">{error}</div>}
          {message && <div className="banner banner-success" role="status">{message}</div>}

          <section className="card">
            <div className="row-between" style={{ marginBottom: 16 }}>
              <div>
                <h2>Doctor Account Applications</h2>
                <p className="muted" style={{ margin: '4px 0 0' }}>
                  Approve verified doctors so patients can discover them and send consultation requests.
                </p>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={loadDoctors}>Refresh</button>
            </div>

            {loading ? (
              <p className="muted">Loading doctor applications...</p>
            ) : (
              <div className="stack">
                {doctors.map((d) => (
                  <div
                    key={d.user_id}
                    className="row-between"
                    style={{ padding: 14, border: '1px solid var(--border)', borderRadius: 12, background: 'var(--surface-alt)' }}
                  >
                    <div className="stack" style={{ gap: 4 }}>
                      <div className="row">
                        <strong>{d.full_name}</strong>
                        <span className="chip">{d.doctor_code}</span>
                        <StatusBadge status={d.approval_status} />
                      </div>
                      <span className="muted">
                        {d.specialization} · {d.qualifications} · License: {d.license_number} · {d.experience_years} yrs · PKR {d.consultation_fee_pkr}
                      </span>
                      <span className="muted">{d.email} · {d.clinic_city}</span>
                    </div>
                    <div className="row">
                      {d.approval_status !== 'approved' && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={busyId === d.user_id}
                          onClick={() => decide(d.user_id, 'approved')}
                        >
                          <CheckCircle2 size={15} /> Approve
                        </button>
                      )}
                      {d.approval_status !== 'rejected' && (
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          disabled={busyId === d.user_id}
                          onClick={() => decide(d.user_id, 'rejected')}
                        >
                          <XCircle size={15} /> Reject
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}
