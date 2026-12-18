import { useEffect, useRef } from "react";
import { X } from "lucide-react";

const ROWS = [
    ["/", "Focus search"], ["g h", "Go to home"], ["t", "Toggle theme"], ["?", "Show this dialog"], ["Esc", "Close dialog / search"],
    ["1 – 7", "Switch tab: 1 Overview … 5 Research, 6 Ask AI, 7 Report (stock page)"], [", .", "Previous / next chart range (stock page)"], ["[  ]", "Previous / next tab (stock page)"], ["w", "Add / remove from watchlist (stock page)"]
];

export default function ShortcutsDialog({ open, onClose }) {
    const ref = useRef(null);
    useEffect(() => {
        const d = ref.current;
        if (!d) return;
        if (open && !d.open) d.showModal();
        if (!open && d.open) d.close();
    }, [open]);
    return (
        <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }} aria-labelledby="sc-title"
            className="w-[min(92vw,30rem)] bg-surface p-0 text-ink backdrop:bg-black/60">
            <div className="flex items-center justify-between px-4 py-3">
                <h2 id="sc-title">Keyboard shortcuts</h2>
                <button type="button" className="btn px-2" onClick={onClose} aria-label="Close shortcuts"><X size={14} aria-hidden="true" /></button>
            </div>
            <dl className="space-y-1.5 p-4">
                {ROWS.map(([k, d]) => (
                    <div key={k} className="flex items-baseline justify-between gap-4 text-table">
                        <dt><kbd className="num rounded bg-surface2 px-1.5 py-0.5 text-meta">{k}</kbd></dt>
                        <dd className="m-0 text-right text-muted">{d}</dd>
                    </div>
                ))}
            </dl>
        </dialog>
    );
}
