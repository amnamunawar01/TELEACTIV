import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CalendarClock,
  Check,
  CheckCircle2,
  Eye,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  PhoneCall,
  Search,
  UserRound,
  Users,
  X,
} from 'lucide-react';
import { apiFetch } from '../api/client';
import { ComingSoonCard } from '../components/ComingSoonPanel';
import { TopbarControls } from '../components/NotificationBell';
import { StatusBadge, UrgencyBadge } from '../components/UrgencyBadge';
import { useAuth } from '../context/AuthContext';

function fmtDate(val) {
  if (!val) return '';
  const d = new Date(val);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString();
}

export default function DoctorPortal() {
  const { user, logout, refreshUser, liveVersion } = useAuth();
  const [tab, setTab] = useState('dashboard'); // dashboard | patients | consultations | prescriptions | profile
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [consultations, setConsultations] = useState([]);
  const [patients, setPatients] = useState([]);
  const [patientSearch, setPatientSearch] = useState('');
  const [detailReq, setDetailReq] = useState(null);
  const [doctorNotes, setDoctorNotes] = useState('');
  const [actionBusy, setActionBusy] = useState(false);
  const [availBusy, setAvailBusy] = useState(false);
  const [bannerMsg, setBannerMsg] = useState('');
  const [bannerErr, setBannerErr] = useState('');

  // Doctor Profile form (SRS Fig 3.5)
  const [profForm, setProfForm] = useState({
    full_name: user.full_name || '',
    specialization: user.specialization || '',
    qualifications: user.qualifications || '',
    experience_years: user.experience_years ?? 0,
    consultation_fee_pkr: user.consultation_fee_pkr ?? 1500,
    clinic_city: user.clinic_city || '',
    languages: (user.doctor_languages || ['English', 'Urdu']).join(', '),
    bio: user.bio || '',
  });
  const [profBusy, setProfBusy] = useState(false);

  const loadQueue = useCallback(async () => {
    try {
      const data = await apiFetch('/api/consultations');
      setConsultations(data.consultations || []);
      setPatients(data.patients || []);
    } catch (err) {
      setBannerErr(err.message);
    }
  }, []);

  useEffect(() => {
    loadQueue();
  }, [loadQueue, liveVersion]);

  async function toggleAvailability() {
    setAvailBusy(true);
    setBannerErr('');
    try {
      await apiFetch('/api/doctors/me/availability', {
        method: 'PATCH',
        body: { is_available: !user.is_available },
      });
      await refreshUser();
      setBannerMsg(!user.is_available ? 'You are now marked Available for consultation requests.' : 'You are now marked Offline.');
    } catch (err) {
      setBannerErr(err.message);
    } finally {
      setAvailBusy(false);
    }
  }

  async function handleAction(reqId, action) {
    setActionBusy(true);
    setBannerErr('');
    setBannerMsg('');
    try {
      const res = await apiFetch(`/api/consultations/${reqId}/${action}`, {
        method: 'POST',
        body: { doctor_notes: doctorNotes.trim() },
      });
      setBannerMsg(res.message);
      setDetailReq(null);
      setDoctorNotes('');
      await Promise.all([loadQueue(), refreshUser()]);
    } catch (err) {
      setBannerErr(err.message);
    } finally {
      setActionBusy(false);
    }
  }

  async function saveDoctorProfile(e) {
    e.preventDefault();
    setProfBusy(true);
    setBannerErr('');
    setBannerMsg('');
    try {
      await apiFetch('/api/doctors/me/profile', {
        method: 'PATCH',
        body: {
          full_name: profForm.full_name.trim(),
          specialization: profForm.specialization.trim(),
          qualifications: profForm.qualifications.trim(),
          experience_years: Number(profForm.experience_years) || 0,
          consultation_fee_pkr: Number(profForm.consultation_fee_pkr) || 0,
          clinic_city: profForm.clinic_city.trim(),
          languages: profForm.languages.split(',').map((s) => s.trim()).filter(Boolean),
          bio: profForm.bio.trim(),
        },
      });
      await refreshUser();
      setBannerMsg('Doctor profile saved successfully.');
    } catch (err) {
      setBannerErr(err.message);
    } finally {
      setProfBusy(false);
    }
  }

  const incoming = consultations.filter((c) => c.status === 'pending' || c.status === 'accepted');
  const history = consultations.filter((c) => c.status !== 'pending' && c.status !== 'accepted');
  const pendingCount = consultations.filter((c) => c.status === 'pending').length;
  const acceptedCount = consultations.filter((c) => c.status === 'accepted').length;
  const completedCount = consultations.filter((c) => c.status === 'completed').length;

  const filteredPatients = patients.filter((p) => {
    const q = patientSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      (p.patient_name || '').toLowerCase().includes(q) ||
      (p.patient_id || '').toLowerCase().includes(q) ||
      (p.latest_title || '').toLowerCase().includes(q)
    );
  });

  const isApproved = user.approval_status === 'approved';

  // Exact SRS Fig 3.5–3.8 sidebar items
  const navItems = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'patients', label: 'Patients', icon: Users, count: patients.length },
    { id: 'consultations', label: 'Consultations', icon: CalendarClock, count: pendingCount },
    { id: 'prescriptions', label: 'Prescriptions', icon: FileText, pill: 'Soon' },
    { id: 'profile', label: 'Profile', icon: UserRound },
  ];

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="row-between">
          <div className="brand">
            <span className="brand-mark">+</span>
            <span>TeleACTIV</span>
          </div>
          <button type="button" className="btn btn-ghost mobile-menu-btn" onClick={() => setSidebarOpen(false)} aria-label="Close navigation">
            <X size={18} />
          </button>
        </div>

        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${tab === item.id ? 'active' : ''}`}
              onClick={() => {
                setTab(item.id);
                setSidebarOpen(false);
                setBannerErr('');
                setBannerMsg('');
              }}
            >
              <span className="nav-item-left">
                <Icon size={17} />
                <span>{item.label}</span>
              </span>
              {item.pill ? (
                <span className="nav-pill">{item.pill}</span>
              ) : item.count > 0 ? (
                <span className="nav-pill">{item.count}</span>
              ) : null}
            </button>
          );
        })}

        <div className="sidebar-footer">
          <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
            <LogOut size={15} /> Logout
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="row">
            <button type="button" className="btn btn-secondary btn-sm mobile-menu-btn" onClick={() => setSidebarOpen(true)} aria-label="Open menu">
              <Menu size={16} />
            </button>
            <div>
              <strong>{user.full_name}</strong>
              <span className="muted" style={{ marginLeft: 8 }}>
                {user.specialization} · {user.doctor_code}
              </span>
            </div>
          </div>

          <div className="topbar-right">
            <button
              type="button"
              className={`btn btn-sm ${user.is_available ? 'btn-primary' : 'btn-secondary'}`}
              onClick={toggleAvailability}
              disabled={availBusy}
            >
              {user.is_available ? '● Available' : '○ Offline'}
            </button>
            <TopbarControls />
          </div>
        </header>

        <main className="page-content">
          {!isApproved && (
            <div className="banner banner-warn" role="alert">
              <span>
                <strong>Account Pending Approval ({user.approval_status}):</strong> An administrator must approve your medical credentials before patients can discover your profile or send consultation requests.
              </span>
            </div>
          )}

          {bannerErr && <div className="banner banner-error" role="alert"><span>{bannerErr}</span><button type="button" className="btn btn-ghost btn-sm" onClick={() => setBannerErr('')}>✕</button></div>}
          {bannerMsg && <div className="banner banner-success" role="status"><span>{bannerMsg}</span><button type="button" className="btn btn-ghost btn-sm" onClick={() => setBannerMsg('')}>✕</button></div>}

          {/* ===================== TAB 1: DASHBOARD ===================== */}
          {tab === 'dashboard' && (
            <div className="stack">
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Pending Queue</div>
                  <div className="kpi-value">{pendingCount}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Active Accepted</div>
                  <div className="kpi-value">{acceptedCount}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Completed</div>
                  <div className="kpi-value">{completedCount}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Requested Patients</div>
                  <div className="kpi-value">{patients.length}</div>
                </div>
              </div>

              <section className="card stack">
                <div className="row-between">
                  <div>
                    <h2>Priority Patient Queue</h2>
                    <p className="muted" style={{ margin: '4px 0 0' }}>
                      Sorted automatically by urgency (Emergency → Urgent → See a Doctor Soon → Self-Care), then waiting time.
                    </p>
                  </div>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTab('consultations')}>
                    View All Consultations
                  </button>
                </div>

                {incoming.length === 0 ? (
                  <p className="muted">No pending or active consultation requests right now.</p>
                ) : (
                  incoming.slice(0, 6).map((c) => (
                    <div
                      key={c.id}
                      className="row-between"
                      style={{ padding: 14, border: '1px solid var(--border)', borderRadius: 12, background: 'var(--surface-alt)' }}
                    >
                      <div className="stack" style={{ gap: 4 }}>
                        <div className="row">
                          <strong>{c.patient_name}</strong>
                          <UrgencyBadge urgency={c.urgency} />
                          <StatusBadge status={c.status} />
                        </div>
                        <span style={{ fontSize: 13.5 }}>{c.triage_snapshot?.title}</span>
                        <span className="muted">Requested: {fmtDate(c.created_at)}</span>
                      </div>
                      <div className="row">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => { setDetailReq(c); setDoctorNotes(c.doctor_notes || ''); }}
                        >
                          <Eye size={14} /> View Details
                        </button>
                        {c.status === 'pending' && isApproved && (
                          <>
                            <button type="button" className="btn btn-primary btn-sm" disabled={actionBusy} onClick={() => handleAction(c.id, 'accept')}>
                              <Check size={14} /> Accept
                            </button>
                            <button type="button" className="btn btn-danger btn-sm" disabled={actionBusy} onClick={() => handleAction(c.id, 'decline')}>
                              <X size={14} /> Decline
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </section>

              <div className="grid-2">
                <ComingSoonCard
                  type="audio"
                  title="Audio Consultation Console"
                  description="Live browser audio consultations (SRS FR-13) will connect directly from accepted requests in Module 2. No fake calls are simulated."
                  actionLabel="Launch Audio Room"
                />
                <ComingSoonCard
                  type="stress"
                  title="Real-Time Vocal Stress Indicators"
                  description="Supportive communication cues analyzed during live calls without storing raw audio (SRS FR-14) will appear here in Module 2. Zero fake stress readings are shown."
                />
              </div>
            </div>
          )}

          {/* ===================== TAB 2: PATIENTS (SRS FIG 3.8) ===================== */}
          {tab === 'patients' && (
            <section className="card stack">
              <div className="row-between">
                <div>
                  <h2>Patients</h2>
                  <p className="muted" style={{ margin: '4px 0 0' }}>
                    Showing only patients who have explicitly requested a consultation with you.
                  </p>
                </div>
              </div>

              <div style={{ position: 'relative', maxWidth: 420 }}>
                <Search size={15} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--text-muted)' }} />
                <input
                  className="input"
                  style={{ paddingLeft: 36 }}
                  placeholder="Search by patient name or topic..."
                  value={patientSearch}
                  onChange={(e) => setPatientSearch(e.target.value)}
                />
              </div>

              {filteredPatients.length === 0 ? (
                <p className="muted">No patients found.</p>
              ) : (
                <div className="stack">
                  {filteredPatients.map((p) => {
                    const latestReq = consultations.find((c) => c.id === p.latest_request_id);
                    return (
                      <div
                        key={p.patient_id}
                        className="row-between"
                        style={{ padding: 14, border: '1px solid var(--border)', borderRadius: 12, background: 'var(--surface-alt)' }}
                      >
                        <div>
                          <strong>{p.patient_name}</strong>
                          <div className="muted">
                            {p.patient_age ? `Age ${p.patient_age}` : 'Age N/A'} · Latest: {p.latest_title} · {fmtDate(p.last_requested_at)}
                          </div>
                        </div>
                        <div className="row">
                          <UrgencyBadge urgency={p.latest_urgency} />
                          {latestReq && (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => { setDetailReq(latestReq); setDoctorNotes(latestReq.doctor_notes || ''); }}
                            >
                              View Details
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          )}

          {/* ===================== TAB 3: CONSULTATIONS (SRS FIG 3.7) ===================== */}
          {tab === 'consultations' && (
            <div className="stack">
              <section className="card stack">
                <h2>Incoming &amp; Active</h2>
                {incoming.length === 0 ? (
                  <p className="muted">No incoming or active requests.</p>
                ) : (
                  incoming.map((c) => (
                    <div
                      key={c.id}
                      className="row-between"
                      style={{ padding: 14, border: '1px solid var(--border)', borderRadius: 12, background: 'var(--surface-alt)' }}
                    >
                      <div className="stack" style={{ gap: 4 }}>
                        <div className="row">
                          <strong>{c.patient_name}</strong>
                          <UrgencyBadge urgency={c.urgency} />
                          <StatusBadge status={c.status} />
                          <span className="muted">{fmtDate(c.created_at)}</span>
                        </div>
                        <span style={{ fontSize: 13.5 }}>{c.triage_snapshot?.title}</span>
                      </div>
                      <div className="row">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => { setDetailReq(c); setDoctorNotes(c.doctor_notes || ''); }}
                        >
                          View details
                        </button>
                        {c.status === 'pending' && isApproved && (
                          <>
                            <button type="button" className="btn btn-primary btn-sm" disabled={actionBusy} onClick={() => handleAction(c.id, 'accept')}>
                              <Check size={14} /> Accept
                            </button>
                            <button type="button" className="btn btn-danger btn-sm" disabled={actionBusy} onClick={() => handleAction(c.id, 'decline')}>
                              <X size={14} /> Decline
                            </button>
                          </>
                        )}
                        {c.status === 'accepted' && isApproved && (
                          <>
                            <button type="button" className="btn btn-secondary btn-sm" disabled title="Audio calling is coming soon in Module 2">
                              <PhoneCall size={14} /> Audio Call (Coming soon)
                            </button>
                            <button type="button" className="btn btn-primary btn-sm" disabled={actionBusy} onClick={() => handleAction(c.id, 'complete')}>
                              <CheckCircle2 size={14} /> Mark Completed
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </section>

              <section className="card stack">
                <h2>History</h2>
                {history.length === 0 ? (
                  <p className="muted">No completed, declined, or cancelled consultations yet.</p>
                ) : (
                  history.map((c) => (
                    <div
                      key={c.id}
                      className="row-between"
                      style={{ padding: 14, border: '1px solid var(--border)', borderRadius: 12, background: 'var(--surface-alt)' }}
                    >
                      <div className="row">
                        <strong>{c.patient_name}</strong>
                        <UrgencyBadge urgency={c.urgency} />
                        <StatusBadge status={c.status} />
                        <span className="muted">{fmtDate(c.updated_at)}</span>
                      </div>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => { setDetailReq(c); setDoctorNotes(c.doctor_notes || ''); }}
                      >
                        View details
                      </button>
                    </div>
                  ))
                )}
              </section>
            </div>
          )}

          {/* ===================== TAB 4: PRESCRIPTIONS (SRS FIG 3.6 — COMING SOON) ===================== */}
          {tab === 'prescriptions' && (
            <section className="card stack">
              <div className="row-between">
                <div>
                  <h2>Prescriptions</h2>
                  <p className="muted" style={{ margin: '4px 0 0' }}>
                    Electronic prescription creation (SRS Figure 3.6 &amp; FR-15) is scheduled for Module 2.
                  </p>
                </div>
                <span className="badge badge-coming">Coming soon</span>
              </div>

              <div className="banner banner-info">
                <span>
                  This screen previews the SRS prescription workflow. All inputs and actions are intentionally disabled in Module 1, and no fake prescriptions are stored or displayed.
                </span>
              </div>

              <fieldset disabled style={{ border: 'none', padding: 0, margin: 0, opacity: 0.65 }} className="stack">
                <div className="grid-2">
                  <div className="field">
                    <label>Patient</label>
                    <select className="select" defaultValue=""><option value="">Coming soon in Module 2...</option></select>
                  </div>
                  <div className="field">
                    <label>Related consultation (optional)</label>
                    <select className="select" defaultValue=""><option value="">None</option></select>
                  </div>
                  <div className="field">
                    <label>Medication name</label>
                    <input className="input" placeholder="e.g. Paracetamol" />
                  </div>
                  <div className="field">
                    <label>Dosage</label>
                    <input className="input" placeholder="e.g. 500 mg" />
                  </div>
                  <div className="field">
                    <label>Frequency</label>
                    <input className="input" placeholder="e.g. Twice daily" />
                  </div>
                  <div className="field">
                    <label>Duration</label>
                    <input className="input" placeholder="e.g. 5 days" />
                  </div>
                </div>
                <div className="field">
                  <label>Additional instructions</label>
                  <textarea className="textarea" placeholder="Instructions..." />
                </div>
                <div>
                  <button type="button" className="btn btn-primary" disabled>
                    Issue prescription (Coming soon)
                  </button>
                </div>
              </fieldset>
            </section>
          )}

          {/* ===================== TAB 5: PROFILE (SRS FIG 3.5) ===================== */}
          {tab === 'profile' && (
            <section className="card stack">
              <div>
                <h2>Profile</h2>
                <p className="muted" style={{ margin: '4px 0 0' }}>
                  Manage your public doctor details visible to patients in Find a Doctor.
                </p>
              </div>
              <form className="stack" onSubmit={saveDoctorProfile}>
                <div className="grid-2">
                  <div className="field">
                    <label>Doctor name</label>
                    <input className="input" value={profForm.full_name} onChange={(e) => setProfForm({ ...profForm, full_name: e.target.value })} required />
                  </div>
                  <div className="field">
                    <label>Doctor ID</label>
                    <input className="input" value={user.doctor_code || ''} disabled />
                  </div>
                  <div className="field">
                    <label>Email</label>
                    <input className="input" value={user.email} disabled />
                  </div>
                  <div className="field">
                    <label>Specialization</label>
                    <input className="input" value={profForm.specialization} onChange={(e) => setProfForm({ ...profForm, specialization: e.target.value })} required />
                  </div>
                  <div className="field">
                    <label>Qualifications</label>
                    <input className="input" value={profForm.qualifications} onChange={(e) => setProfForm({ ...profForm, qualifications: e.target.value })} required />
                  </div>
                  <div className="field">
                    <label>Experience (years)</label>
                    <input type="number" min={0} max={70} className="input" value={profForm.experience_years} onChange={(e) => setProfForm({ ...profForm, experience_years: e.target.value })} />
                  </div>
                  <div className="field">
                    <label>Consultation Fee (PKR)</label>
                    <input type="number" min={0} max={100000} className="input" value={profForm.consultation_fee_pkr} onChange={(e) => setProfForm({ ...profForm, consultation_fee_pkr: e.target.value })} />
                  </div>
                  <div className="field">
                    <label>City</label>
                    <input className="input" value={profForm.clinic_city} onChange={(e) => setProfForm({ ...profForm, clinic_city: e.target.value })} />
                  </div>
                </div>
                <div className="field">
                  <label>Languages (comma-separated)</label>
                  <input className="input" value={profForm.languages} onChange={(e) => setProfForm({ ...profForm, languages: e.target.value })} />
                </div>
                <div className="field">
                  <label>Bio</label>
                  <textarea className="textarea" value={profForm.bio} onChange={(e) => setProfForm({ ...profForm, bio: e.target.value })} />
                </div>
                <div>
                  <button type="submit" className="btn btn-primary" disabled={profBusy}>
                    {profBusy ? 'Saving...' : 'Save changes'}
                  </button>
                </div>
              </form>
            </section>
          )}
        </main>
      </div>

      {/* Request & Triage Summary Detail Modal */}
      {detailReq && (
        <div className="modal-backdrop" onClick={() => setDetailReq(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Consultation request details">
            <div className="row-between">
              <div>
                <h2>{detailReq.patient_name}</h2>
                <div className="row" style={{ marginTop: 4 }}>
                  <UrgencyBadge urgency={detailReq.urgency} />
                  <StatusBadge status={detailReq.status} />
                  {detailReq.patient_age != null && <span className="chip">Age {detailReq.patient_age}</span>}
                </div>
              </div>
              <button type="button" className="btn btn-ghost" onClick={() => setDetailReq(null)}><X size={18} /></button>
            </div>

            <div style={{ padding: 14, borderRadius: 12, background: 'var(--teal-tint)', border: '1px solid var(--border)' }} className="stack">
              <strong>AI Triage Summary (Shared with Patient Consent)</strong>
              <div><strong>Topic:</strong> {detailReq.triage_snapshot?.title}</div>
              <div><strong>Symptoms:</strong> {detailReq.triage_snapshot?.symptoms_summary}</div>
              {detailReq.triage_snapshot?.symptom_state?.denied_symptoms?.length > 0 && (
                <div><strong>Denied:</strong> {detailReq.triage_snapshot.symptom_state.denied_symptoms.join(', ')}</div>
              )}
              {detailReq.triage_snapshot?.emergency_flags?.length > 0 && (
                <div style={{ color: 'var(--urg-emergency-text)' }}>
                  <strong>Red Flags:</strong> {detailReq.triage_snapshot.emergency_flags.join(', ')}
                </div>
              )}
              {detailReq.triage_snapshot?.reason && <div><strong>Reason:</strong> {detailReq.triage_snapshot.reason}</div>}
              {detailReq.patient_notes && <div><strong>Patient notes:</strong> {detailReq.patient_notes}</div>}
            </div>

            <div style={{ padding: 12, borderRadius: 10, border: '1px dashed var(--border)', opacity: 0.85 }} className="row-between">
              <div className="row">
                <Activity size={16} color="var(--teal)" />
                <span className="muted">Audio Call &amp; Vocal Stress Indicators — Module 2 (no live call active)</span>
              </div>
              <span className="badge badge-coming">Coming soon</span>
            </div>

            {(detailReq.status === 'pending' || detailReq.status === 'accepted') && isApproved && (
              <div className="field">
                <label>Clinical / Consultation Notes (visible to patient)</label>
                <textarea
                  className="textarea"
                  value={doctorNotes}
                  onChange={(e) => setDoctorNotes(e.target.value)}
                  placeholder="Optional advice or follow-up notes..."
                />
              </div>
            )}

            <div className="row" style={{ justifyContent: 'flex-end' }}>
              <button type="button" className="btn btn-secondary" onClick={() => setDetailReq(null)}>Close</button>
              {detailReq.status === 'pending' && isApproved && (
                <>
                  <button type="button" className="btn btn-danger" disabled={actionBusy} onClick={() => handleAction(detailReq.id, 'decline')}>
                    Decline
                  </button>
                  <button type="button" className="btn btn-primary" disabled={actionBusy} onClick={() => handleAction(detailReq.id, 'accept')}>
                    Accept Request
                  </button>
                </>
              )}
              {detailReq.status === 'accepted' && isApproved && (
                <button type="button" className="btn btn-primary" disabled={actionBusy} onClick={() => handleAction(detailReq.id, 'complete')}>
                  Mark Completed
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
