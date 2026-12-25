import React, { useEffect } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';

export interface ToastMessage {
  id: string;
  tone: 'info' | 'success' | 'warning' | 'error';
  title: string;
  detail?: string;
}

export const StatusBadge: React.FC<{ status: string; size?: 'xs' | 'sm' }> = ({
  status,
  size = 'xs',
}) => {
  const norm = (status || 'idle').toLowerCase();
  const palette: Record<string, string> = {
    completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    passed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    verified: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    running: 'bg-blue-500/15 text-sky-300 border-blue-500/40',
    in_progress: 'bg-blue-500/15 text-sky-300 border-blue-500/40',
    queued: 'bg-blue-500/15 text-sky-300 border-blue-500/40',
    untrusted: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    paused: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    approval_required: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    clarification_required: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    replan: 'bg-violet-500/15 text-violet-300 border-violet-500/40',
    blocked: 'bg-red-500/15 text-red-300 border-red-500/40',
    failed: 'bg-red-500/15 text-red-300 border-red-500/40',
    budget_exceeded: 'bg-red-500/15 text-red-300 border-red-500/40',
    cancelled: 'bg-slate-500/15 text-slate-300 border-slate-500/40',
    pending: 'bg-slate-500/15 text-slate-300 border-slate-500/40',
    idle: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  };
  const cls = palette[norm] ?? palette.pending;
  const pad = size === 'sm' ? 'px-2.5 py-1 text-[11px]' : 'px-2 py-0.5 text-[10px]';
  return (
    <span className={`inline-flex items-center rounded-md border font-mono font-semibold uppercase tracking-wide ${pad} ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="rounded-xl border border-subtle bg-surface p-8 text-center flex flex-col items-center justify-center">
    <div className="w-11 h-11 rounded-xl bg-panel border border-subtle flex items-center justify-center mb-3 text-sky-400">
      {icon}
    </div>
    <h3 className="text-sm font-semibold text-primary">{title}</h3>
    <p className="text-xs text-secondary mt-1 max-w-md leading-relaxed">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const SectionCard: React.FC<{
  title: string;
  subtitle?: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}> = ({ title, subtitle, badge, actions, children, className = '' }) => (
  <section className={`rounded-xl border border-subtle bg-surface overflow-hidden ${className}`}>
    <header className="px-4 py-3 border-b border-subtle bg-panel flex flex-wrap items-center justify-between gap-2">
      <div className="min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <h2 className="text-sm font-semibold text-primary">{title}</h2>
          {badge}
        </div>
        {subtitle && <p className="text-xs text-secondary mt-0.5">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
    </header>
    <div className="p-4">{children}</div>
  </section>
);

export const ConfirmDialog: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  tone?: 'danger' | 'primary';
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ open, title, description, confirmLabel, tone = 'primary', onConfirm, onCancel }) => {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCancel();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onCancel]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-[1px]"
    >
      <div className="w-full max-w-md rounded-xl border border-strong bg-surface shadow-2xl overflow-hidden">
        <div className="px-4 py-3 border-b border-subtle bg-panel flex items-center justify-between">
          <h3 id="confirm-dialog-title" className="text-sm font-semibold text-primary">
            {title}
          </h3>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Close dialog"
            className="p-1 rounded hover:bg-elevated text-secondary"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-4 text-xs text-secondary leading-relaxed">{description}</div>
        <div className="px-4 py-3 border-t border-subtle bg-panel flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="px-3 py-1.5 rounded-lg border border-subtle bg-surface hover:bg-elevated text-xs font-medium text-primary"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              tone === 'danger'
                ? 'bg-red-600 hover:bg-red-500 text-white'
                : 'bg-sky-500 hover:bg-sky-400 text-slate-950'
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};

export const ToastContainer: React.FC<{
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}> = ({ toasts, onDismiss }) => {
  if (!toasts.length) return null;
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-[calc(100vw-2rem)]"
    >
      {toasts.map((t) => {
        const toneStyle =
          t.tone === 'success'
            ? 'border-emerald-500/40 bg-surface'
            : t.tone === 'error'
            ? 'border-red-500/40 bg-surface'
            : t.tone === 'warning'
            ? 'border-amber-500/40 bg-surface'
            : 'border-sky-500/40 bg-surface';
        const Icon =
          t.tone === 'success'
            ? CheckCircle2
            : t.tone === 'error'
            ? XCircle
            : t.tone === 'warning'
            ? AlertTriangle
            : Info;
        const iconColor =
          t.tone === 'success'
            ? 'text-emerald-400'
            : t.tone === 'error'
            ? 'text-red-400'
            : t.tone === 'warning'
            ? 'text-amber-400'
            : 'text-sky-400';
        return (
          <div
            key={t.id}
            className={`rounded-xl border shadow-xl px-3.5 py-2.5 flex items-start gap-2.5 ${toneStyle}`}
          >
            <Icon className={`w-4 h-4 shrink-0 mt-0.5 ${iconColor}`} />
            <div className="flex-1 min-w-0">
              <div className="text-xs font-semibold text-primary">{t.title}</div>
              {t.detail && <div className="text-[11px] text-secondary mt-0.5 break-words">{t.detail}</div>}
            </div>
            <button
              type="button"
              onClick={() => onDismiss(t.id)}
              aria-label="Dismiss notification"
              className="p-0.5 rounded hover:bg-elevated text-secondary"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
