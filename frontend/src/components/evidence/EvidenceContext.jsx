import { useCallback, useMemo, useRef, useState } from "react";
import EvidenceDrawer from "./EvidenceDrawer";

import { Ctx } from "./evidenceCtx";

// One drawer for the whole app. open(item, triggerEl) shows it; closing returns focus to the trigger.
export default function EvidenceProvider({ children }) {
    const [item, setItem] = useState(null);
    const trigger = useRef(null);
    const open = useCallback((it) => { trigger.current = document.activeElement; setItem(it); }, []);
    const close = useCallback(() => { setItem(null); const t = trigger.current; if (t && t.focus) setTimeout(() => t.focus(), 0); }, []);
    const value = useMemo(() => ({ open, close, item }), [open, close, item]);
    return (
        <Ctx.Provider value={value}>
            {children}
            <EvidenceDrawer item={item} onClose={close} />
        </Ctx.Provider>
    );
}
