/** @type {import('tailwindcss').Config} */
const c = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
    content: ["./index.html", "./src/**/*.{js,jsx}"],
    darkMode: ["selector", '[data-theme="dark"]'],
    theme: {
        extend: {
            colors: {
                bg: c("bg"), surface: c("surface"), surface2: c("surface-2"), line: c("border"),
                ink: c("text"), muted: c("text-muted"), accent: c("accent"), onaccent: c("on-accent"),
                gain: c("gain"), loss: c("loss"), focus: c("focus")
            },
            fontFamily: {
                // UI chrome (labels, tabs, headings, nav): Plex Sans Condensed; body paragraphs: Plex Sans; every number/ticker/table: Plex Mono
                sans: ['"IBM Plex Sans Condensed"', "system-ui", "sans-serif"],
                body: ['"IBM Plex Sans"', "system-ui", "sans-serif"],
                mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"]
            },
            borderRadius: { DEFAULT: "2px", sm: "2px", md: "2px", lg: "3px", xl: "4px", "2xl": "4px", full: "2px" },
            fontSize: { caption: ["10.5px", "1.4"], meta: ["11.5px", "1.4"], table: ["12.5px", "1.4"] }
        }
    },
    plugins: []
};
