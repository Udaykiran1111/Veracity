import { Area, AreaChart, ResponsiveContainer, YAxis } from "recharts";
import { useChart } from "./chartData";
import { Skeleton } from "../common/States";
import { isNum } from "../../lib/format";

// Real intraday sparkline (1D bars from /api/stocks/:symbol/chart). No data -> says so; never a fake line.
export default function MiniChart({ symbol, height = 36 }) {
    const q = useChart(symbol, "1D");
    if (q.isPending) return <Skeleton className="w-full" style={{ height }} />;
    const pts = q.data?.points || [];
    if (q.isError || pts.length < 2) return <p className="text-caption text-muted" style={{ height }}>No chart data</p>;
    const base = isNum(q.data.previousClose) ? q.data.previousClose : pts[0].c;
    const up = pts[pts.length - 1].c >= base;
    const color = up ? "rgb(var(--gain))" : "rgb(var(--loss))";
    return (
        <div style={{ height }} aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%" debounce={50}>
                <AreaChart accessibilityLayer={false} data={pts} margin={{ top: 2, right: 0, left: 0, bottom: 0 }}>
                    <YAxis hide domain={["dataMin", "dataMax"]} />
                    <Area dataKey="c" type="monotone" stroke={color} strokeWidth={1.5} fill={color} fillOpacity={0.12} dot={false} isAnimationActive={false} />
                </AreaChart>
            </ResponsiveContainer>
        </div>
    );
}
