import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { API_BASE, apiFetch, loadStoredSession, saveStoredSession } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => loadStoredSession());
  const [user, setUser] = useState(() => loadStoredSession()?.user || null);
  const [bootstrapping, setBootstrapping] = useState(true);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [liveVersion, setLiveVersion] = useState(0);
  const [theme, setTheme] = useState(() => localStorage.getItem('teleactiv_theme') || 'light');

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('teleactiv_theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme((t) => (t === 'light' ? 'dark' : 'light'));

  const persistAuth = useCallback((authPayload) => {
    const next = {
      access_token: authPayload.access_token,
      refresh_token: authPayload.refresh_token,
      user: authPayload.user,
    };
    saveStoredSession(next);
    setSession(next);
    setUser(authPayload.user);
  }, []);

  const logout = useCallback(() => {
    saveStoredSession(null);
    setSession(null);
    setUser(null);
    setNotifications([]);
    setUnreadCount(0);
  }, []);

  const refreshUser = useCallback(async () => {
    const stored = loadStoredSession();
    if (!stored?.access_token) {
      setBootstrapping(false);
      return;
    }
    try {
      const data = await apiFetch('/api/auth/me');
      const updated = { ...loadStoredSession(), user: data.user };
      saveStoredSession(updated);
      setSession(updated);
      setUser(data.user);
    } catch (err) {
      if (err.status === 401) logout();
    } finally {
      setBootstrapping(false);
    }
  }, [logout]);

  const refreshNotifications = useCallback(async () => {
    if (!loadStoredSession()?.access_token) return;
    try {
      const data = await apiFetch('/api/notifications');
      setNotifications(data.notifications || []);
      setUnreadCount(data.unread_count || 0);
    } catch {
      // Non-fatal
    }
  }, []);

  // Restore session on page refresh so users stay signed in
  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  // Live SSE notifications & consultation status updates
  useEffect(() => {
    if (!session?.access_token || !user?.id) return;
    refreshNotifications();

    const url = `${API_BASE}/api/notifications/stream?token=${encodeURIComponent(session.access_token)}`;
    const es = new EventSource(url);

    es.addEventListener('notification', (event) => {
      try {
        const notif = JSON.parse(event.data);
        setNotifications((prev) => [notif, ...prev.filter((n) => n.id !== notif.id)]);
        setUnreadCount((c) => c + 1);
      } catch {
        refreshNotifications();
      }
    });

    es.addEventListener('consultation_update', () => {
      setLiveVersion((v) => v + 1);
      refreshUser();
    });

    // Gentle fallback sync in case proxy drops SSE
    const timer = setInterval(() => {
      refreshNotifications();
      setLiveVersion((v) => v + 1);
    }, 25000);

    return () => {
      es.close();
      clearInterval(timer);
    };
  }, [session?.access_token, user?.id, refreshNotifications, refreshUser]);

  const markAllRead = async () => {
    await apiFetch('/api/notifications/read-all', { method: 'POST' });
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
  };

  const markOneRead = async (id) => {
    await apiFetch(`/api/notifications/${id}/read`, { method: 'POST' });
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    setUnreadCount((c) => Math.max(0, c - 1));
  };

  return (
    <AuthContext.Provider
      value={{
        session,
        user,
        bootstrapping,
        notifications,
        unreadCount,
        liveVersion,
        theme,
        toggleTheme,
        persistAuth,
        logout,
        refreshUser,
        refreshNotifications,
        markAllRead,
        markOneRead,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
