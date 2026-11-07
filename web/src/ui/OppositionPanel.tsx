// M3a opposition comparison tool. Shows the axis-corrected Bc/Ec study with the constrained solver
// (python/tools/m3a_study.py) and evaluates the CURRENT pose live with the same definitions. Not a validated natural pinch.
import study from "../../samples/m3a_study.json";
import migration from "../../samples/m4_contact_migration.json";
import type { PinchMetrics } from "../core/opposition";
import type { PinchMetricsV1 } from "../core/oppositionContact";
import type { ContactResult } from "../core/contact";
import { OPP_PARAMS, PINCH_FINGERS } from "../core/opposition";
import { fmtDeg, fmtMm } from "../core/format";

const S0 = study as any;
const S = { ...S0, results: S0.results?.constrained ?? {}, heuristic: S0.results?.heuristic ?? {} };
export const STUDY_CONDITIONS: any[] = S.conditions ?? [];
const STUDY_VARIANTS = Object.keys(S.variants ?? {});
const FINGER_LABEL: Record<string, string> = { index: "Index", middle: "Middle", ring: "Ring", pinky: "Little" };
const CHECK_LABEL: Record<string, string> = {
  surface_contact: "Contact", normals_opposed: "Normals opposed", contacts_facing: "Facing", no_hook: "No hook",
  curl_within_limit: "Curl", sideways_tilt_within_limit: "Tilt", no_self_intersection: "No intersection",
  within_limit_margin: "Limit margin", thumb_palmar: "Thumb palmar",
  contact_on_permitted_patches: "On permitted patches", patch_alignment: "Patch-centre offset (rev 5)", normal_opposition: "Normal opposition",
};
const MIG = migration as any;
const FACTOR_LABEL: Record<string, string> = {
  baseline: "Baseline (no hyperextension)", ext: "Thumb extension", cmc: "CMC ±5 mm", pad: "Pad size", curl: "Curl limit", type: "Pinch type",
};

interface Props {
  variant: string; setVariant: (v: string) => void; finger: string; setFinger: (f: string) => void;
  condition: string; setCondition: (c: string) => void;
  live: PinchMetrics | null; liveV1: PinchMetricsV1 | null; onLoadSolution: (condition: string, variant: string, finger: string) => void;
  showPads: boolean; setShowPads: (b: boolean) => void;
  contact: ContactResult | null; contactType: string; setContactType: (t: string) => void;
  showPatches: boolean; setShowPatches: (b: boolean) => void;
}
const STATE_LABEL: Record<string, string> = { allowed_contact: "allowed contact", wrong_surface: "wrong surface", no_contact: "no contact", excessive_penetration: "excessive penetration" };

