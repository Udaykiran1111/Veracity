import axios from "axios";

// Accept VITE_API_URL with or without a trailing /api.
export const API_BASE = String(import.meta.env.VITE_API_URL || "").replace(/\/+$/, "").replace(/\/api$/, "");

const http = axios.create({ baseURL: API_BASE, timeout: 45000 });

// Returns the JSON body; throws an Error with .status / .code (e.g. 404 SYMBOL_NOT_FOUND).
export async function getJson(path, params) {
    try {
        const res = await http.get(path, { params });
        return res.data;
    } catch (err) {
        const e = new Error(err.response?.data?.message || err.message || "Request failed");
        e.status = err.response?.status ?? 0;
        e.code = err.response?.data?.code || (err.code === "ECONNABORTED" ? "TIMEOUT" : "NETWORK");
        throw e;
    }
}

// POST helper (Ask AI). Non-2xx with a JSON body (e.g. 400 invalid question) is returned, not thrown, so the UI can show the message.
export async function postJson(path, body) {
    try {
        const res = await http.post(path, body, { validateStatus: (st) => st < 500 && st !== 429 });
        return res.data;
    } catch (err) {
        const e = new Error(err.response?.data?.message || err.message || "Request failed");
        e.status = err.response?.status ?? 0;
        e.code = err.response?.data?.code || "NETWORK";
        throw e;
    }
}
