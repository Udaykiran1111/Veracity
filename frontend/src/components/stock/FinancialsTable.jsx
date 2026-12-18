import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api";
import { DASH, fmtCompact, fmtPrice, isNum } from "../../lib/format";
import { EmptyState, ErrorState, PartialNote, Skeleton } from "../common/States";

const LABELS = {
    revenue: "Revenue", costOfRevenue: "Cost of revenue", grossProfit: "Gross profit", researchAndDevelopmentExpenses: "R&D expenses",
    sellingGeneralAndAdministrativeExpenses: "SG&A expenses", operatingIncome: "Operating income", ebitda: "EBITDA", interestExpense: "Interest expense",
    netIncome: "Net income", eps: "EPS",
    cashAndCashEquivalents: "Cash & equivalents", cashAndShortTermInvestments: "Cash & short-term investments", netReceivables: "Receivables", inventory: "Inventory",
    totalCurrentAssets: "Total current assets", totalAssets: "Total assets", accountPayables: "Accounts payable", shortTermDebt: "Short-term debt", longTermDebt: "Long-term debt",
    totalDebt: "Total debt", totalLiabilities: "Total liabilities", totalEquity: "Total equity",
    operatingCashFlow: "Operating cash flow", capitalExpenditure: "Capital expenditure", freeCashFlow: "Free cash flow", dividendsPaid: "Dividends paid",
    commonStockRepurchased: "Share repurchases", repaymentOfDebt: "Debt repayment"
};
const KEEP = new Set(["eps", "ebitda", "revenue", "netIncome"]); // always shown, even when empty
const TYPES = [["income", "Income statement"], ["balance", "Balance sheet"], ["cashflow", "Cash flow"]];

function heading(row, period) {
    const d = new Date(`${row.periodEnd}T00:00:00Z`);
    return period === "annual" ? `FY ${row.fiscalYear || d.getUTCFullYear()}` : d.toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
}

function Cell({ field, row, currency, priceCurrency }) {
    const v = row.values[field], meta = row.meta?.[field];
    if (!isNum(v)) return <td className="num whitespace-nowrap border-t border-line/60 px-2 py-1.5 text-right text-muted group-hover:bg-surface2/50" title={meta?.unavailable || "Data unavailable"}>{DASH}<span className="sr-only"> Data unavailable</span></td>;
    const text = field === "eps" ? fmtPrice(v, meta?.currency || priceCurrency, 2) : fmtCompact(v, currency);
    return (
        <td className="num whitespace-nowrap border-t border-line/60 px-2 py-1.5 text-right group-hover:bg-surface2/50">
            {text}
            {meta?.derived && <sup className="ml-0.5 cursor-help text-accent" title={`Derived: ${meta.formula}${meta.approximate ? " (approximation)" : ""}. Inputs: ${JSON.stringify(meta.inputs)}`}>ƒ<span className="sr-only"> derived</span></sup>}
            {meta?.note && !meta.derived && <sup className="ml-0.5 cursor-help text-muted" title={meta.note}>n<span className="sr-only"> normalized</span></sup>}
            {meta?.reported && <sup className="ml-0.5 cursor-help text-muted" title="Reported by the company (Yahoo earnings history)">r<span className="sr-only"> reported</span></sup>}
        </td>
    );
}

