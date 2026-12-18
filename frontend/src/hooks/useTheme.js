import { useSyncExternalStore } from "react";

const listeners = new Set();
const get = () => (document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark");
const subscribe = (l) => { listeners.add(l); return () => listeners.delete(l); };

export function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("veracity.theme", theme); } catch { /* ignore */ }
    listeners.forEach((l) => l());
}
export const toggleTheme = () => setTheme(get() === "dark" ? "light" : "dark");

// Dark is the default; the choice persists in localStorage (applied before first paint in index.html).
export default function useTheme() {
    const theme = useSyncExternalStore(subscribe, get, () => "dark");
    return { theme, setTheme, toggleTheme };
}
