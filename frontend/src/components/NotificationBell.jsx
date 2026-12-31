import { useState } from 'react';
import { Bell, CheckCheck, Moon, Sun } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function TopbarControls() {
  const { notifications, unreadCount, markAllRead, markOneRead, theme, toggleTheme } = useAuth();
  const [open, setOpen] = useState(false);

  return (
    <div className="row">
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        onClick={toggleTheme}
        aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
        title="Toggle dark mode"
      >
        {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
        <span>{theme === 'light' ? 'Dark' : 'Light'}</span>
      </button>

      <div className="notif-wrapper">
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => setOpen((o) => !o)}
          aria-label={`Notifications (${unreadCount} unread)`}
        >
          <Bell size={15} />
          {unreadCount > 0 && (
            <span
              style={{
                background: '#dc2626',
                color: '#fff',
                borderRadius: 999,
                padding: '1px 6px',
                fontSize: 11,
                fontWeight: 800,
              }}
            >
              {unreadCount}
            </span>
          )}
        </button>

        {open && (
          <div className="notif-dropdown" role="dialog" aria-label="Notifications">
            <div className="row-between">
              <strong style={{ fontSize: 14 }}>Notifications</strong>
              {unreadCount > 0 && (
                <button type="button" className="btn btn-ghost btn-sm" onClick={markAllRead}>
                  <CheckCheck size={14} /> Mark all read
                </button>
              )}
            </div>
            {notifications.length === 0 ? (
              <p className="muted" style={{ margin: '8px 0' }}>No notifications yet.</p>
            ) : (
              notifications.slice(0, 12).map((n) => (
                <div
                  key={n.id}
                  onClick={() => !n.is_read && markOneRead(n.id)}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 10,
                    border: '1px solid var(--border)',
                    background: n.is_read ? 'var(--surface)' : 'var(--teal-soft)',
                    cursor: n.is_read ? 'default' : 'pointer',
                  }}
                >
                  <div className="row-between">
                    <strong style={{ fontSize: 13 }}>{n.title}</strong>
                    {!n.is_read && <span className="badge badge-neutral">New</span>}
                  </div>
                  <p className="muted" style={{ margin: '4px 0 0', fontSize: 12.5 }}>{n.body}</p>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
