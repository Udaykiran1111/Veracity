import { useEffect, useRef } from "react";

const typing = (el) => !!el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));

// map: { "/": fn, "t": fn, "g h": fn (chord), "?": fn }. Ignored while typing in inputs or with Ctrl/Meta/Alt.
export default function useHotkeys(map, { enabled = true } = {}) {
    const ref = useRef(map);
    useEffect(() => { ref.current = map; });
    useEffect(() => {
        if (!enabled) return undefined;
        let chord = null, timer = null;
        const onKey = (e) => {
            if (e.ctrlKey || e.metaKey || e.altKey) return;
            const k = e.key;
            if (typing(e.target) && k !== "Escape") return;
            const m = ref.current;
            if (chord) {
                const fn = m[`${chord} ${k}`];
                chord = null; clearTimeout(timer);
                if (fn) { e.preventDefault(); fn(e); return; }
            }
            if (Object.keys(m).some((c) => c.startsWith(`${k} `))) {
                chord = k; clearTimeout(timer); timer = setTimeout(() => { chord = null; }, 1200); e.preventDefault(); return;
            }
            if (m[k]) { e.preventDefault(); m[k](e); }
        };
        window.addEventListener("keydown", onKey);
        return () => { window.removeEventListener("keydown", onKey); clearTimeout(timer); };
    }, [enabled]);
}
