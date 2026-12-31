import { Activity, FileText, PhoneCall } from 'lucide-react';

export function ComingSoonCard({ type, title, description, actionLabel }) {
  const Icon = type === 'audio' ? PhoneCall : type === 'stress' ? Activity : FileText;
  return (
    <div className="card" style={{ borderStyle: 'dashed', opacity: 0.92 }}>
      <div className="row-between" style={{ marginBottom: 10 }}>
        <div className="row">
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 10,
              background: 'var(--teal-soft)',
              color: 'var(--teal)',
              display: 'grid',
              placeItems: 'center',
            }}
          >
            <Icon size={18} aria-hidden="true" />
          </div>
          <div>
            <h3 style={{ fontSize: 16 }}>{title}</h3>
            <span className="muted">Module 2 feature</span>
          </div>
        </div>
        <span className="badge badge-coming">Coming soon</span>
      </div>
      <p className="muted" style={{ margin: '0 0 14px', lineHeight: 1.6 }}>
        {description}
      </p>
      {actionLabel && (
        <button type="button" className="btn btn-secondary btn-sm" disabled title="Coming soon in Module 2">
          {actionLabel} (Coming soon)
        </button>
      )}
    </div>
  );
}
