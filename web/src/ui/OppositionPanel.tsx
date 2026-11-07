// M2b opposition comparison tool. Shows the matched B/E study (python/tools/m2b_study.py) and evaluates the CURRENT
// pose live with the same definitions (web/src/core/opposition.ts). Nothing here is a validated natural pinch.
import study from "../../samples/opposition_study.json";
import type { PinchMetrics } from "../core/opposition";
import { OPP_PARAMS, PINCH_FINGERS } from "../core/opposition";
import { fmtDeg, fmtMm } from "../core/format";

const S = study as any;
export const STUDY_CONDITIONS: any[] = S.conditions ?? [];
const STUDY_VARIANTS = Object.keys(S.variants ?? {});
const FINGER_LABEL: Record<string, string> = { index: "Index", middle: "Middle", ring: "Ring", pinky: "Little" };
const CHECK_LABEL: Record<string, string> = {
  surface_contact: "Contact", normals_opposed: "Normals opposed", contacts_facing: "Facing", no_hook: "No hook",
  curl_within_limit: "Curl", sideways_tilt_within_limit: "Tilt", no_self_intersection: "No intersection",
  within_limit_margin: "Limit margin", thumb_palmar: "Thumb palmar",
};
const FACTOR_LABEL: Record<string, string> = {
  baseline: "Baseline", cmc_local: "CMC ±5 mm", cmc_stress: "CMC ±10 mm (stress)", hyperext: "Thumb extension",
  relax: "Non-target fingers", curl: "Curl limit", tilt: "Tilt limit", pinch_type: "Pinch type",
};

interface Props {
  variant: string; setVariant: (v: string) => void; finger: string; setFinger: (f: string) => void;
  condition: string; setCondition: (c: string) => void;
  live: PinchMetrics | null; onLoadSolution: (condition: string, variant: string, finger: string, polished?: boolean) => void;
  showPads: boolean; setShowPads: (b: boolean) => void;
}

