// Letter avatar. No network request, so there are never broken images.
// (logo.clearbit.com no longer resolves; no free logo source was found to be reliable.)
export default function CompanyLogo({ symbol, name, className = "" }) {
    const source = (name || symbol || "?").replace(/^[^A-Za-z0-9]+/, "");
    const letter = (source[0] || "?").toUpperCase();
    return (
        <div
            aria-hidden="true"
            title={name || symbol}
            className={`flex items-center justify-center font-mono font-bold text-[#9aa0a6] bg-black/10 select-none ${className}`}
        >
            {letter}
        </div>
    );
}
