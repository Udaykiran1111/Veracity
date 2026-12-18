const NAMES = { "^GSPC": "US", "^NSEI": "India", "^FTSE": "UK", "^N225": "Japan" };
const TEXT = { open: "Open", pre: "Pre-market", post: "After-hours", closed: "Closed", unknown: "Unknown" };

// Derived from each index quote's market state (Yahoo marketState) — not from a hard-coded schedule.
export default function MarketStatus({ indices }) {
    const rows = Object.entries(NAMES).map(([sym, name]) => [name, indices.find((i) => i.symbol === sym)]).filter(([, q]) => q);
    if (rows.length === 0) return null;
    return (
        <section className="panel p-3 sm:p-4" aria-labelledby="ms-h">
            <h2 id="ms-h" className="mb-2">Market status</h2>
            <ul className="space-y-1.5 text-table">
                {rows.map(([name, q]) => (
                    <li key={name} className="flex items-center justify-between">
                        <span>{name}</span>
                        <span className={`chip ${q.state === "open" ? "text-gain" : ""}`}><span aria-hidden="true">{q.state === "open" ? "●" : "○"}</span> {TEXT[q.state] || TEXT.unknown}</span>
                    </li>
                ))}
            </ul>
        </section>
    );
}
