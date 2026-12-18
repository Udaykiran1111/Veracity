import { Moon, Sun } from "lucide-react";
import useTheme from "../../hooks/useTheme";

export default function ThemeToggle() {
    const { theme, toggleTheme } = useTheme();
    const next = theme === "dark" ? "light" : "dark";
    return (
        <button type="button" onClick={toggleTheme} className="btn px-2" aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme (t)`}>
            {theme === "dark" ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
        </button>
    );
}
