import { Link } from "react-router-dom";
import { EmptyState } from "../components/common/States";

export default function NotFound() {
    return (
        <div className="mx-auto max-w-lg py-16">
            <EmptyState title="Page not found" reason="That page does not exist. Search for a company above, or go back to the markets overview." />
            <p className="mt-4 text-center"><Link to="/" className="btn">Markets overview</Link></p>
        </div>
    );
}
