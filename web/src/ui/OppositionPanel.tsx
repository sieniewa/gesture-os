// Thumb-opposition comparison tool (M2). Shows precomputed study solutions (python/tools/thumb_study.py)
// and evaluates the CURRENT pose live with the same metric definitions (web/src/core/opposition.ts).
import study from "../../samples/opposition_study.json";
import type { PinchMetrics } from "../core/opposition";
import { OPP_PARAMS, PINCH_FINGERS } from "../core/opposition";
import { VARIANTS } from "../core/spec";
import { fmtDeg, fmtMm } from "../core/format";

const S = study as any;
const VARIANT_IDS = ["A", "B", "C", "D", "E"].filter((v) => VARIANTS[v]);
const FINGER_LABEL: Record<string, string> = { index: "Index", middle: "Middle", ring: "Ring", pinky: "Little" };
const CHECK_LABEL: Record<string, string> = {
  pad_contact: "Pad contact", pads_opposed: "Pads opposed", pads_facing: "Pads facing", no_hook: "No hook",
  no_self_intersection: "No intersection", within_limit_margin: "Limit margin",
  moderate_finger_abduction: "Finger abd ≤ 15°", thumb_palmar: "Thumb palmar",
};

interface Props {
  variant: string; setVariant: (v: string) => void; finger: string; setFinger: (f: string) => void;
  live: PinchMetrics | null; onLoadSolution: (variant: string, finger: string) => void; showPads: boolean; setShowPads: (b: boolean) => void;
}

export function OppositionPanel({ variant, setVariant, finger, setFinger, live, onLoadSolution, showPads, setShowPads }: Props) {
  const rub = OPP_PARAMS.rubric;
  return (
    <div className="panel-inner">
      <section className="section">
        <div className="section-head"><h3>Thumb opposition study</h3><span className="badge-proposed">experimental</span></div>
        <p className="hint">Variants A–E share the legacy segment lengths. Only A is the approved 20-DOF baseline; B–E are experimental and not validated anatomy. The rubric is a provisional proposal, not an acceptance criterion.</p>
        <div className="seg wrap" role="group" aria-label="Model variant">
          {VARIANT_IDS.map((v) => (
            <button key={v} className={variant === v ? "on" : ""} onClick={() => setVariant(v)} title={VARIANTS[v].description}>{v}</button>
          ))}
        </div>
        <div className="small"><b>{variant}</b> · {VARIANTS[variant]?.label}</div>
        <p className="hint">{VARIANTS[variant]?.description}</p>
        <div className="seg" role="group" aria-label="Target finger">
          {PINCH_FINGERS.map((f) => <button key={f} className={finger === f ? "on" : ""} onClick={() => setFinger(f)}>{FINGER_LABEL[f]}</button>)}
        </div>
        <div className="row-between">
          <button className="btn primary" onClick={() => onLoadSolution(variant, finger)}>Load solved posture</button>
          <label className="check"><input type="checkbox" id="show-pads" checked={showPads} onChange={(e) => setShowPads(e.target.checked)} /> Pad markers</label>
        </div>
      </section>

      <section className="section">
        <div className="section-head"><h3>Current pose · thumb–{FINGER_LABEL[finger].toLowerCase()}</h3>
          {live && <span className={`verdict ${live.natural_provisional ? "ok" : "bad"}`}>{live.natural_provisional ? "passes provisional rubric" : "fails provisional rubric"}</span>}</div>
        {!live ? <div className="notice">Pinch metrics need a complete pose (no unavailable joints).</div> : (
          <>
            <div className="chips">
              {Object.entries(live.rubric).map(([k, ok]) => <span key={k} className={`chip-check ${ok ? "pass" : "fail"}`}>{ok ? "✓" : "✕"} {CHECK_LABEL[k]}</span>)}
            </div>
            <table className="metric-table mono">
              <tbody>
                <tr><td className="lbl">Pad gap (≤ {fmtMm(rub.pad_gap_abs_max_m, 0)} mm)</td><td>{fmtMm(live.pad_gap_m, 1)} mm</td></tr>
                <tr><td className="lbl">Tip separation</td><td>{fmtMm(live.tip_separation_m, 1)} mm</td></tr>
                <tr><td className="lbl">Pad opposition (≤ {fmtDeg(rub.pad_opposition_angle_max_rad, 0)}°)</td><td>{fmtDeg(live.pad_opposition_angle_rad, 0)}°</td></tr>
                <tr><td className="lbl">Pad facing (≤ {fmtDeg(rub.pad_facing_angle_max_rad, 0)}°)</td><td>{fmtDeg(live.pad_facing_angle_rad, 0)}°</td></tr>
                <tr><td className="lbl">Finger flexion total · DIP−PIP</td><td>{fmtDeg(live.finger_total_flexion_rad, 0)}° · {fmtDeg(live.dip_minus_pip_rad, 0)}°</td></tr>
                <tr><td className="lbl">Finger abduction · thumb palmar z</td><td>{fmtDeg(live.finger_abduction_abs_rad, 0)}° · {fmtMm(live.thumb_min_palmar_z_m, 1)} mm</td></tr>
                <tr><td className="lbl">Max penetration</td><td>{fmtMm(live.max_penetration_m, 1)} mm{live.max_penetration_pair ? ` (${live.max_penetration_pair})` : ""}</td></tr>
                <tr><td className="lbl">Min limit margin</td><td>{(live.min_limit_margin_fraction * 100).toFixed(0)}% ({live.limiting_joint})</td></tr>
                <tr><td className="lbl">Contact sensitivity</td><td>{live.contact_sensitivity_mm_per_deg?.toFixed(2)} mm/°</td></tr>
              </tbody>
            </table>
          </>
        )}
      </section>

      <section className="section">
        <div className="section-head"><h3>Study results</h3><span className="muted small">click a cell to load</span></div>
        <div className="table-wrap">
          <table className="table mono opp-table">
            <thead><tr><th>variant</th>{PINCH_FINGERS.map((f) => <th key={f}>{FINGER_LABEL[f]}</th>)}</tr></thead>
            <tbody>
              {VARIANT_IDS.filter((v) => S.results?.[v]).map((v) => (
                <tr key={v}>
                  <td>{v}</td>
                  {PINCH_FINGERS.map((f) => {
                    const m = S.results[v][f].metrics;
                    const fails = Object.values(m.rubric).filter((x) => !x).length;
                    return (
                      <td key={f} className={`opp-cell ${m.natural_provisional ? "pass" : "fail"} ${v === variant && f === finger ? "sel" : ""}`}
                        onClick={() => { setVariant(v); setFinger(f); onLoadSolution(v, f); }}
                        title={Object.entries(m.rubric).filter(([, ok]) => !ok).map(([k]) => CHECK_LABEL[k]).join(", ") || "all checks pass"}>
                        {m.natural_provisional ? "pass" : `${fails} fail`}<br /><span className="muted">{fmtDeg(m.pad_opposition_angle_rad, 0)}° · {fmtMm(m.pad_gap_m, 1)}</span>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">Cell: rubric failures · pad opposition angle · pad gap (mm). Full numbers: docs/reports/m2-thumb-opposition.md.{S.quick ? " QUICK RUN — small solver budget." : ""}</p>
      </section>
    </div>
  );
}
