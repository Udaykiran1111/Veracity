// Font-loading gate: reveal the page only when the three self-hosted families are ready, so there is no flash of unstyled text.
export const FAMILIES = ['400 12px "IBM Plex Mono"', '600 12px "IBM Plex Mono"', '400 12px "IBM Plex Sans"', '400 12px "IBM Plex Sans Condensed"', '600 12px "IBM Plex Sans Condensed"'];

export function whenFontsReady(timeoutMs = 2500) {
    const done = () => document.documentElement.classList.add("fonts-ready");
    if (!document.fonts || !document.fonts.load) return done();
    const timer = new Promise((r) => setTimeout(r, timeoutMs));
    return Promise.race([Promise.all(FAMILIES.map((f) => document.fonts.load(f))), timer]).then(done, done);
}
