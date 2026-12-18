import { useEffect, useState } from "react";
import useIndices from "../../hooks/useIndices";
import { tzAbbr } from "../../lib/format";

const ZONES = [["US", "^GSPC", "America/New_York"], ["IN", "^NSEI", "Asia/Kolkata"]];
const STATE = { open: "OPEN", pre: "PRE", post: "POST", closed: "CLOSED", unknown: "—" };

// Bottom status bar: market open/closed per region (from Yahoo's marketState) and the clock in each exchange time zone.
export default function StatusBar() {
    const { list } = useIndices();
    const [now, setNow] = useState(() => new Date());
    useEffect(() => { const id = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(id); }, []);
    return (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-0.5 px-3 py-1 text-caption uppercase tracking-wider text-muted" role="status" aria-label="Market status and exchange clocks">
            {ZONES.map(([name, sym, tz]) => {
                const q = list.find((i) => i.symbol === sym);
                const st = q?.state || "unknown";
                return (
                    <span key={name} className="flex items-baseline gap-1.5">
                        <span className="font-semibold text-ink">{name}</span>
                        <span className={st === "open" ? "text-gain" : ""}><span aria-hidden="true">{st === "open" ? "●" : "○"}</span> {STATE[st] || "—"}</span>
                        <time dateTime={now.toISOString()} className="text-ink">{now.toLocaleTimeString("en-GB", { timeZone: tz, hour12: false })}</time>
                        <span>{tzAbbr(tz, now)}</span>
                    </span>
                );
            })}
        </div>
    );
}
