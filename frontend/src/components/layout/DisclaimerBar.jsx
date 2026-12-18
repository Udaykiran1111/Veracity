import StatusBar from "./StatusBar";

// Always visible (fixed): status bar + disclaimer. Decision support only: no advice, no predictions.
export default function DisclaimerBar() {
    return (
        <div role="contentinfo" className="fixed inset-x-0 bottom-0 z-30 bg-surface/95 backdrop-blur">
            <StatusBar />
            <p className="px-3 py-1 text-center font-body text-caption text-muted">
                VERACITY is decision-support research, <strong className="font-semibold text-ink">not financial advice</strong>, and makes no price predictions. Market data: Yahoo Finance (unofficial; may be delayed). Missing data is shown as “—”.
            </p>
        </div>
    );
}
