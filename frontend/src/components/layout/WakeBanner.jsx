import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";

// Free-tier hosts sleep when idle. If /healthz does not answer within 4 s, tell the user instead of showing a broken page,
// and keep checking (every 3 s) until the server is up.
export default function WakeBanner() {
    const [waking, setWaking] = useState(false);
    useEffect(() => {
        let alive = true, timer = null;
        const slow = setTimeout(() => { if (alive) setWaking(true); }, 4000);
        const ping = async () => {
            try {
                const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 8000);
                const r = await fetch(`${API_BASE}/healthz`, { signal: ctl.signal, cache: "no-store" }); clearTimeout(t);
                // ANY HTTP answer (even a 404 from an older backend) means the server is awake; only a network failure/timeout means it is still starting
                void r; if (alive) setWaking(false); clearTimeout(slow); return;
            } catch { /* server not up yet */ }
            if (alive) timer = setTimeout(ping, 3000);
        };
        ping();
        return () => { alive = false; clearTimeout(slow); clearTimeout(timer); };
    }, []);
    if (!waking) return null;
    return <p role="status" data-testid="wake-banner" className="bg-surface2 px-3 py-1.5 text-center font-body text-meta">Server is waking up, this can take up to a minute…</p>;
}
