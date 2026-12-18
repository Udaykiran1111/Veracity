import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useParams } from "react-router-dom";
import AppShell from "./components/layout/AppShell";
import { Skeleton } from "./components/common/States";

const Home = lazy(() => import("./pages/Home"));
const Stock = lazy(() => import("./pages/Stock"));
const Compare = lazy(() => import("./pages/Compare"));
const NotFound = lazy(() => import("./pages/NotFound"));

const PageFallback = () => (
    <div className="space-y-3" role="status" aria-label="Loading page">
        <Skeleton className="h-24 w-full" /><Skeleton className="h-72 w-full" />
    </div>
);
const LegacyCompany = () => { const { ticker } = useParams(); return <Navigate to={`/stock/${ticker}`} replace />; };

export default function App() {
    return (
        <Routes>
            <Route element={<AppShell />}>
                <Route index element={<Suspense fallback={<PageFallback />}><Home /></Suspense>} />
                <Route path="stock/:symbol" element={<Suspense fallback={<PageFallback />}><Stock /></Suspense>} />
                <Route path="compare" element={<Suspense fallback={<PageFallback />}><Compare /></Suspense>} />
                <Route path="company/:ticker/*" element={<LegacyCompany />} />
                <Route path="*" element={<Suspense fallback={<PageFallback />}><NotFound /></Suspense>} />
            </Route>
        </Routes>
    );
}
