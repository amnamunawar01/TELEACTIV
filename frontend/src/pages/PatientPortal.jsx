import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertOctagon,
  CalendarClock,
  CheckCircle2,
  Download,
  Edit3,
  FileText,
  History,
  LogOut,
  Menu,
  MessageSquareHeart,
  Plus,
  Search,
  Send,
  Shield,
  Stethoscope,
  Trash2,
  UserRound,
  X,
} from 'lucide-react';
import { apiFetch, downloadAssessmentFile } from '../api/client';
import { ComingSoonCard } from '../components/ComingSoonPanel';
import { TopbarControls } from '../components/NotificationBell';
import { isUrduText, StatusBadge, UrgencyBadge } from '../components/UrgencyBadge';
import { useAuth } from '../context/AuthContext';

const WELCOME_MSG = {
  id: 'welcome',
  role: 'assistant',
  content:
    "Hello! I'm TeleACTIV's AI symptom triage and health assistant. Tell me what symptoms you're experiencing or ask any health question in English, Urdu (اردو), or Roman Urdu — I will ask one clear follow-up at a time, assign one of four urgency levels, and help match you with the right doctor.",
  metadata: {
    quick_replies: [
      'I have a headache since yesterday',
      'Mujhe 3 din se bukhar aur khansi hai',
      'مجھے پیٹ میں درد ہو رہا ہے',
      'How can a specialist help with migraines?',
    ],
  },
};

function fmtDate(val) {
  if (!val) return '';
  const d = new Date(val);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString();
}