export function OppositionPanel({ variant, setVariant, finger, setFinger, condition, setCondition, live, liveV1, onLoadSolution, showPads, setShowPads,
  contact, contactType, setContactType, showPatches, setShowPatches }: Props) {
  const cond = STUDY_CONDITIONS.find((c) => c.id === condition) ?? STUDY_CONDITIONS[0];
  const res = S.results?.[condition]?.[variant]?.[finger];
  const heur = S.heuristic?.[condition]?.[variant]?.[finger];
  const factors = [...new Set(STUDY_CONDITIONS.map((c) => c.factor))];
  const ck = OPP_PARAMS.checks;
  return (
    <div className="panel-inner">
      <section className="section">
        <div className="section-head"><h3>Opposition study · M3a</h3><span className="badge-proposed">historical · sphere-v0</span></div>
        <p className="hint"><b>Historical results, legacy geometry sphere-v0</b> (reproduced exactly, never altered). The active geometry is contact-v1 — see the verdict below and the re-solved table. Bc (4-DOF) and Ec (5 thumb DOFs + coupled CMC rotation) use the corrected CMC axes. Constrained solver, 6 starts, identical conditions. Passing the provisional checks is not a validated natural pinch; extension-dependent results are flagged.</p>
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
          <button className="btn primary" disabled={!res} onClick={() => onLoadSolution(condition, variant, finger)}>Load best start</button>
          <label className="check"><input type="checkbox" id="show-pads" checked={showPads} onChange={(e) => setShowPads(e.target.checked)} /> Pad markers</label>
        </div>
        {res && (
          <table className="metric-table mono">
            <tbody>
              <tr><td className="lbl">Constrained: starts passing all checks</td><td>{res.passing_starts}/{res.n_starts}</td></tr>
              {heur && <tr><td className="lbl">Heuristic (same seeds/budget)</td><td>{heur.passing_starts}/{heur.n_starts}</td></tr>}
              <tr><td className="lbl">Best start (seed) · termination</td><td>{res.best.seed} · {res.best.termination}</td></tr>
              <tr><td className="lbl">Thumb MCP / IP</td><td>{["thumb_mcp_flex", "thumb_ip_flex"].map((j) => { const e = res.best.extension[j]; return `${e.deg.toFixed(0)}°${e.extension ? " ext" : ""}${e.extension && e.near_lower_bound ? " (at bound)" : ""}`; }).join(" · ")}</td></tr>
              {Object.entries(res.best.violations ?? {}).filter(([, v]) => (v as number) > 0).map(([k, v]) => (
                <tr key={k}><td className="lbl">Violation · {CHECK_LABEL[k] ?? k}</td><td className="bad">{["surface_contact", "no_self_intersection", "thumb_palmar"].includes(k) ? `${((v as number) * 1000).toFixed(1)} mm` : `${fmtDeg(v as number, 1)}°`}</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="section">
        <div className="section-head"><h3>Active verdict · contact-v1 · {cond?.pinch_type ?? "pulp"}</h3>
          {liveV1 && <span className={`verdict ${liveV1.passes_provisional_checks ? "ok" : "bad"}`}>{liveV1.passes_provisional_checks ? "passes provisional checks" : "fails provisional checks"}</span>}</div>
        <p className="hint">Unified capsule + contact-patch geometry (opposition revision 7: pass/fail purely geometric) — the same geometry the solver uses and the patches drawn in 3D. Rigid capsules, no soft tissue; inferred, not measured.</p>
        {!liveV1 ? <div className="notice">Needs a complete single-hand pose (wrist off){cond?.pinch_type === "lateral" ? "; lateral pinch is defined for the index finger" : ""}.</div> : (
          <>
            <div className="chips">
              {Object.entries(liveV1.checks).map(([k, ok]) => <span key={k} className={`chip-check ${ok ? "pass" : "fail"}`}>{ok ? "✓" : "✕"} {CHECK_LABEL[k] ?? k}</span>)}
            </div>
            <table className="metric-table mono"><tbody>
              <tr><td className="lbl">Contact state · selected pair</td><td>{STATE_LABEL[liveV1.contact_state] ?? liveV1.contact_state} · {liveV1.selected_pair.thumb_patch} ↔ {liveV1.selected_pair.target_patch}</td></tr>
              <tr><td className="lbl">Permitted-bone gap (exact)</td><td>{fmtMm(liveV1.permitted_bone_gap_m, 2)} mm</td></tr>
              <tr><td className="lbl">Patch-to-patch gap</td><td>{liveV1.patch_gap_m === null ? "— (contact point off a patch)" : `${fmtMm(liveV1.patch_gap_m, 2)} mm (exact)`} · sampled ≈ {fmtMm(liveV1.patch_gap_sampled_m, 2)} mm (approx.)</td></tr>
              <tr><td className="lbl">Whole-capsule closest gap</td><td>{fmtMm(liveV1.whole_capsule_gap_m, 2)} mm</td></tr>
              <tr><td className="lbl">Normal compatibility (diagnostic, not a check; placeholder ≤ {fmtDeg(liveV1.normal_compatibility.placeholder_max_rad, 0)}°)</td><td>{liveV1.normal_compatibility.applicable ? `${fmtDeg(liveV1.normal_compatibility.error_rad, 1)}° · near-contact, nearest allowed-patch points ${fmtMm(liveV1.nearest_allowed_patch_distance_m, 1)} mm apart (potential compatibility)` : "not informative at exact on-patch contact (0° by construction)"}</td></tr>
              <tr><td className="lbl">Excessive penetration · invalid collision</td><td>{liveV1.geometric_feasibility.excessive_penetration ? "yes" : "no"} · {liveV1.geometric_feasibility.invalid_collision ? "yes" : "no"}</td></tr>
              <tr><td className="lbl">Joints near solver bounds (UI bounds, not ROM)</td><td>{liveV1.geometric_feasibility.joint_boundary_dependence.joints_within_margin.join(", ") || "none"}</td></tr>
              <tr><td className="lbl">Patch-centre offset (diagnostic, rev-5 metric)</td><td>{fmtDeg(liveV1.patch_alignment_rad, 0)}° (thumb {fmtDeg(liveV1.thumb_alignment_rad, 0)}° · target {fmtDeg(liveV1.target_alignment_rad, 0)}°)</td></tr>
              <tr><td className="lbl">Other collisions (max)</td><td>{fmtMm(liveV1.max_penetration_m, 1)} mm{liveV1.max_penetration_pair ? ` (${liveV1.max_penetration_pair})` : ""}</td></tr>
            </tbody></table>
          </>
        )}
      </section>

      <section className="section">
        <div className="section-head"><h3>Legacy sphere-v0 · current pose · thumb–{FINGER_LABEL[finger].toLowerCase()}</h3>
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
        <div className="section-head"><h3>Contact inspector</h3><span className="badge-diag">inferred</span></div>
        <p className="hint">Contact location from the capsule geometry model and configurable local patches (spec/contact_surfaces.json). Inferred, not measured; patch sizes are illustrative.</p>
        <div className="row-between">
          <div className="seg sm" role="group" aria-label="Contact pinch type">
            {["pulp", "tip", "lateral"].map((t) => <button key={t} className={contactType === t ? "on" : ""} disabled={t === "lateral" && finger !== "index"} onClick={() => setContactType(t)}>{t}</button>)}
          </div>
          <label className="check"><input type="checkbox" id="show-patches" checked={showPatches} onChange={(e) => setShowPatches(e.target.checked)} /> Patches</label>
        </div>
        {!contact ? <div className="notice">Contact needs a complete single-hand pose (wrist off){contactType === "lateral" ? "; lateral pinch is defined for the index finger" : ""}.</div> : (
          <>
            <div><span className={`verdict ${contact.contact_state === "allowed_contact" ? "ok" : "bad"}`}>{STATE_LABEL[contact.contact_state]}</span></div>
            <table className="metric-table mono"><tbody>
              <tr><td className="lbl">Nearest bones (thumb · target)</td><td>{["meta/prox", "prox/mid", "distal"][contact.nearest_bone_pair.thumb_link]} · {["proximal", "middle", "distal"][contact.nearest_bone_pair.target_link]} · {fmtMm(contact.nearest_bone_pair.gap_m, 1)} mm{contact.nearest_bone_pair.permitted ? "" : " (not permitted)"}</td></tr>
              {contact.permitted_pairs.map((p) => (
                <tr key={p.target_patch}><td className="lbl">{p.thumb_patch} ↔ {p.target_patch}</td>
                  <td>{fmtMm(p.capsule_gap_m, 1)} mm · thumb {p.thumb_contact_local.region} s {p.thumb_contact_local.s.toFixed(2)} φ {fmtDeg(p.thumb_contact_local.phi_rad, 0)}° {p.thumb_point_in_patch ? "✓" : "✕"} · target {p.target_contact_local.region} s {p.target_contact_local.s.toFixed(2)} φ {fmtDeg(p.target_contact_local.phi_rad, 0)}° {p.target_point_in_patch ? "✓" : "✕"}</td></tr>
              ))}
              <tr><td className="lbl">Other collisions</td><td>{contact.collisions_excluding_permitted.length ? contact.collisions_excluding_permitted.map((c) => `${c.pair} ${fmtMm(c.penetration_m, 1)} mm`).join(", ") : "none"}</td></tr>
              <tr><td className="lbl">Contact point (wrist-relative, diagnostic)</td><td>{contact.diagnostics.contact_point_wrist_relative_m.map((v) => fmtMm(v, 0)).join(", ")} mm</td></tr>
            </tbody></table>
          </>
        )}
      </section>

      <section className="section">
        <div className="section-head"><h3>Re-solved under contact-v1 · M4</h3><span className="muted small">feasible starts / {MIG.seeds?.length ?? 3}</span></div>
        <div className="table-wrap">
          <table className="table mono opp-table">
            <thead><tr><th>condition</th><th>var</th>{PINCH_FINGERS.map((f) => <th key={f}>{FINGER_LABEL[f]}</th>)}</tr></thead>
            <tbody>
              {Object.entries(MIG.resolved_contact_v1 ?? {}).flatMap(([c, vv]: [string, any]) => Object.entries(vv).map(([v, ff]: [string, any]) => (
                <tr key={`m-${c}-${v}`}><td>{c}</td><td>{v}</td>
                  {PINCH_FINGERS.map((f) => {
                    const r = ff[f];
                    if (!r) return <td key={f} className="opp-cell">—</td>;
                    return <td key={f} className={`opp-cell ${r.feasible_starts > 0 ? "pass" : "fail"}`} title={r.best.metrics.failed_checks.join(", ") || "all checks pass"}>
                      {r.feasible_starts}/{r.n_starts}<br /><span className="muted">{STATE_LABEL[r.best.metrics.contact_state] ?? r.best.metrics.contact_state}</span></td>;
                  })}
                </tr>
              )))}
            </tbody>
          </table>
        </div>
        <p className="hint">Historical sphere-v0 rows reproduced with {MIG.historical_reproduction_mismatches ?? "?"} mismatches. Report: docs/reports/m4-contact-migration.md. R0 synthetic.</p>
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
                    return (
                      <td key={f} className={`opp-cell ${r.passing_starts > 0 ? "pass" : "fail"} ${c.id === condition && v === variant && f === finger ? "sel" : ""}`}
                        onClick={() => { setCondition(c.id); setVariant(v); setFinger(f); onLoadSolution(c.id, v, f); }}
                        title={Object.entries(m.checks).filter(([, ok]) => !ok).map(([k]) => CHECK_LABEL[k] ?? k).join(", ") || "all checks pass"}>
                        {r.passing_starts}/{r.n_starts}<br /><span className="muted">{fmtDeg(m.normal_mismatch_rad, 0)}° · {fmtDeg(m.curl_rad, 0)}°</span>
                      </td>
                    );
                  })}
                </tr>
              )))}
            </tbody>
          </table>
        </div>
        <p className="hint">Cell: constrained starts passing all checks · best-start normal mismatch · curl. Reports: docs/reports/m3a-study.md, m3a-summary.md.{S.quick ? " QUICK RUN." : ""}</p>
      </section>
    </div>
  );
}
