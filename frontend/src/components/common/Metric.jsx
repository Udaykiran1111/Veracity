import { fmtCompact, isNum } from "../../lib/format";
import { formatMetric } from "../../lib/formatMetric";
import { fromMetric } from "../../lib/evidence";
import { useEvidenceDrawer, useEvidenceMeta } from "../evidence/evidenceCtx";

// One labelled number. null -> em dash + "Data unavailable"; derived -> "ƒ derived" marker; click -> evidence drawer.
export default function Metric({ label, metric, currency, display, compact = false }) {
    const drawer = useEvidenceDrawer();
    const meta = useEvidenceMeta();
    const unavailable = !metric || (!isNum(metric.value) && !display);
    // Large currency amounts are always compact (T/B/M or Cr/L Cr); small ones keep full precision.
    const text = display ?? (compact && metric?.unit === "currency" && isNum(metric?.value) ? fmtCompact(metric.value, metric.currency || currency) : formatMetric(metric, currency));
    const openDrawer = () => {
        const item = fromMetric(label, metric, { ...meta, currency });
        if (display && !isNum(metric?.value)) { item.status = "ok"; item.value = display; item.unit = "text"; }
        drawer.open(item);
    };
    return (
        <div className="flex items-baseline justify-between gap-3 border-b border-line/60 py-1.5">
            <dt className="text-muted">{label}</dt>
            <dd className="relative m-0 flex items-baseline gap-1.5">
                <button type="button" onClick={openDrawer} aria-haspopup="dialog" data-metric={label}
                    className="num rounded-sm text-table text-ink decoration-dotted underline-offset-4 hover:underline" title={unavailable ? "Data unavailable. Click for details" : "Click for source and details"}>
                    {text}
                    {unavailable && <span className="sr-only"> Data unavailable</span>}
                </button>
                {metric?.derived && <span className="chip px-1.5 py-0 text-[10px]" title={`Derived: ${metric.formula}`}>ƒ derived</span>}
            </dd>
        </div>
    );
}
