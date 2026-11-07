import { Fragment } from "react";
import { SPEC, LANDMARK_NAMES, RingMount } from "../core/spec";
import type { FKResult } from "../core/kinematics";
import type { PoseFrame, Provenance } from "../core/schema";
import { fmtMm } from "../core/format";
import type { ViewOptions, TrajectoryMode } from "./Viewport";

interface Props {
  view: ViewOptions; setView: (v: ViewOptions) => void; fk: FKResult; onClearTrails: () => void;
  ringMount: RingMount | null; setRingMount: (r: RingMount | null) => void;
  frame?: PoseFrame; provenance?: Provenance; predProvenance?: Provenance;
}

const TOGGLES: [keyof ViewOptions, string][] = [
  ["showIndices", "Landmark indices"], ["showNames", "Anatomical labels"], ["showWorldAxes", "World axes"],
  ["showGrid", "Ground grid (1 cm)"], ["showPalmFrame", "Palm frame"], ["showRingFrame", "Ring frame"], ["showJointFrames", "Joint frames"],
];

function Mat({ R }: { R: number[][] }) {
  return <div className="mat mono">{R.map((r, i) => <div key={i}>{r.map((v) => (v >= 0 ? " " : "") + v.toFixed(3)).join("  ")}</div>)}</div>;
}

const CHAINS = ["thumb", "index", "middle", "ring", "pinky"];
const SEGMENTS = ["proximal", "middle", "distal"];

