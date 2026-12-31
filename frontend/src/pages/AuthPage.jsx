import { useState } from 'react';
import { HeartPulse, Moon, ShieldCheck, Stethoscope, Sun, UserRound } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function AuthPage() {
  const { persistAuth, theme, toggleTheme } = useAuth();
  const [mode, setMode] = useState('login'); // 'login' | 'register_patient' | 'register_doctor'
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [age, setAge] = useState('');
  const [sex, setSex] = useState('');
  const [preferredLang, setPreferredLang] = useState('en');

  // Doctor fields
  const [specialization, setSpecialization] = useState('General Physician');
  const [qualifications, setQualifications] = useState('MBBS');
  const [licenseNumber, setLicenseNumber] = useState('');
  const [experienceYears, setExperienceYears] = useState('3');
  const [feePkr, setFeePkr] = useState('1500');
  const [clinicCity, setClinicCity] = useState('Islamabad');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setSuccess('');
    setLoading(true);
    try {
      let data;
      if (mode === 'login') {
        data = await apiFetch('/api/auth/login', {
          method: 'POST',
          body: { email: email.trim(), password },
          retryOn401: false,
        });
      } else if (mode === 'register_patient') {
        data = await apiFetch('/api/auth/register/patient', {
          method: 'POST',
          body: {
            full_name: fullName.trim(),
            email: email.trim(),
            password,
            phone: phone.trim() || null,
            age: age ? Number(age) : null,
            sex: sex || null,
            preferred_language: preferredLang,
          },
          retryOn401: false,
        });
      } else {
        data = await apiFetch('/api/auth/register/doctor', {
          method: 'POST',
          body: {
            full_name: fullName.trim(),
            email: email.trim(),
            password,
            phone: phone.trim() || null,
            specialization: specialization.trim(),
            qualifications: qualifications.trim(),
            license_number: licenseNumber.trim(),
            experience_years: Number(experienceYears) || 0,
            consultation_fee_pkr: Number(feePkr) || 1500,
            clinic_city: clinicCity.trim() || 'Islamabad',
            languages: ['English', 'Urdu'],
          },
          retryOn401: false,
        });
      }
      if (data.access_token && data.user) {
        persistAuth(data);
      } else {
        setSuccess(data.message || 'Account created! Please sign in.');
        setMode('login');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function fillDemo(demoEmail, demoPass) {
    setMode('login');
    setEmail(demoEmail);
    setPassword(demoPass);
    setError('');
  }

  return (
    <div className="auth-page">
      <div style={{ position: 'fixed', top: 18, right: 20 }}>
        <button type="button" className="btn btn-secondary btn-sm" onClick={toggleTheme}>
          {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
          <span>{theme === 'light' ? 'Dark mode' : 'Light mode'}</span>
        </button>
      </div>

      <div style={{ textAlign: 'center', marginBottom: 22, maxWidth: 520 }}>
        <div className="row" style={{ justifyContent: 'center', marginBottom: 10 }}>
          <div className="brand-mark">+</div>
          <span style={{ fontFamily: 'Manrope', fontWeight: 800, fontSize: 26 }}>TeleACTIV</span>
        </div>
        <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.16em', color: 'var(--teal)' }}>
          YOUR HEALTH, CONNECTED
        </div>
        <h1 style={{ fontSize: 30, marginTop: 8 }}>
          {mode === 'login'
            ? 'Welcome to TeleACTIV'
            : mode === 'register_patient'
              ? 'Create Patient Account'
              : 'Doctor Registration'}
        </h1>
        <p className="muted" style={{ marginTop: 6 }}>
          AI-assisted multilingual symptom triage (English, Urdu & Roman Urdu) and doctor consultations.
        </p>
      </div>

      <section className="auth-box" aria-label="Authentication">
        <div className="row" style={{ background: 'var(--surface-alt)', padding: 5, borderRadius: 12, border: '1px solid var(--border)' }}>
          <button
            type="button"
            className={`btn btn-sm ${mode === 'login' ? 'btn-primary' : 'btn-ghost'}`}
            style={{ flex: 1 }}
            onClick={() => { setMode('login'); setError(''); }}
          >
            <HeartPulse size={15} /> Sign In
          </button>
          <button
            type="button"
            className={`btn btn-sm ${mode === 'register_patient' ? 'btn-primary' : 'btn-ghost'}`}
            style={{ flex: 1 }}
            onClick={() => { setMode('register_patient'); setError(''); }}
          >
            <UserRound size={15} /> Patient Sign Up
          </button>
          <button
            type="button"
            className={`btn btn-sm ${mode === 'register_doctor' ? 'btn-primary' : 'btn-ghost'}`}
            style={{ flex: 1 }}
            onClick={() => { setMode('register_doctor'); setError(''); }}
          >
            <Stethoscope size={15} /> Doctor Sign Up
          </button>
        </div>

        <form className="stack" onSubmit={handleSubmit}>
          {mode !== 'login' && (
            <div className="field">
              <label htmlFor="auth-name">Full name</label>
              <input
                id="auth-name"
                className="input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder={mode === 'register_doctor' ? 'Dr. Ayesha Khan' : 'Eman Fatima'}
                minLength={2}
                required
              />
            </div>
          )}

          <div className="field">
            <label htmlFor="auth-email">Email address</label>
            <input
              id="auth-email"
              type="email"
              className="input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              required
            />
          </div>

          <div className="field">
            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === 'login' ? 'Enter your password' : 'Minimum 8 characters'}
              minLength={mode === 'login' ? 1 : 8}
              required
            />
          </div>

          {mode === 'register_patient' && (
            <div className="grid-2">
              <div className="field">
                <label htmlFor="auth-age">Age (optional)</label>
                <input id="auth-age" type="number" min={0} max={120} className="input" value={age} onChange={(e) => setAge(e.target.value)} placeholder="e.g. 24" />
              </div>
              <div className="field">
                <label htmlFor="auth-sex">Sex (optional)</label>
                <select id="auth-sex" className="select" value={sex} onChange={(e) => setSex(e.target.value)}>
                  <option value="">Select...</option>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                  <option value="prefer_not_to_say">Prefer not to say</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="auth-phone">Phone (optional)</label>
                <input id="auth-phone" className="input" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+92-300-0000000" />
              </div>
              <div className="field">
                <label htmlFor="auth-lang">Preferred language</label>
                <select id="auth-lang" className="select" value={preferredLang} onChange={(e) => setPreferredLang(e.target.value)}>
                  <option value="en">English</option>
                  <option value="roman_ur">Roman Urdu</option>
                  <option value="ur">اردو (Urdu)</option>
                </select>
              </div>
            </div>
          )}

          {mode === 'register_doctor' && (
            <>
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="doc-spec">Specialization</label>
                  <input id="doc-spec" className="input" value={specialization} onChange={(e) => setSpecialization(e.target.value)} required />
                </div>
                <div className="field">
                  <label htmlFor="doc-qual">Qualifications</label>
                  <input id="doc-qual" className="input" value={qualifications} onChange={(e) => setQualifications(e.target.value)} placeholder="MBBS, FCPS" required />
                </div>
                <div className="field">
                  <label htmlFor="doc-lic">PMDC / License No.</label>
                  <input id="doc-lic" className="input" value={licenseNumber} onChange={(e) => setLicenseNumber(e.target.value)} placeholder="PMDC-12345-P" required />
                </div>
                <div className="field">
                  <label htmlFor="doc-exp">Experience (years)</label>
                  <input id="doc-exp" type="number" min={0} max={70} className="input" value={experienceYears} onChange={(e) => setExperienceYears(e.target.value)} required />
                </div>
                <div className="field">
                  <label htmlFor="doc-fee">Consultation Fee (PKR)</label>
                  <input id="doc-fee" type="number" min={0} max={100000} className="input" value={feePkr} onChange={(e) => setFeePkr(e.target.value)} required />
                </div>
                <div className="field">
                  <label htmlFor="doc-city">City</label>
                  <input id="doc-city" className="input" value={clinicCity} onChange={(e) => setClinicCity(e.target.value)} />
                </div>
              </div>
              <div className="banner banner-info" style={{ fontSize: 12.5 }}>
                <span>New doctor accounts require administrator approval before appearing in patient recommendations.</span>
              </div>
            </>
          )}

          {error && <div className="banner banner-error" role="alert">{error}</div>}
          {success && <div className="banner banner-success" role="status">{success}</div>}

          <button type="submit" className="btn btn-primary" disabled={loading} style={{ width: '100%', padding: '12px 16px' }}>
            {loading
              ? 'Please wait...'
              : mode === 'login'
                ? 'Sign In →'
                : mode === 'register_patient'
                  ? 'Create Patient Account →'
                  : 'Submit Doctor Registration →'}
          </button>
        </form>

        {mode === 'login' && (
          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 14 }}>
            <div className="row" style={{ marginBottom: 8 }}>
              <ShieldCheck size={15} color="var(--teal)" />
              <strong style={{ fontSize: 12.5 }}>Demo Accounts (Fictional Seed Data)</strong>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => fillDemo('patient.eman@teleactiv.demo', 'PatientPass123!')}>
                Patient (Eman)
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => fillDemo('doctor.ayesha@teleactiv.demo', 'DoctorPass123!')}>
                Doctor (Dr. Ayesha)
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => fillDemo('admin@teleactiv.demo', 'AdminPass123!')}>
                Admin
              </button>
            </div>
          </div>
        )}
      </section>

      <p className="muted" style={{ marginTop: 18, textAlign: 'center', maxWidth: 460 }}>
        Preliminary AI triage guidance only — never a confirmed diagnosis or prescription. In an emergency, call 1122 or visit the nearest ER immediately.
      </p>
    </div>
  );
}