export default function FinancialsTable({ symbol }) {
    const [type, setType] = useState("income");
    const [period, setPeriod] = useState("annual");
    const q = useQuery({ queryKey: ["statements", symbol, type, period], queryFn: () => getJson(`/api/stocks/${encodeURIComponent(symbol)}/statements`, { type, period }), staleTime: 3600_000 });
    const d = q.data?.data;
    const rows = d?.rows || [];
    const fields = d ? d.fields.filter((f) => KEEP.has(f) || rows.some((r) => isNum(r.values[f]))) : [];
    const hidden = d ? d.fields.length - fields.length : 0;
    return (
        <section aria-labelledby="fin-h">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 id="fin-h" className="text-base font-semibold">Financial statements</h2>
                <div className="flex flex-wrap gap-2">
                    <div role="tablist" aria-label="Statement" className="flex">{TYPES.map(([k, l]) => <button key={k} role="tab" type="button" aria-selected={type === k} onClick={() => setType(k)} className="tab">{l}</button>)}</div>
                    <div role="group" aria-label="Period" className="flex overflow-hidden rounded-md">{["annual", "quarterly"].map((p) => <button key={p} type="button" aria-pressed={period === p} onClick={() => setPeriod(p)} className={`px-3 py-1 text-meta capitalize ${period === p ? "font-semibold text-accent underline decoration-2 underline-offset-[5px]" : "text-muted hover:text-ink"}`}>{p}</button>)}</div>
                </div>
            </div>
            {q.isPending ? <div className="space-y-2">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-7 w-full" />)}</div>
                : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} title="Statements unavailable" />
                    : q.data.status === "unavailable" ? <EmptyState title="Statements unavailable" reason={q.data.reason} />
                        : (
                            <>
                                <PartialNote missing={q.data.missing} className="mb-2" />
                                {d.currency && d.priceCurrency && d.currency !== d.priceCurrency && (
                                    <p role="note" className="mb-2 rounded-md bg-surface2 px-3 py-1.5 text-meta">Statement amounts are in <strong>{d.currency}</strong>; the share price and EPS are in <strong>{d.priceCurrency}</strong>. They are not converted.</p>
                                )}
                                <div className="scroll-x relative rounded-lg" role="region" aria-label="Financial statement table, scrolls horizontally" tabIndex={0} data-testid="fin-scroll">
                                    <table className="w-full min-w-max border-separate border-spacing-0 text-table">
                                        <caption className="sr-only">{TYPES.find((t) => t[0] === type)[1]}, {period}, amounts in {d.currency || "the statement currency"}</caption>
                                        <thead className="bg-surface2 text-meta text-muted"><tr>
                                            <th scope="col" className="sticky left-0 z-10 w-[7.5rem] min-w-[7.5rem] max-w-[7.5rem] bg-surface2 px-2 py-2 text-left align-bottom text-caption font-normal sm:w-auto sm:min-w-[11rem] sm:max-w-none sm:text-meta">{d.currency ? `Amounts in ${d.currency}` : "Line item"}</th>
                                            {rows.map((r) => <th key={r.periodEnd} scope="col" className="num min-w-[6.5rem] whitespace-nowrap px-2 py-2 text-right">{heading(r, period)}</th>)}
                                        </tr></thead>
                                        <tbody>
                                            {fields.map((f) => (
                                                <tr key={f} className="group">
                                                    <th scope="row" className="sticky left-0 z-10 w-[7.5rem] min-w-[7.5rem] max-w-[7.5rem] border-t border-line/60 bg-surface px-2 py-1.5 text-left text-caption font-normal text-muted group-hover:bg-surface2 sm:w-auto sm:min-w-[11rem] sm:max-w-none sm:text-meta">{LABELS[f] || f}</th>
                                                    {rows.map((r) => <Cell key={r.periodEnd} field={f} row={r} currency={d.currency} priceCurrency={d.priceCurrency} />)}
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                                <p className="mt-1.5 text-caption text-muted sm:hidden" aria-hidden="true">Swipe the table sideways to see every period. The line-item column stays in place.</p>
                                <p className="mt-2 text-caption text-muted">
                                    <sup className="text-accent">ƒ</sup> derived by VERACITY (hover for formula and inputs) · <sup>n</sup> normalized by Yahoo (adjusted for unusual items) · <sup>r</sup> reported. “—” = Data unavailable from Yahoo{hidden ? `; ${hidden} line item(s) with no data for this company are hidden` : ""}. Period EPS is only reported for the last 4 quarters.
                                </p>
                            </>
                        )}
        </section>
    );
}
