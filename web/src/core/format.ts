export const RAD2DEG = 180 / Math.PI;
export const fmtDeg = (r: number | null | undefined, d = 1) => (r === null || r === undefined || Number.isNaN(r) ? "—" : (r * RAD2DEG).toFixed(d));
export const fmtRad = (r: number | null | undefined, d = 3) => (r === null || r === undefined || Number.isNaN(r) ? "—" : r.toFixed(d));
export const fmtMm = (m: number | null | undefined, d = 1) => (m === null || m === undefined || Number.isNaN(m) ? "—" : (m * 1000).toFixed(d));
export const fmtS = (ns: number) => (ns / 1e9).toFixed(3);
export function jointLabel(name: string) {
  const parts = name.split("_");
  const label = parts.slice(1).map((p) => (p === "flex" ? "flex" : p === "abd" ? "abd" : p === "dev" ? "dev" : p.toUpperCase())).join(" ");
  return parts[0] !== "thumb" && name.endsWith("_mcp_abd") ? `${label} ±` : label;
}
/** Format a value that is already in millimetres (benchmark *_mm fields). */
export const fmtMmV = (mm: number | null | undefined, d = 1) => (mm === null || mm === undefined || Number.isNaN(mm) ? "—" : mm.toFixed(d));