export function OppositionPanel({ variant, setVariant, finger, setFinger, condition, setCondition, live, onLoadSolution, showPads, setShowPads }: Props) {
  const cond = STUDY_CONDITIONS.find((c) => c.id === condition) ?? STUDY_CONDITIONS[0];
  const res = S.results?.[condition]?.[variant]?.[finger];
  const pol = S.polished?.results?.[condition]?.[variant]?.[finger];
  const factors = [...new Set(STUDY_CONDITIONS.map((c) => c.factor))];
  const ck = OPP_PARAMS.checks;
  return (
    <div className="panel-inner">
      <section className="section">
        <div className="section-head"><h3>Opposition study · M2b</h3><span className="badge-proposed">exploratory</span></div>
        <p className="hint">B (4-DOF, revised axes) is the canonical-compatible control; E (5 thumb DOFs + coupled CMC rotation) is the leading experimental candidate. Same solver budget, seeds, contact geometry and conditions for both. Passing the provisional checks is not a validated natural pinch.</p>
        <div className="seg" role="group" aria-label="Variant">
          {STUDY_VARIANTS.map((v) => <button key={v} className={variant === v ? "on" : ""} onClick={() => setVariant(v)} title={S.variants[v].description}>{v} · {S.variants[v].label}</button>)}
        </div>
        <label className="small" htmlFor="cond-select">Condition (one factor varied from baseline)</label>
        <select id="cond-select" className="select wide" value={condition} onChange={(e) => setCondition(e.target.value)}>
          {factors.map((f) => (
            <optgroup key={f} label={FACTOR_LABEL[f] ?? f}>
              {STUDY_CONDITIONS.filter((c) => c.factor === f).map((c) => <option key={c.id} value={c.id}>{c.id}</option>)}
            </optgroup>
          ))}
        </select>
        <div className="seg" role="group" aria-label="Target finger">
          {PINCH_FINGERS.map((f) => (
            <button key={f} className={finger === f ? "on" : ""} disabled={cond?.pinch_type === "lateral" && f !== "index"} onClick={() => setFinger(f)}>{FINGER_LABEL[f]}</button>
          ))}
        </div>
        <div className="row-between">
          <div className="row-gap">
            <button className="btn primary" disabled={!res} onClick={() => onLoadSolution(condition, variant, finger)}>Load best start</button>
            <button className="btn" disabled={!pol} onClick={() => onLoadSolution(condition, variant, finger, true)} title="Stage 2: re-descended with interior objective margins; evaluated with unchanged checks">Load polished</button>
          </div>
          <label className="check"><input type="checkbox" id="show-pads" checked={showPads} onChange={(e) => setShowPads(e.target.checked)} /> Pad markers</label>
        </div>
        {res && (
          <table className="metric-table mono">
            <tbody>
              <tr><td className="lbl">Starts passing all checks</td><td>{res.passing_starts}/{res.n_starts}</td></tr>
              <tr><td className="lbl">Cost best · median · worst</td><td>{res.cost_best.toFixed(2)} · {res.cost_median.toFixed(2)} · {res.cost_worst.toFixed(2)}</td></tr>
              <tr><td className="lbl">Best start (seed) · termination</td><td>{res.best.seed} · {res.starts.find((s: any) => s.seed === res.best.seed)?.termination}</td></tr>
              {pol && <tr><td className="lbl">Stage-2 polished</td><td className={pol.metrics.passes_provisional_checks ? "ok" : "bad"}>{pol.metrics.passes_provisional_checks ? "passes" : "fails"} provisional checks</td></tr>}
            </tbody>
          </table>
        )}
      </section>

      <section className="section">
        <div className="section-head"><h3>Current pose · {cond?.pinch_type ?? "pulp"} · thumb–{FINGER_LABEL[finger].toLowerCase()}</h3>
          {live && <span className={`verdict ${live.passes_provisional_checks ? "ok" : "bad"}`}>{live.passes_provisional_checks ? "passes provisional checks" : "fails provisional checks"}</span>}</div>
        {!live ? <div className="notice">Pinch metrics need a complete pose in a single-hand view with the wrist off.</div> : (
          <>
            <div className="chips">
              {Object.entries(live.checks).map(([k, ok]) => <span key={k} className={`chip-check ${ok ? "pass" : "fail"}`}>{ok ? "✓" : "✕"} {CHECK_LABEL[k] ?? k}</span>)}
            </div>
            <table className="metric-table mono">
              <tbody>
                <tr><td className="lbl">Surface separation · tip separation</td><td>{fmtMm(live.surface_separation_m, 1)} · {fmtMm(live.tip_separation_m, 1)} mm</td></tr>
                <tr><td className="lbl">Normal mismatch · facing (≤ {fmtDeg(ck.normal_mismatch.max_rad, 0)}°)</td><td>{fmtDeg(live.normal_mismatch_rad, 0)}° · {fmtDeg(live.pad_facing_angle_rad, 0)}°</td></tr>
                <tr><td className="lbl">MCP / PIP / DIP · curl</td><td>{fmtDeg(live.target_flexion_rad.mcp, 0)} / {fmtDeg(live.target_flexion_rad.pip, 0)} / {fmtDeg(live.target_flexion_rad.dip, 0)} · {fmtDeg(live.curl_rad, 0)}°</td></tr>
                <tr><td className="lbl">Sideways tilt (radial +)</td><td>{fmtDeg(live.sideways_tilt_rad, 0)}°</td></tr>
                <tr><td className="lbl">Thumb palmar z · hyperextension</td><td>{fmtMm(live.thumb_min_palmar_z_m, 1)} mm · {Object.keys(live.thumb_hyperextension).length ? Object.entries(live.thumb_hyperextension).map(([j, v]) => `${j.replace("thumb_", "")} ${fmtDeg(v, 0)}°`).join(", ") : "none"}</td></tr>
                <tr><td className="lbl">Max penetration</td><td>{fmtMm(live.max_penetration_m, 1)} mm{live.max_penetration_pair ? ` (${live.max_penetration_pair})` : ""}</td></tr>
                <tr><td className="lbl">Contact sensitivity</td><td>{live.contact_sensitivity_mm_per_deg?.toFixed(2)} mm/°</td></tr>
              </tbody>
            </table>
            <div className="metric-caption">Joints within 5 % of a solver bound</div>
            {live.limit_contacts.length === 0 ? <p className="hint">None.</p> : (
              <table className="metric-table mono"><tbody>
                {live.limit_contacts.map((x) => <tr key={x.joint}><td className="lbl">{x.joint}</td><td>{fmtDeg(x.value_rad, 1)}° · {fmtDeg(x.margin_rad, 1)}° from {x.nearer_bound} ({fmtDeg(x.nearer_bound === "lower" ? x.lower_rad : x.upper_rad, 0)}°)</td></tr>)}
              </tbody></table>
            )}
          </>
        )}
      </section>

      <section className="section">
        <div className="section-head"><h3>Baseline-relative results</h3><span className="muted small">passing starts / 6 · click to load</span></div>
        <div className="table-wrap">
          <table className="table mono opp-table">
            <thead><tr><th>condition</th><th>var</th>{PINCH_FINGERS.map((f) => <th key={f}>{FINGER_LABEL[f]}</th>)}</tr></thead>
            <tbody>
              {STUDY_CONDITIONS.flatMap((c) => STUDY_VARIANTS.map((v) => (
                <tr key={`${c.id}-${v}`}>
                  <td>{c.id}</td><td>{v}</td>
                  {PINCH_FINGERS.map((f) => {
                    const r = S.results?.[c.id]?.[v]?.[f];
                    if (!r) return <td key={f} className="opp-cell">—</td>;
                    const m = r.best.metrics;
                    const pp = S.polished?.results?.[c.id]?.[v]?.[f]?.metrics?.passes_provisional_checks;
                    return (
                      <td key={f} className={`opp-cell ${r.passing_starts > 0 || pp ? "pass" : "fail"} ${c.id === condition && v === variant && f === finger ? "sel" : ""}`}
                        onClick={() => { setCondition(c.id); setVariant(v); setFinger(f); onLoadSolution(c.id, v, f); }}
                        title={Object.entries(m.checks).filter(([, ok]) => !ok).map(([k]) => CHECK_LABEL[k] ?? k).join(", ") || "all checks pass"}>
                        {r.passing_starts}/{r.n_starts}{pp ? " · P✓" : ""}<br /><span className="muted">{fmtDeg(m.normal_mismatch_rad, 0)}° · {r.cost_best.toFixed(1)}</span>
                      </td>
                    );
                  })}
                </tr>
              )))}
            </tbody>
          </table>
        </div>
        <p className="hint">Cell: starts passing all checks (P✓ = stage-2 polished solution passes) · best-start normal mismatch · best cost. Reports: docs/reports/m2b-study.md, m2b-summary.md.{S.quick ? " QUICK RUN." : ""}</p>
      </section>
    </div>
  );
}