export default function PatientPortal() {
  const { user, logout, refreshUser, liveVersion } = useAuth();
  const [tab, setTab] = useState('chat'); // chat | history | doctors | consultations | prescriptions | profile
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Conversations & Chat
  const [conversations, setConversations] = useState([]);
  const [chatSearch, setChatSearch] = useState('');
  const [activeConv, setActiveConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [chatBusy, setChatBusy] = useState(false);
  const [chatError, setChatError] = useState('');
  const [renamingId, setRenamingId] = useState(null);
  const [renameText, setRenameText] = useState('');
  const messagesEndRef = useRef(null);

  // Assessments & Timeline
  const [assessments, setAssessments] = useState([]);
  const [historyView, setHistoryView] = useState('list'); // list | timeline

  // Find a Doctor
  const [recData, setRecData] = useState(null);
  const [allDoctors, setAllDoctors] = useState([]);
  const [specializations, setSpecializations] = useState([]);
  const [filterSpec, setFilterSpec] = useState('');
  const [filterMaxFee, setFilterMaxFee] = useState('');
  const [filterLang, setFilterLang] = useState('');
  const [filterAvailOnly, setFilterAvailOnly] = useState(false);
  const [emergencyAck, setEmergencyAck] = useState(false);
  const [selectedDoctor, setSelectedDoctor] = useState(null);
  const [requestModalDoctor, setRequestModalDoctor] = useState(null);
  const [consentShare, setConsentShare] = useState(false);
  const [patientNotes, setPatientNotes] = useState('');
  const [reqBusy, setReqBusy] = useState(false);
  const [bannerMsg, setBannerMsg] = useState('');
  const [bannerErr, setBannerErr] = useState('');

  // Consultations
  const [consultations, setConsultations] = useState([]);

  // Profile form
  const [profForm, setProfForm] = useState({
    full_name: user.full_name || '',
    phone: user.phone || '',
    age: user.age ?? '',
    sex: user.sex || '',
    preferred_language: user.preferred_language || 'en',
    chronic_conditions: (user.chronic_conditions || []).join(', '),
    allergies: (user.allergies || []).join(', '),
  });
  const [profBusy, setProfBusy] = useState(false);

  const loadConversations = useCallback(async (q = '') => {
    try {
      const qs = q.trim() ? `?q=${encodeURIComponent(q.trim())}` : '';
      const data = await apiFetch(`/api/conversations${qs}`);
      setConversations(data.conversations || []);
    } catch (err) {
      setChatError(err.message);
    }
  }, []);

  const loadAssessments = useCallback(async () => {
    try {
      const data = await apiFetch('/api/assessments');
      setAssessments(data.assessments || []);
    } catch {
      // ignore
    }
  }, []);

  const loadConsultations = useCallback(async () => {
    try {
      const data = await apiFetch('/api/consultations');
      setConsultations(data.consultations || []);
    } catch {
      // ignore
    }
  }, []);

  const loadDoctorsAndRecs = useCallback(
    async (convId = null, assessId = null) => {
      try {
        const params = new URLSearchParams();
        if (filterSpec) params.set('specialization', filterSpec);
        if (filterMaxFee) params.set('max_fee', filterMaxFee);
        if (filterLang) params.set('language', filterLang);
        if (filterAvailOnly) params.set('available_only', 'true');

        const [listRes, recRes] = await Promise.all([
          apiFetch(`/api/doctors?${params.toString()}`),
          apiFetch(
            `/api/doctors/recommend?${new URLSearchParams({
              ...(convId ? { conversation_id: convId } : {}),
              ...(assessId ? { assessment_id: assessId } : {}),
              ...(filterMaxFee ? { max_fee: filterMaxFee } : {}),
            }).toString()}`
          ),
        ]);
        setAllDoctors(listRes.doctors || []);
        setSpecializations(listRes.specializations || []);
        setRecData(recRes);
        if (!recRes?.is_emergency) setEmergencyAck(true);
      } catch (err) {
        setBannerErr(err.message);
      }
    },
    [filterSpec, filterMaxFee, filterLang, filterAvailOnly]
  );

  useEffect(() => {
    loadConversations(chatSearch);
  }, [loadConversations, chatSearch]);

  useEffect(() => {
    loadAssessments();
    loadConsultations();
  }, [loadAssessments, loadConsultations, liveVersion]);

  useEffect(() => {
    if (tab === 'doctors') {
      loadDoctorsAndRecs(activeConv?.id || null, null);
    }
  }, [tab, loadDoctorsAndRecs, activeConv?.id]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, chatBusy]);

  async function openConversation(convId) {
    setChatError('');
    setChatBusy(true);
    try {
      const data = await apiFetch(`/api/conversations/${convId}`);
      setActiveConv(data.conversation);
      setMessages(data.messages || []);
      setTab('chat');
      setSidebarOpen(false);
    } catch (err) {
      setChatError(err.message);
    } finally {
      setChatBusy(false);
    }
  }

  function startNewChat() {
    setActiveConv(null);
    setMessages([]);
    setDraft('');
    setChatError('');
    setTab('chat');
  }

  async function sendChatMessage(textOverride = null) {
    const content = (textOverride ?? draft).trim();
    if (!content || chatBusy) return;
    setChatBusy(true);
    setChatError('');
    if (!textOverride) setDraft('');

    const optimisticUser = { id: `tmp-${Date.now()}`, role: 'user', content, metadata: {} };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      let convId = activeConv?.id;
      if (!convId) {
        const created = await apiFetch('/api/conversations', { method: 'POST', body: {} });
        convId = created.conversation.id;
        setActiveConv(created.conversation);
      }
      const data = await apiFetch(`/api/conversations/${convId}/messages`, {
        method: 'POST',
        body: { content, use_external_ai: Boolean(user.ai_consent_granted) },
      });
      setActiveConv(data.conversation);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticUser.id),
        data.user_message,
        data.assistant_message,
      ]);
      await Promise.all([loadConversations(chatSearch), loadAssessments(), refreshUser()]);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUser.id));
      setChatError(err.message);
    } finally {
      setChatBusy(false);
    }
  }

  async function handleRename(convId) {
    if (!renameText.trim()) return;
    try {
      const res = await apiFetch(`/api/conversations/${convId}`, {
        method: 'PATCH',
        body: { title: renameText.trim() },
      });
      if (activeConv?.id === convId) setActiveConv(res.conversation);
      setRenamingId(null);
      await Promise.all([loadConversations(chatSearch), loadAssessments()]);
    } catch (err) {
      setChatError(err.message);
    }
  }

  async function handleDeleteConv(convId) {
    if (!window.confirm('Delete this conversation from your chat list? (Any triage summary already sent to a doctor will remain preserved.)')) {
      return;
    }
    try {
      await apiFetch(`/api/conversations/${convId}`, { method: 'DELETE' });
      if (activeConv?.id === convId) startNewChat();
      await Promise.all([loadConversations(chatSearch), loadAssessments(), refreshUser()]);
    } catch (err) {
      setChatError(err.message);
    }
  }

  async function handleConsentToggle(granted) {
    try {
      await apiFetch('/api/auth/consent', { method: 'POST', body: { granted } });
      await refreshUser();
      setBannerMsg(granted ? 'External AI consent granted. No names, emails, or IDs are ever sent to the AI.' : 'External AI turned off. Offline guided triage and red-flag safety remain active.');
    } catch (err) {
      setBannerErr(err.message);
    }
  }

  async function submitConsultationRequest(e) {
    e.preventDefault();
    if (!requestModalDoctor || !consentShare) return;
    setReqBusy(true);
    setBannerErr('');
    setBannerMsg('');
    try {
      const res = await apiFetch('/api/consultations', {
        method: 'POST',
        body: {
          doctor_id: requestModalDoctor.user_id,
          conversation_id: activeConv?.id || null,
          patient_consent_shared: true,
          patient_notes: patientNotes.trim(),
        },
      });
      setBannerMsg(res.message);
      setRequestModalDoctor(null);
      setConsentShare(false);
      setPatientNotes('');
      await Promise.all([loadConsultations(), refreshUser()]);
      setTab('consultations');
    } catch (err) {
      setBannerErr(err.message);
    } finally {
      setReqBusy(false);
    }
  }

  async function cancelConsultation(id) {
    setBannerErr('');
    setBannerMsg('');
    try {
      const res = await apiFetch(`/api/consultations/${id}/cancel`, { method: 'POST' });
      setBannerMsg(res.message);
      await Promise.all([loadConsultations(), refreshUser()]);
    } catch (err) {
      setBannerErr(err.message);
    }
  }

  async function saveProfile(e) {
    e.preventDefault();
    setProfBusy(true);
    setBannerErr('');
    setBannerMsg('');
    try {
      await apiFetch('/api/auth/profile', {
        method: 'PATCH',
        body: {
          full_name: profForm.full_name.trim(),
          phone: profForm.phone.trim() || null,
          age: profForm.age === '' ? null : Number(profForm.age),
          sex: profForm.sex || null,
          preferred_language: profForm.preferred_language,
          chronic_conditions: profForm.chronic_conditions.split(',').map((s) => s.trim()).filter(Boolean),
          allergies: profForm.allergies.split(',').map((s) => s.trim()).filter(Boolean),
        },
      });
      await refreshUser();
      setBannerMsg('Profile saved successfully.');
    } catch (err) {
      setBannerErr(err.message);
    } finally {
      setProfBusy(false);
    }
  }

  const state = activeConv?.symptom_state || {};
  const triageSummary = activeConv?.triage_summary || {};
  const displayMessages = messages.length > 0 ? messages : [WELCOME_MSG];
  const latestAssistant = [...displayMessages].reverse().find((m) => m.role === 'assistant');
  const quickReplies = latestAssistant?.metadata?.quick_replies || [];

  const navItems = [
    { id: 'chat', label: 'Symptom Chat', icon: MessageSquareHeart, count: user.counts?.conversations },
    { id: 'history', label: 'Assessment History', icon: History, count: user.counts?.assessments },
    { id: 'doctors', label: 'Find a Doctor', icon: Stethoscope },
    { id: 'consultations', label: 'My Consultations', icon: CalendarClock, count: user.counts?.active_consultations },
    { id: 'prescriptions', label: 'Prescriptions', icon: FileText, pill: 'Soon' },
    { id: 'profile', label: 'Profile & Privacy', icon: UserRound },
  ];

  // Filter recommended list or all doctors when filters applied
  const hasFilters = Boolean(filterSpec || filterMaxFee || filterLang || filterAvailOnly);
  const doctorCards = hasFilters ? allDoctors : (recData?.doctors || allDoctors);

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
          <div className="muted" style={{ padding: '0 8px' }}>
            Signed in as <strong>{user.full_name}</strong>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
            <LogOut size={15} /> Log out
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
              <strong>Welcome, {user.full_name}</strong>
              <span className="muted" style={{ marginLeft: 10 }}>Patient Portal</span>
            </div>
          </div>
          <div className="topbar-right">
            <TopbarControls />
          </div>
        </header>

        <main className="page-content">
          {/* KPI Summary Strip */}
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Saved Chats</div>
              <div className="kpi-value">{user.counts?.conversations ?? conversations.length}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Triage Assessments</div>
              <div className="kpi-value">{user.counts?.assessments ?? assessments.length}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Active Consultations</div>
              <div className="kpi-value">{user.counts?.active_consultations ?? 0}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">AI Privacy Mode</div>
              <div className="kpi-value" style={{ fontSize: 18, marginTop: 10 }}>
                {user.ai_consent_granted ? 'External AI (PII Redacted)' : 'Offline Guided Only'}
              </div>
            </div>
          </div>

          {bannerErr && <div className="banner banner-error" role="alert"><span>{bannerErr}</span><button type="button" className="btn btn-ghost btn-sm" onClick={() => setBannerErr('')}>✕</button></div>}
          {bannerMsg && <div className="banner banner-success" role="status"><span>{bannerMsg}</span><button type="button" className="btn btn-ghost btn-sm" onClick={() => setBannerMsg('')}>✕</button></div>}

          {/* ===================== TAB 1: SYMPTOM CHAT ===================== */}
          {tab === 'chat' && (
            <>
              {!user.ai_consent_granted && (
                <div className="banner banner-info">
                  <div>
                    <strong>Enable Natural AI Assistant (Optional):</strong> Allow TeleACTIV to send your symptom text (with your name, email, and IDs removed) to our backend AI model for natural English, Urdu, and Roman Urdu conversation. Emergency rules and guided triage always work offline too.
                  </div>
                  <button type="button" className="btn btn-primary btn-sm" onClick={() => handleConsentToggle(true)}>
                    <Shield size={14} /> Grant AI Consent
                  </button>
                </div>
              )}

              <div className="chat-layout">
                {/* Left: Saved Chats */}
                <aside className="chat-list-panel" aria-label="Saved conversations">
                  <button type="button" className="btn btn-primary" onClick={startNewChat} disabled={chatBusy}>
                    <Plus size={16} /> New conversation
                  </button>

                  <div style={{ position: 'relative' }}>
                    <Search size={14} style={{ position: 'absolute', left: 10, top: 12, color: 'var(--text-muted)' }} />
                    <input
                      className="input"
                      style={{ paddingLeft: 32 }}
                      placeholder="Search chats..."
                      value={chatSearch}
                      onChange={(e) => setChatSearch(e.target.value)}
                      aria-label="Search conversations"
                    />
                  </div>

                  <div className="stack" style={{ maxHeight: 500, overflowY: 'auto' }}>
                    {conversations.length === 0 ? (
                      <p className="muted">No saved chats yet. Start typing your symptoms!</p>
                    ) : (
                      conversations.map((c) => (
                        <div
                          key={c.id}
                          className={`saved-chat-item ${activeConv?.id === c.id ? 'active' : ''}`}
                          onClick={() => renamingId !== c.id && openConversation(c.id)}
                        >
                          {renamingId === c.id ? (
                            <div className="stack" style={{ gap: 6 }} onClick={(e) => e.stopPropagation()}>
                              <input
                                className="input"
                                value={renameText}
                                onChange={(e) => setRenameText(e.target.value)}
                                onKeyDown={(e) => e.key === 'Enter' && handleRename(c.id)}
                                autoFocus
                              />
                              <div className="row">
                                <button type="button" className="btn btn-primary btn-sm" onClick={() => handleRename(c.id)}>Save</button>
                                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setRenamingId(null)}>Cancel</button>
                              </div>
                            </div>
                          ) : (
                            <>
                              <div className="saved-chat-top">
                                <strong style={{ fontSize: 13.5, lineHeight: 1.3 }} dir="auto">{c.title}</strong>
                                <div className="row" style={{ gap: 2 }} onClick={(e) => e.stopPropagation()}>
                                  <button
                                    type="button"
                                    className="btn btn-ghost btn-sm"
                                    style={{ padding: 4 }}
                                    title="Rename chat"
                                    onClick={() => { setRenamingId(c.id); setRenameText(c.title); }}
                                  >
                                    <Edit3 size={13} />
                                  </button>
                                  <button
                                    type="button"
                                    className="btn btn-ghost btn-sm"
                                    style={{ padding: 4 }}
                                    title="Delete chat"
                                    onClick={() => handleDeleteConv(c.id)}
                                  >
                                    <Trash2 size={13} />
                                  </button>
                                </div>
                              </div>
                              <div className="row-between">
                                <UrgencyBadge urgency={c.urgency} />
                                <span className="muted" style={{ fontSize: 11 }}>{new Date(c.updated_at).toLocaleDateString()}</span>
                              </div>
                            </>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </aside>

                {/* Center: Chat Stream */}
                <section className="chat-main-panel" aria-label="Symptom assistant chat">
                  <div className="chat-header">
                    <div>
                      <h2 style={{ fontSize: 17 }} dir="auto">{activeConv?.title || 'Symptom Assistant'}</h2>
                      <span className="muted">English · اردو · Roman Urdu · Preliminary triage (not a diagnosis)</span>
                    </div>
                    {activeConv?.urgency && <UrgencyBadge urgency={activeConv.urgency} />}
                  </div>

                  {activeConv?.urgency === 'Emergency' && (
                    <div className="banner banner-error" style={{ margin: '12px 16px 0', borderRadius: 12 }} role="alert">
                      <div className="row" style={{ alignItems: 'flex-start' }}>
                        <AlertOctagon size={20} style={{ flexShrink: 0, marginTop: 2 }} />
                        <div>
                          <strong>Immediate Emergency Action Recommended:</strong> Call <strong>1122</strong> (Pakistan) or your local emergency number immediately, or go to the nearest ER. For mental health crisis support call Umang 24/7 at <strong>0311-7786264</strong>.
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="chat-messages" role="log" aria-live="polite">
                    {displayMessages.map((m) => {
                      const rtl = isUrduText(m.content);
                      return (
                        <div
                          key={m.id}
                          className={`bubble ${m.role === 'user' ? 'bubble-user' : 'bubble-assistant'}`}
                          dir={rtl ? 'rtl' : 'auto'}
                        >
                          <div className="bubble-meta">{m.role === 'user' ? 'YOU' : 'TELEACTIV'}</div>
                          <div>{m.content}</div>
                        </div>
                      );
                    })}
                    {chatBusy && (
                      <div className="bubble bubble-assistant" role="status">
                        <span className="muted">TeleACTIV is analyzing safely...</span>
                      </div>
                    )}
                    <div ref={messagesEndRef} />
                  </div>

                  {/* Structured Triage Outcome Banner inside Chat */}
                  {activeConv?.urgency && (
                    <div style={{ padding: '12px 18px', borderTop: '1px solid var(--border)', background: 'var(--teal-tint)' }}>
                      <div className="row-between" style={{ marginBottom: 6 }}>
                        <div className="row">
                          <UrgencyBadge urgency={activeConv.urgency} />
                          {activeConv.recommended_specialty && (
                            <span className="chip">Suggested: {activeConv.recommended_specialty}</span>
                          )}
                        </div>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => {
                            setEmergencyAck(activeConv.urgency !== 'Emergency');
                            setTab('doctors');
                            loadDoctorsAndRecs(activeConv.id, null);
                          }}
                        >
                          <Stethoscope size={14} /> Find a Suitable Doctor →
                        </button>
                      </div>
                      {triageSummary.reason && <p className="muted" style={{ margin: '4px 0' }}><strong>Reason:</strong> {triageSummary.reason}</p>}
                      {Array.isArray(triageSummary.next_steps) && triageSummary.next_steps.length > 0 && (
                        <div style={{ fontSize: 12.5, marginTop: 4 }}>
                          <strong>Next steps:</strong> {triageSummary.next_steps.join(' · ')}
                        </div>
                      )}
                      {Array.isArray(triageSummary.warning_signs) && triageSummary.warning_signs.length > 0 && (
                        <div style={{ fontSize: 12.5, marginTop: 4, color: 'var(--urg-emergency-text)' }}>
                          <strong>Warning signs to watch:</strong> {triageSummary.warning_signs.join(' · ')}
                        </div>
                      )}
                    </div>
                  )}

                  {chatError && <div className="banner banner-error" style={{ margin: '8px 16px' }}>{chatError}</div>}

                  {quickReplies.length > 0 && !chatBusy && (
                    <div className="quick-replies">
                      {quickReplies.map((qr) => (
                        <button key={qr} type="button" className="quick-reply-btn" dir="auto" onClick={() => sendChatMessage(qr)}>
                          {qr}
                        </button>
                      ))}
                    </div>
                  )}

                  <form
                    className="chat-composer"
                    onSubmit={(e) => {
                      e.preventDefault();
                      sendChatMessage();
                    }}
                  >
                    <textarea
                      className="textarea"
                      style={{ minHeight: 50, maxHeight: 130 }}
                      dir="auto"
                      placeholder="Describe your symptoms or ask a health question (English, اردو, or Roman Urdu)..."
                      value={draft}
                      onChange={(e) => setDraft(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          sendChatMessage();
                        }
                      }}
                      disabled={chatBusy}
                      maxLength={4000}
                    />
                    <button type="submit" className="btn btn-primary" disabled={chatBusy || !draft.trim()} style={{ height: 50 }}>
                      <Send size={16} /> Send
                    </button>
                  </form>
                </section>

                {/* Right: "What you have shared" live panel */}
                <aside className="chat-facts-panel" aria-label="What you have shared">
                  <h3 style={{ fontSize: 16 }}>What you have shared</h3>
                  <p className="muted" style={{ margin: 0 }}>
                    Tracked live as you chat. You can correct anything at any time.
                  </p>

                  <div>
                    <div className="kpi-label" style={{ marginBottom: 6 }}>Reported Symptoms</div>
                    {(state.symptoms || []).length > 0 ? (
                      <div className="row" style={{ gap: 6 }}>
                        {state.symptoms.map((s) => <span key={s} className="chip">{s}</span>)}
                      </div>
                    ) : (
                      <span className="muted">None recorded yet.</span>
                    )}
                  </div>

                  {(state.denied_symptoms || []).length > 0 && (
                    <div>
                      <div className="kpi-label" style={{ marginBottom: 6 }}>Denied Symptoms</div>
                      <div className="row" style={{ gap: 6 }}>
                        {state.denied_symptoms.map((s) => <span key={s} className="chip chip-denied">{s}</span>)}
                      </div>
                    </div>
                  )}

                  <div className="stack" style={{ gap: 6, fontSize: 13.5, borderTop: '1px solid var(--border)', paddingTop: 10 }}>
                    <div><strong>Duration:</strong> {state.duration || <span className="muted">Not shared yet</span>}</div>
                    <div><strong>Severity:</strong> {state.severity || <span className="muted">Not shared yet</span>}</div>
                    <div><strong>Age:</strong> {state.age != null ? `${state.age} yrs` : <span className="muted">Not specified</span>}</div>
                    <div>
                      <strong>Pregnancy:</strong>{' '}
                      {state.pregnant === true ? 'Yes' : state.pregnant === false ? 'No' : <span className="muted">Not specified</span>}
                    </div>
                    <div>
                      <strong>Existing conditions:</strong>{' '}
                      {(state.existing_conditions || []).length > 0 ? state.existing_conditions.join(', ') : <span className="muted">None listed</span>}
                    </div>
                  </div>

                  <div className="banner banner-info" style={{ fontSize: 12, padding: 10 }}>
                    <span>Preliminary triage only — never a diagnosis or prescription.</span>
                  </div>
                </aside>
              </div>
            </>
          )}

          {/* ===================== TAB 2: ASSESSMENT HISTORY & TIMELINE ===================== */}
          {tab === 'history' && (
            <section className="card stack">
              <div className="row-between">
                <div>
                  <h2>Assessment History</h2>
                  <p className="muted" style={{ margin: '4px 0 0' }}>
                    Every completed triage assessment, its topic title, symptoms, link back to chat, and downloadable summary.
                  </p>
                </div>
                <div className="row">
                  <button type="button" className={`btn btn-sm ${historyView === 'list' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setHistoryView('list')}>
                    List View
                  </button>
                  <button type="button" className={`btn btn-sm ${historyView === 'timeline' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setHistoryView('timeline')}>
                    Symptom Timeline
                  </button>
                </div>
              </div>

              {assessments.length === 0 ? (
                <p className="muted">No completed triage assessments yet. Start a conversation with the Symptom Assistant!</p>
              ) : historyView === 'list' ? (
                <div className="stack">
                  {assessments.map((a) => (
                    <article key={a.id} style={{ padding: 16, border: '1px solid var(--border)', borderRadius: 14, background: 'var(--surface-alt)' }}>
                      <div className="row-between" style={{ marginBottom: 8 }}>
                        <div className="row">
                          <h3 style={{ fontSize: 16 }} dir="auto">{a.title}</h3>
                          <UrgencyBadge urgency={a.urgency} />
                          <span className="chip">{a.recommended_specialty}</span>
                        </div>
                        <span className="muted">{fmtDate(a.updated_at)}</span>
                      </div>
                      <p style={{ margin: '0 0 6px', fontSize: 14 }}><strong>Symptoms:</strong> {a.symptoms_summary}</p>
                      {a.reason && <p className="muted" style={{ margin: '0 0 10px' }}>{a.reason}</p>}
                      <div className="row">
                        {a.conversation_id && !a.conversation_deleted && (
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => openConversation(a.conversation_id)}>
                            Open Chat →
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => {
                            setEmergencyAck(a.urgency !== 'Emergency');
                            setTab('doctors');
                            loadDoctorsAndRecs(a.conversation_id, a.id);
                          }}
                        >
                          <Stethoscope size={14} /> Find Matched Doctor
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => downloadAssessmentFile(a.id, a.title).catch((err) => setBannerErr(err.message))}
                        >
                          <Download size={14} /> Download Summary
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <div style={{ borderLeft: '3px solid var(--teal)', paddingLeft: 18 }} className="stack">
                  {assessments.map((a) => (
                    <div key={a.id} style={{ position: 'relative', padding: '10px 14px', borderRadius: 12, border: '1px solid var(--border)', background: 'var(--surface-alt)' }}>
                      <div className="row-between">
                        <strong>{a.title}</strong>
                        <UrgencyBadge urgency={a.urgency} />
                      </div>
                      <div className="muted" style={{ margin: '4px 0' }}>{fmtDate(a.created_at)}</div>
                      <div className="row" style={{ gap: 6, marginTop: 6 }}>
                        {(a.symptom_state?.symptoms || []).map((s) => <span key={s} className="chip">{s}</span>)}
                        {a.symptom_state?.duration && <span className="chip">Duration: {a.symptom_state.duration}</span>}
                        {a.symptom_state?.severity && <span className="chip">Severity: {a.symptom_state.severity}</span>}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* ===================== TAB 3: FIND A DOCTOR ===================== */}
          {tab === 'doctors' && (
            <div className="stack">
              {recData?.is_emergency && (
                <div className="banner banner-error" role="alert">
                  <div className="stack" style={{ gap: 8 }}>
                    <div className="row">
                      <AlertOctagon size={20} />
                      <strong>EMERGENCY ADVICE FIRST</strong>
                    </div>
                    <p style={{ margin: 0 }}>{recData.emergency_advice}</p>
                    {!emergencyAck && (
                      <div>
                        <button type="button" className="btn btn-danger btn-sm" onClick={() => setEmergencyAck(true)}>
                          I understand — show doctors for follow-up anyway
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )}

              <section className="card">
                <div className="row-between" style={{ marginBottom: 14 }}>
                  <div>
                    <h2>Find a Suitable Doctor</h2>
                    <p className="muted" style={{ margin: '4px 0 0' }}>
                      {recData?.recommended_specialty
                        ? `Matched for ${recData.recommended_specialty} based on your triage assessment.`
                        : 'Browse verified TeleACTIV doctors by specialty, language, fee, and availability.'}
                    </p>
                  </div>
                </div>

                {/* Filters */}
                <div className="row" style={{ marginBottom: 16 }}>
                  <select className="select" style={{ maxWidth: 220 }} value={filterSpec} onChange={(e) => setFilterSpec(e.target.value)} aria-label="Filter by specialization">
                    <option value="">All specializations</option>
                    {specializations.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                  <input
                    type="number"
                    className="input"
                    style={{ maxWidth: 160 }}
                    placeholder="Max fee (PKR)"
                    value={filterMaxFee}
                    onChange={(e) => setFilterMaxFee(e.target.value)}
                    min={0}
                  />
                  <select className="select" style={{ maxWidth: 160 }} value={filterLang} onChange={(e) => setFilterLang(e.target.value)} aria-label="Filter by language">
                    <option value="">Any language</option>
                    <option value="English">English</option>
                    <option value="Urdu">Urdu</option>
                    <option value="Punjabi">Punjabi</option>
                    <option value="Pashto">Pashto</option>
                  </select>
                  <label className="row" style={{ fontSize: 13.5, cursor: 'pointer' }}>
                    <input type="checkbox" checked={filterAvailOnly} onChange={(e) => setFilterAvailOnly(e.target.checked)} />
                    <span>Available now only</span>
                  </label>
                </div>

                {(!recData?.is_emergency || emergencyAck) && (
                  <div className="grid-3">
                    {doctorCards.length === 0 ? (
                      <p className="muted">No doctors match the current filters.</p>
                    ) : (
                      doctorCards.map((doc) => (
                        <article
                          key={doc.user_id}
                          className="card"
                          style={{
                            borderColor: doc.is_best_match ? 'var(--teal)' : 'var(--border)',
                            borderWidth: doc.is_best_match ? 2 : 1,
                            display: 'flex',
                            flexDirection: 'column',
                            gap: 10,
                          }}
                        >
                          <div className="row-between">
                            {doc.is_best_match ? (
                              <span className="badge badge-self"><CheckCircle2 size={13} /> Best Match</span>
                            ) : (
                              <span className="chip">{doc.doctor_code}</span>
                            )}
                            <span className={`badge ${doc.is_available ? 'badge-self' : 'badge-coming'}`}>
                              {doc.is_available ? 'Available' : 'Offline'}
                            </span>
                          </div>

                          <div>
                            <h3 style={{ fontSize: 17 }}>{doc.full_name}</h3>
                            <div style={{ color: 'var(--teal)', fontWeight: 700, fontSize: 14 }}>{doc.specialization}</div>
                            <div className="muted">{doc.qualifications}</div>
                          </div>

                          <div className="stack" style={{ gap: 4, fontSize: 13 }}>
                            <div><strong>Experience:</strong> {doc.experience_years} years · {doc.clinic_city}</div>
                            <div><strong>Languages:</strong> {(doc.languages || []).join(', ')}</div>
                            <div><strong>Consultation Fee:</strong> PKR {Number(doc.consultation_fee_pkr).toLocaleString()}</div>
                          </div>

                          {Array.isArray(doc.match_reasons) && doc.match_reasons.length > 0 && (
                            <div style={{ background: 'var(--teal-tint)', padding: '8px 10px', borderRadius: 10, fontSize: 12.5 }}>
                              <strong>Why matched:</strong>
                              <ul style={{ margin: '4px 0 0', paddingLeft: 16 }}>
                                {doc.match_reasons.map((r, i) => <li key={i}>{r}</li>)}
                              </ul>
                            </div>
                          )}

                          <div className="row" style={{ marginTop: 'auto', paddingTop: 6 }}>
                            <button type="button" className="btn btn-secondary btn-sm" style={{ flex: 1 }} onClick={() => setSelectedDoctor(doc)}>
                              View Profile
                            </button>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              style={{ flex: 1 }}
                              onClick={() => {
                                setRequestModalDoctor(doc);
                                setConsentShare(false);
                                setPatientNotes('');
                              }}
                            >
                              Request Consult
                            </button>
                          </div>
                        </article>
                      ))
                    )}
                  </div>
                )}
              </section>
            </div>
          )}

          {/* ===================== TAB 4: MY CONSULTATIONS ===================== */}
          {tab === 'consultations' && (
            <div className="stack">
              <section className="card stack">
                <div className="row-between">
                  <div>
                    <h2>My Consultation Requests</h2>
                    <p className="muted" style={{ margin: '4px 0 0' }}>
                      Status updates live when a doctor accepts, declines, or completes your request.
                    </p>
                  </div>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={loadConsultations}>Refresh</button>
                </div>

                {consultations.length === 0 ? (
                  <p className="muted">You haven't sent any consultation requests yet. Complete a triage chat or visit Find a Doctor.</p>
                ) : (
                  consultations.map((c) => (
                    <article key={c.id} style={{ padding: 16, border: '1px solid var(--border)', borderRadius: 14, background: 'var(--surface-alt)' }}>
                      <div className="row-between" style={{ marginBottom: 8 }}>
                        <div className="row">
                          <strong>{c.doctor_name}</strong>
                          <span className="chip">{c.specialization}</span>
                          <UrgencyBadge urgency={c.urgency} />
                          <StatusBadge status={c.status} />
                        </div>
                        <span className="muted">{fmtDate(c.created_at)}</span>
                      </div>
                      <p style={{ margin: '0 0 6px', fontSize: 14 }}>
                        <strong>Shared Summary:</strong> {c.triage_snapshot?.title} — {c.triage_snapshot?.symptoms_summary}
                      </p>
                      {c.doctor_notes && (
                        <div className="banner banner-info" style={{ margin: '8px 0', padding: 10 }}>
                          <span><strong>Doctor notes:</strong> {c.doctor_notes}</span>
                        </div>
                      )}
                      <div className="row" style={{ marginTop: 10 }}>
                        {c.status === 'pending' && (
                          <button type="button" className="btn btn-danger btn-sm" onClick={() => cancelConsultation(c.id)}>
                            Cancel Request
                          </button>
                        )}
                        {c.status === 'accepted' && (
                          <button type="button" className="btn btn-secondary btn-sm" disabled title="Audio calls launch in Module 2">
                            Join Audio Call (Coming soon)
                          </button>
                        )}
                      </div>
                    </article>
                  ))
                )}
              </section>

              <div className="grid-2">
                <ComingSoonCard
                  type="audio"
                  title="Live Audio Consultation"
                  description="Browser-based real-time voice consultations (SRS FR-08) will connect automatically once a doctor accepts in Module 2. No simulated calls are active in Module 1."
                  actionLabel="Start Audio Call"
                />
                <ComingSoonCard
                  type="stress"
                  title="Vocal Stress Support Indicators"
                  description="Optional consent-based vocal analysis during live audio calls (SRS 2.2.15, no raw audio saved) is planned for Module 2. No placeholder stress scores are shown."
                />
              </div>
            </div>
          )}

          {/* ===================== TAB 5: PRESCRIPTIONS (COMING SOON) ===================== */}
          {tab === 'prescriptions' && (
            <ComingSoonCard
              type="rx"
              title="Electronic Prescriptions"
              description="Digital prescriptions issued by your doctor after a consultation (SRS FR-09) will appear here in Module 2. TeleACTIV never displays fake prescriptions or automated AI prescriptions."
              actionLabel="Download Prescription PDF"
            />
          )}

          {/* ===================== TAB 6: PROFILE & PRIVACY ===================== */}
          {tab === 'profile' && (
            <section className="card stack">
              <div>
                <h2>Patient Profile & Privacy</h2>
                <p className="muted" style={{ margin: '4px 0 0' }}>
                  Your age and chronic conditions help improve symptom triage accuracy.
                </p>
              </div>

              <div className="banner banner-info">
                <div>
                  <strong>External AI Processing Consent</strong>
                  <p className="muted" style={{ margin: '4px 0 0' }}>
                    Status: <strong>{user.ai_consent_granted ? 'Granted' : 'Not granted'}</strong>. When enabled, TeleACTIV strips your name, email, phone, and IDs before sending symptom text to Gemini.
                  </p>
                </div>
                <button
                  type="button"
                  className={`btn btn-sm ${user.ai_consent_granted ? 'btn-secondary' : 'btn-primary'}`}
                  onClick={() => handleConsentToggle(!user.ai_consent_granted)}
                >
                  {user.ai_consent_granted ? 'Revoke AI Consent' : 'Grant AI Consent'}
                </button>
              </div>

              <form className="stack" onSubmit={saveProfile}>
                <div className="grid-2">
                  <div className="field">
                    <label>Full Name</label>
                    <input className="input" value={profForm.full_name} onChange={(e) => setProfForm({ ...profForm, full_name: e.target.value })} required />
                  </div>
                  <div className="field">
                    <label>Email</label>
                    <input className="input" value={user.email} disabled />
                  </div>
                  <div className="field">
                    <label>Phone</label>
                    <input className="input" value={profForm.phone} onChange={(e) => setProfForm({ ...profForm, phone: e.target.value })} />
                  </div>
                  <div className="field">
                    <label>Age</label>
                    <input type="number" min={0} max={120} className="input" value={profForm.age} onChange={(e) => setProfForm({ ...profForm, age: e.target.value })} />
                  </div>
                  <div className="field">
                    <label>Sex</label>
                    <select className="select" value={profForm.sex} onChange={(e) => setProfForm({ ...profForm, sex: e.target.value })}>
                      <option value="">Prefer not to specify</option>
                      <option value="female">Female</option>
                      <option value="male">Male</option>
                      <option value="other">Other</option>
                      <option value="prefer_not_to_say">Prefer not to say</option>
                    </select>
                  </div>
                  <div className="field">
                    <label>Preferred Language</label>
                    <select className="select" value={profForm.preferred_language} onChange={(e) => setProfForm({ ...profForm, preferred_language: e.target.value })}>
                      <option value="en">English</option>
                      <option value="roman_ur">Roman Urdu</option>
                      <option value="ur">اردو (Urdu)</option>
                    </select>
                  </div>
                </div>
                <div className="field">
                  <label>Existing Chronic Conditions (comma-separated)</label>
                  <input className="input" value={profForm.chronic_conditions} onChange={(e) => setProfForm({ ...profForm, chronic_conditions: e.target.value })} placeholder="e.g. Asthma, Migraine, Diabetes" />
                </div>
                <div className="field">
                  <label>Known Allergies (comma-separated)</label>
                  <input className="input" value={profForm.allergies} onChange={(e) => setProfForm({ ...profForm, allergies: e.target.value })} placeholder="e.g. Penicillin, Peanuts" />
                </div>
                <div>
                  <button type="submit" className="btn btn-primary" disabled={profBusy}>
                    {profBusy ? 'Saving...' : 'Save Profile Changes'}
                  </button>
                </div>
              </form>
            </section>
          )}
        </main>
      </div>

      {/* Doctor Profile Detail Modal */}
      {selectedDoctor && (
        <div className="modal-backdrop" onClick={() => setSelectedDoctor(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Doctor profile">
            <div className="row-between">
              <div>
                <h2>{selectedDoctor.full_name}</h2>
                <span style={{ color: 'var(--teal)', fontWeight: 700 }}>{selectedDoctor.specialization}</span>
              </div>
              <button type="button" className="btn btn-ghost" onClick={() => setSelectedDoctor(null)}><X size={18} /></button>
            </div>
            <div className="stack" style={{ gap: 6, fontSize: 14 }}>
              <div><strong>Doctor ID:</strong> {selectedDoctor.doctor_code}</div>
              <div><strong>Qualifications:</strong> {selectedDoctor.qualifications}</div>
              <div><strong>License:</strong> {selectedDoctor.license_number}</div>
              <div><strong>Experience:</strong> {selectedDoctor.experience_years} years</div>
              <div><strong>Languages:</strong> {(selectedDoctor.languages || []).join(', ')}</div>
              <div><strong>Consultation Fee:</strong> PKR {Number(selectedDoctor.consultation_fee_pkr).toLocaleString()}</div>
              <div><strong>City:</strong> {selectedDoctor.clinic_city}</div>
              {selectedDoctor.bio && <p style={{ marginTop: 6 }}>{selectedDoctor.bio}</p>}
            </div>
            <div className="row" style={{ justifyContent: 'flex-end' }}>
              <button type="button" className="btn btn-secondary" onClick={() => setSelectedDoctor(null)}>Close</button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  const doc = selectedDoctor;
                  setSelectedDoctor(null);
                  setRequestModalDoctor(doc);
                }}
              >
                Request Consultation
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Consultation Request Modal (Consent Required) */}
      {requestModalDoctor && (
        <div className="modal-backdrop" onClick={() => setRequestModalDoctor(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Send consultation request">
            <div className="row-between">
              <div>
                <h2>Request Consultation</h2>
                <span className="muted">with {requestModalDoctor.full_name} ({requestModalDoctor.specialization})</span>
              </div>
              <button type="button" className="btn btn-ghost" onClick={() => setRequestModalDoctor(null)}><X size={18} /></button>
            </div>

            {activeConv && (
              <div style={{ padding: 12, borderRadius: 10, background: 'var(--teal-tint)', border: '1px solid var(--border)' }}>
                <div className="row-between" style={{ marginBottom: 4 }}>
                  <strong>Triage Summary to Share</strong>
                  <UrgencyBadge urgency={activeConv.urgency} />
                </div>
                <div style={{ fontSize: 13.5 }}>{activeConv.title}</div>
                <div className="muted">{(activeConv.symptom_state?.symptoms || []).join(', ')}</div>
              </div>
            )}

            <form className="stack" onSubmit={submitConsultationRequest}>
              <div className="field">
                <label htmlFor="req-notes">Additional notes for the doctor (optional)</label>
                <textarea
                  id="req-notes"
                  className="textarea"
                  value={patientNotes}
                  onChange={(e) => setPatientNotes(e.target.value)}
                  placeholder="Share any questions or preferred timing..."
                />
              </div>

              <label className="row" style={{ alignItems: 'flex-start', cursor: 'pointer', fontSize: 13.5 }}>
                <input
                  type="checkbox"
                  checked={consentShare}
                  onChange={(e) => setConsentShare(e.target.checked)}
                  required
                  style={{ marginTop: 3 }}
                />
                <span>
                  I explicitly consent to share my preliminary triage summary and reported symptoms with{' '}
                  <strong>{requestModalDoctor.full_name}</strong> for consultation review.
                </span>
              </label>

              <div className="row" style={{ justifyContent: 'flex-end' }}>
                <button type="button" className="btn btn-secondary" onClick={() => setRequestModalDoctor(null)}>Cancel</button>
                <button type="submit" className="btn btn-primary" disabled={!consentShare || reqBusy}>
                  {reqBusy ? 'Sending...' : 'Send Consultation Request'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
