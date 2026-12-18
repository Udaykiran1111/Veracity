import { useRef, useState } from "react";
import { Link, Outlet, useNavigate } from "react-router-dom";
import { Keyboard } from "lucide-react";
import GlobalSearch from "../search/GlobalSearch";
import ThemeToggle from "./ThemeToggle";
import DisclaimerBar from "./DisclaimerBar";
import ShortcutsDialog from "./ShortcutsDialog";
import TickerTape from "./TickerTape";
import WakeBanner from "./WakeBanner";
import EvidenceProvider from "../evidence/EvidenceContext";
import useHotkeys from "../../hooks/useHotkeys";
import { toggleTheme } from "../../hooks/useTheme";

export default function AppShell() {
    const searchRef = useRef(null);
    const navigate = useNavigate();
    const [help, setHelp] = useState(false);

    useHotkeys({
        "/": () => searchRef.current?.focus(),
        t: toggleTheme,
        "?": () => setHelp(true),
        "g h": () => navigate("/")
    });

    return (
        <div className="min-h-screen pb-20">
            <a href="#main" className="sr-only-focusable absolute left-2 top-2 z-50 rounded bg-accent px-3 py-1.5 text-onaccent">Skip to content</a>
            <WakeBanner />
            <TickerTape />
            <header className="sticky top-0 z-30 bg-bg/95 backdrop-blur">
                <div className="mx-auto flex max-w-[1400px] items-center gap-3 px-3 py-2 sm:px-4">
                    <Link to="/" className="flex shrink-0 items-baseline gap-1.5 rounded" aria-label="VERACITY home">
                        <span className="text-base font-bold uppercase tracking-[0.2em] text-accent">VERACITY</span>
                    </Link>
                    <div className="flex min-w-0 flex-1 justify-center"><GlobalSearch inputRef={searchRef} /></div>
                    <div className="flex shrink-0 items-center gap-2">
                        <button type="button" className="btn hidden px-2 sm:inline-flex" onClick={() => setHelp(true)} aria-label="Keyboard shortcuts" title="Keyboard shortcuts (?)"><Keyboard size={16} aria-hidden="true" /></button>
                        <ThemeToggle />
                    </div>
                </div>
            </header>
            <EvidenceProvider>
                <main id="main" className="mx-auto max-w-[1400px] px-3 py-4 sm:px-4" tabIndex={-1}><Outlet /></main>
            </EvidenceProvider>
            <DisclaimerBar />
            <ShortcutsDialog open={help} onClose={() => setHelp(false)} />
        </div>
    );
}
