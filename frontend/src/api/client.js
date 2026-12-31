export const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8001').replace(/\/$/, '');

const STORAGE_KEY = 'teleactiv_session_v2';

export function loadStoredSession() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveStoredSession(session) {
  if (!session) {
    localStorage.removeItem(STORAGE_KEY);
  } else {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  }
}

let refreshPromise = null;

async function tryRefreshToken() {
  const stored = loadStoredSession();
  if (!stored?.refresh_token) return null;
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE}/api/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: stored.refresh_token }),
    })
      .then(async (res) => {
        if (!res.ok) return null;
        const data = await res.json();
        const updated = { ...stored, ...data };
        saveStoredSession(updated);
        return updated.access_token;
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

export async function apiFetch(path, { method = 'GET', body, token, retryOn401 = true } = {}) {
  const stored = loadStoredSession();
  const activeToken = token ?? stored?.access_token;

  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (activeToken) headers['Authorization'] = `Bearer ${activeToken}`;

  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('Cannot reach TeleACTIV backend server. Please verify the backend is running.');
  }

  if (res.status === 401 && retryOn401 && stored?.refresh_token) {
    const newToken = await tryRefreshToken();
    if (newToken) {
      return apiFetch(path, { method, body, token: newToken, retryOn401: false });
    }
  }

  const isJson = (res.headers.get('content-type') || '').includes('application/json');
  const data = isJson ? await res.json().catch(() => ({})) : await res.text();

  if (!res.ok) {
    const detail = isJson ? data?.detail : data;
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => d.msg || 'Invalid input').join('. ')
          : `Request failed (${res.status})`;
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }
  return data;
}

export async function downloadAssessmentFile(assessmentId, title = 'triage-summary') {
  const stored = loadStoredSession();
  const res = await fetch(`${API_BASE}/api/assessments/${assessmentId}/export`, {
    headers: stored?.access_token ? { Authorization: `Bearer ${stored.access_token}` } : {},
  });
  if (!res.ok) throw new Error('Could not export triage summary.');
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  const safeName = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 32) || 'summary';
  a.download = `teleactiv-${safeName}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
