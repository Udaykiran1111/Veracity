import { useState } from "react";
import { dirArrow, dirClass, fmtSigned, fmtSignedPct, isNum } from "../../lib/format";

// Change + percent with arrow and sign (never colour alone).
export function Delta({ change, percent, className = "" }) {
    if (!isNum(change) && !isNum(percent)) return <span className={`num text-muted ${className}`}>—</span>;
    const v = isNum(change) ? change : percent;
    return (
        <span className={`num ${dirClass(v)} ${className}`}>
            <span aria-hidden="true">{dirArrow(v)}</span> {isNum(change) ? fmtSigned(change) : ""} {isNum(percent) ? `(${fmtSignedPct(percent)})` : ""}
            <span className="sr-only">{v > 0 ? " up" : v < 0 ? " down" : " unchanged"}</span>
        </span>
    );
}

// Flashes green/red for 400 ms when the value ticks up/down (CSS animation restarted via key; no effects/timers).
export function FlashValue({ value, children, className = "" }) {
    const [s, setS] = useState({ prev: value, dir: "", tick: 0 });
    if (value !== s.prev) {
        setS({ prev: value, dir: isNum(value) && isNum(s.prev) ? (value > s.prev ? "flash-up" : "flash-down") : "", tick: s.tick + 1 });
    }
    return <span key={s.tick} className={`${s.dir} rounded px-0.5 ${className}`}>{children}</span>;
}
