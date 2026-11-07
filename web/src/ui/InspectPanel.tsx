import { SPEC, LANDMARK_NAMES } from "../core/spec";
import type { FKResult } from "../core/kinematics";
import type { PoseFrame, Provenance } from "../core/schema";
import { fmtMm } from "../core/format";
import type { ViewOptions, TrajectoryMode } from "./Viewport";

interface Props {
  view: ViewOptions; setView: (v: ViewOptions) => void; fk: FKResult; onClearTrails: () => void;
  frame?: PoseFrame; provenance?: Provenance; predProvenance?: Provenance;
}

const TOGGLES: [keyof ViewOptions, string][] = [
  ["showIndices", "Landmark indices"], ["showNames", "Anatomical labels"], ["showWorldAxes", "World axes"],
  ["showGrid", "Ground grid (1 cm)"], ["showPalmFrame", "Palm frame"], ["showRingFrame", "Ring frame"], ["showJointFrames", "Joint frames"],
];

function Mat({ R }: { R: number[][] }) {
  return <div className="mat mono">{R.map((r, i) => <div key={i}>{r.map((v) => (v >= 0 ? " " : "") + v.toFixed(3)).join("  ")}</div>)}</div>;
}

export function InspectPanel({ view, setView, fk, onClearTrails, frame, provenance, predProvenance }: Props) {
  const palm = fk.frames["palm"], ring = fk.frames["ring"];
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
          <li><b className="ax-x">+X</b> radial for a right hand, ulnar for a left hand (left = X-mirror of right)</li>
          <li><b className="ax-y">+Y</b> distal, wrist → middle MCP</li>
          <li><b className="ax-z">+Z</b> palmar; positive flexion rotates toward +Z</li>
          <li>Origin at landmark 0 (WRIST). Units m, rad, ns.</li>
          <li>Abduction &gt; 0 moves a finger away from the middle finger (middle finger: radial).</li>
        </ul>
      </section>

      <section className="section">
        <div className="section-head"><h3>Frames</h3></div>
        {palm ? <><div className="small muted">Palm rotation R (world ← palm)</div><Mat R={palm.R} /></> : <div className="notice">Palm frame unavailable (wrist joint missing).</div>}
        {ring ? (
          <>
            <div className="small muted">Ring frame on {SPEC.ring_mount.chain} proximal phalanx, {Math.round(SPEC.ring_mount.offset_fraction * 100)}% along</div>
            <div className="mono small">p = [{ring.p.map((v) => fmtMm(v, 2)).join(", ")}] mm</div>
            <Mat R={ring.R} />
          </>
        ) : <div className="notice">Ring frame unavailable: {SPEC.ring_mount.chain} MCP joint data missing.</div>}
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
        </dl>
        <p className="small muted">{SPEC.status}.</p>
      </section>
    </div>
  );
}