export function InspectPanel({ view, setView, fk, onClearTrails, frame, provenance, predProvenance, ringMount, setRingMount }: Props) {
  const palm = fk.frames["palm"], ring = fk.frames["R"];
  const reflected = fk.handedness === "left";
  return (
    <div className="panel-inner">
      <section className="section">
        <div className="section-head"><h3>Overlays</h3></div>
        <div className="toggle-grid">
          {TOGGLES.map(([k, label]) => (
            <label className="check" key={k}>
              <input type="checkbox" id={`opt-${k}`} checked={view[k] as boolean} onChange={(e) => setView({ ...view, [k]: e.target.checked })} /> {label}
            </label>
          ))}
        </div>
        <div className="row-between">
          <div className="seg sm" role="group" aria-label="Trajectories">
            {(["off", "tips", "all"] as TrajectoryMode[]).map((t) => (
              <button key={t} className={view.trajectory === t ? "on" : ""} onClick={() => setView({ ...view, trajectory: t })}>
                {t === "off" ? "No trails" : t === "tips" ? "Fingertip trails" : "All joints"}
              </button>
            ))}
          </div>
          <button className="btn ghost sm" onClick={onClearTrails}>Clear</button>
        </div>
      </section>

      <section className="section">
        <div className="section-head"><h3>Coordinate conventions</h3></div>
        <ul className="conv small">
          <li><b className="ax-x">+X</b> radial: toward that hand's thumb (both hands)</li>
          <li><b className="ax-y">+Y</b> distal, wrist → middle MCP</li>
          <li><b className="ax-z">+Z</b> palmar; positive flexion rotates toward +Z</li>
          <li>Origin at landmark 0 (WRIST). Units m, rad, ns.</li>
          <li>Finger abduction &gt; 0 moves away from the middle finger (middle finger: radial).</li>
          <li>Thumb flexion &gt; 0 sweeps across the palm (ulnar); CMC abduction &gt; 0 lifts it palmar. <span className="muted">Proposed axes.</span></li>
          <li>Wrist: R = Rz(−dev)·Rx(flex). <span className="muted">Proposed, not yet approved.</span></li>
          <li>Left hand = explicit reflection of the right hand (det −1), not a rotation.</li>
        </ul>
      </section>

      <section className="section">
        <div className="section-head"><h3>Frames</h3></div>
        {palm ? <><div className="small muted">Palm axes (columns: radial, distal, palmar) in world · {reflected ? "left-handed basis, det −1 (reflected)" : "right-handed basis, det +1"}</div><Mat R={palm.R} /></> : <div className="notice">Palm frame unavailable (wrist joint missing).</div>}
        <div className="ring-head">
          <span className="small">Ring frame R</span>
          <span className="kind-badge kind-undecided">undecided</span>
        </div>
        <p className="hint">The ring's wearing finger, physical origin and attachment transform are not decided. You can place a hypothetical mount for visualisation only.</p>
        <div className="ring-controls">
          <select id="ring-chain" className="select" aria-label="Hypothetical ring finger" value={ringMount?.chain ?? ""}
            onChange={(e) => setRingMount(e.target.value ? { chain: e.target.value, link: ringMount?.link ?? 0, offset_fraction: ringMount?.offset_fraction ?? 0.5 } : null)}>
            <option value="">No ring</option>
            {CHAINS.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select id="ring-link" className="select" aria-label="Segment" disabled={!ringMount} value={ringMount?.link ?? 0}
            onChange={(e) => ringMount && setRingMount({ ...ringMount, link: parseInt(e.target.value, 10) })}>
            {SEGMENTS.map((sname, i) => <option key={sname} value={i}>{sname} segment</option>)}
          </select>
          <input id="ring-offset" type="range" min={0} max={1} step={0.05} disabled={!ringMount} aria-label="Position along segment"
            value={ringMount?.offset_fraction ?? 0.5} onChange={(e) => ringMount && setRingMount({ ...ringMount, offset_fraction: parseFloat(e.target.value) })} />
        </div>
        {ringMount && (ring ? (
          <>
            <div className="mono small">hypothetical · p = [{ring.p.map((v) => fmtMm(v, 2)).join(", ")}] mm</div>
            <Mat R={ring.R} />
          </>
        ) : <div className="notice">Ring frame unavailable: joint data for the {ringMount.chain} segment is missing.</div>)}
      </section>

      <section className="section">
        <div className="section-head"><h3>Landmarks</h3><span className="muted small">mm, world</span></div>
        <div className="table-wrap">
          <table className="table mono">
            <thead><tr><th>#</th><th>name</th><th>x</th><th>y</th><th>z</th><th>valid</th></tr></thead>
            <tbody>
              {fk.landmarks.map((p, i) => (
                <tr key={i} className={p ? "" : "row-missing"}>
                  <td>{i}</td><td>{LANDMARK_NAMES[i]}</td>
                  <td>{p ? fmtMm(p[0]) : "—"}</td><td>{p ? fmtMm(p[1]) : "—"}</td><td>{p ? fmtMm(p[2]) : "—"}</td>
                  <td>{p ? "yes" : <span className="st st-unavailable">no</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="section">
        <div className="section-head"><h3>Provenance & validity</h3></div>
        {provenance ? (
          <dl className="kv mono small">
            <dt>reference</dt><dd>{provenance.kind} · {provenance.source || "unspecified source"}</dd>
            {predProvenance && <><dt>prediction</dt><dd>{predProvenance.kind} · {predProvenance.sensing_modality || "modality unspecified"}</dd></>}
            <dt>tracking</dt><dd>{frame?.tracking_valid === false ? "invalid" : "valid"}</dd>
            <dt>unavailable</dt><dd>{fk.landmarks.filter((p) => !p).length} of 21 landmarks</dd>
          </dl>
        ) : <p className="small muted">Interactive pose: angles set by hand in this session, not measured.</p>}
      </section>

      <section className="section">
        <div className="section-head"><h3>Model</h3></div>
        <dl className="kv mono small">
          <dt>id</dt><dd>{SPEC.model_id}</dd><dt>version</dt><dd>{SPEC.model_version}</dd>
          {Object.entries(SPEC.geometry_source).map(([k, v]) => <Fragment key={k}><dt>{k.replace(/_/g, " ")}</dt><dd>{v}</dd></Fragment>)}
        </dl>
        <p className="small muted">{SPEC.status}.</p>
      </section>
    </div>
  );
}
