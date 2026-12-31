import { AlertOctagon, AlertTriangle, Clock, ShieldCheck } from 'lucide-react';

export function UrgencyBadge({ urgency }) {
  if (!urgency) return <span className="badge badge-neutral">In progress</span>;
  const map = {
    Emergency: { cls: 'badge-emergency', Icon: AlertOctagon, label: 'Emergency' },
    Urgent: { cls: 'badge-urgent', Icon: AlertTriangle, label: 'Urgent' },
    'See a Doctor Soon': { cls: 'badge-soon', Icon: Clock, label: 'See a Doctor Soon' },
    'Self-Care': { cls: 'badge-self', Icon: ShieldCheck, label: 'Self-Care' },
  };
  const cfg = map[urgency] || { cls: 'badge-neutral', Icon: Clock, label: urgency };
  const Icon = cfg.Icon;
  return (
    <span className={`badge ${cfg.cls}`} role="status" aria-label={`Urgency: ${cfg.label}`}>
      <Icon size={13} aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function StatusBadge({ status }) {
  const map = {
    pending: 'badge-soon',
    accepted: 'badge-self',
    completed: 'badge-neutral',
    declined: 'badge-emergency',
    cancelled: 'badge-coming',
    approved: 'badge-self',
    rejected: 'badge-emergency',
  };
  const label = status ? status.charAt(0).toUpperCase() + status.slice(1) : 'Unknown';
  return <span className={`badge ${map[status] || 'badge-neutral'}`}>{label}</span>;
}

export function isUrduText(text) {
  return /[\u0600-\u06FF]/.test(text || '');
}
