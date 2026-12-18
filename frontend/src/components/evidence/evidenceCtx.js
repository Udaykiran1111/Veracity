import { createContext, useContext } from "react";
export const Ctx = createContext({ open: () => {}, close: () => {} });
const MetaCtx = createContext({});
export const useEvidenceDrawer = () => useContext(Ctx);
export const EvidenceMeta = MetaCtx.Provider;
export const useEvidenceMeta = () => useContext(MetaCtx);
