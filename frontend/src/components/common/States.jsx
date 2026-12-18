import { AlertTriangle, Inbox, RefreshCw } from "lucide-react";

export function Skeleton({ className = "", ...rest }) {
    return <div aria-hidden="true" className={`skeleton ${className}`} {...rest} />;
}

export function EmptyState({ title = "Data unavailable", reason, className = "", icon: Icon = Inbox }) {
    return (
        <div role="status" className={`flex flex-col items-center justify-center gap-1.5   p-6 text-center ${className}`}>
            <Icon size={18} className="text-muted" aria-hidden="true" />
            <p className="text-table font-medium text-ink">{title}</p>
            {reason && <p className="max-w-md font-body text-meta text-muted">{reason}</p>}
        </div>
    );
}

export function ErrorState({ error, onRetry, className = "", title = "Couldn't load this section" }) {
    return (
        <div role="alert" className={`flex flex-col items-center justify-center gap-2   bg-surface p-6 text-center ${className}`}>
            <AlertTriangle size={18} className="text-accent" aria-hidden="true" />
            <p className="text-table font-medium">{title}</p>
            {error?.message && <p className="max-w-md font-body text-meta text-muted">{error.message}</p>}
            {onRetry && <button type="button" className="btn mt-1" onClick={onRetry}><RefreshCw size={14} aria-hidden="true" /> Retry</button>}
        </div>
    );
}

// Shown above partial results ("some sources failed").
export function PartialNote({ missing, className = "" }) {
    if (!missing || missing.length === 0) return null;
    return <p role="note" className={`  bg-surface2 px-3 py-1.5 text-meta text-muted ${className}`}>Partial data — unavailable from: {missing.join(", ")}.</p>;
}
