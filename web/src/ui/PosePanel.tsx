import { SPEC, HandSpec, visBounds } from "../core/spec";
import type { JointValues } from "../core/kinematics";
import type { JointStatus } from "../core/schema";
import { RAD2DEG, jointLabel } from "../core/format";
import type { HandMode, Units } from "./App";

const GROUPS: { id: string; title: string }[] = [
  { id: "thumb", title: "Thumb" }, { id: "index", title: "Index" }, { id: "middle", title: "Middle" },
  { id: "ring", title: "Ring" }, { id: "pinky", title: "Pinky" },
];
const PRESETS = ["open", "fist", "point", "pinch", "spread"];

interface Props {
  q: JointValues; driven: boolean; units: Units; setUnits: (u: Units) => void; setJoint: (n: string, v: number) => void;
  applyPreset: (p: string) => void; handMode: HandMode; setHandMode: (h: HandMode) => void;
  wristEnabled: boolean; setWristEnabled: (b: boolean) => void; onReset: () => void; onNeutral: () => void;
  status?: Record<string, JointStatus>; onCopyFrame: () => void; onCloseDataset: () => void; spec?: HandSpec;
}

function JointRow({ name, value, units, disabled, onChange, status, bounds, legacyId, experimental }: {
  name: string; value: number | null | undefined; units: Units; disabled: boolean; onChange: (v: number) => void; status?: JointStatus;
  bounds: [number, number]; legacyId: string; experimental?: boolean;
}) {
  const [lo, hi] = bounds;
  const f = units === "deg" ? RAD2DEG : 1;
  const missing = value === null || value === undefined || Number.isNaN(value);
  const st: JointStatus = missing ? "unavailable" : status ?? "measured";
  const step = units === "deg" ? 0.5 : 0.005;
  return (
    <div className={`joint-row ${missing ? "is-missing" : ""}`}>
      <label htmlFor={`j-${name}`} className={`joint-name ${experimental ? "exp" : ""}`} title={`${legacyId} · ${name}${experimental ? " · EXPERIMENTAL" : ""}`}><span className="qid mono">{legacyId}</span>{jointLabel(name)}</label>
      <input
        id={`j-${name}`} type="range" min={lo * f} max={hi * f} step={step} disabled={disabled || missing}
        value={missing ? (lo * f + hi * f) / 2 : (value as number) * f}
        onChange={(e) => onChange(parseFloat(e.target.value) / f)}
      />
      {missing ? (
        <span className="joint-val missing" title="No value in data — not substituted">n/a</span>
      ) : (
        <input
          className="joint-val mono" type="number" step={step} disabled={disabled} aria-label={`${name} value`}
          value={Number(((value as number) * f).toFixed(units === "deg" ? 1 : 3))}
          onChange={(e) => { const v = parseFloat(e.target.value); if (!Number.isNaN(v)) onChange(Math.min(Math.max(v / f, lo), hi)); }}
        />
      )}
      {disabled && st !== "measured" && <span className={`status-dot st-${st}`} title={st} />}
    </div>
  );
}

export function PosePanel(p: Props) {
  const spec = p.spec ?? SPEC;
  const vb = visBounds(spec);
  return (
    <div className="panel-inner">
      <section className="section">
        <div className="section-head"><h2>Hand</h2></div>
        <div className="seg" role="group" aria-label="Handedness">
          {(["right", "left", "both"] as HandMode[]).map((h) => (
            <button key={h} className={p.handMode === h ? "on" : ""} disabled={p.driven} onClick={() => p.setHandMode(h)}>
              {h === "both" ? "Both" : h === "right" ? "Right" : "Left"}
            </button>
          ))}
        </div>
        <div className="preset-grid">
          {spec.variant && <div className="variant-chip" title={spec.variant.status}>Experimental variant {spec.variant.variant_id}: {spec.variant.label}</div>}
          {PRESETS.map((n) => (
            <button key={n} className="btn" disabled={p.driven} onClick={() => p.applyPreset(n)}>{n[0].toUpperCase() + n.slice(1)}</button>
          ))}
          <button className="btn" disabled={p.driven} onClick={p.onNeutral} title="All joint angles = 0 rad (model zero pose)">Neutral</button>
        </div>
        <div className="row-between">
          <button className="btn ghost sm" onClick={p.onReset} disabled={p.driven} title="Restore pose, hand, wrist, view and overlays">Reset lab</button>
          <div className="seg sm" role="group" aria-label="Angle units">
            {(["deg", "rad"] as Units[]).map((u) => <button key={u} className={p.units === u ? "on" : ""} onClick={() => p.setUnits(u)}>{u === "deg" ? "°" : "rad"}</button>)}
          </div>
        </div>
        {p.driven && (
          <div className="notice">
            Pose is driven by the loaded dataset (reference stream).
            <div className="row-gap">
              <button className="btn sm" onClick={p.onCopyFrame}>Edit this frame</button>
              <button className="btn ghost sm" onClick={p.onCloseDataset}>Close dataset</button>
            </div>
          </div>
        )}
      </section>

      <p className="hint bounds-note">Slider ranges are legacy visualization bounds, not anatomical range of motion (undecided).
        Finger "MCP abd ±" is the legacy signed rotation: positive = toward the little finger for every finger.</p>
      {GROUPS.map((g) => (
        <section className="section" key={g.id}>
          <div className="section-head"><h3>{g.title}</h3></div>
          {spec.joints.filter((j) => j.group === g.id).map((j) => (
            <JointRow key={j.name} name={j.name} value={p.q[j.name]} units={p.units} disabled={p.driven}
              onChange={(v) => p.setJoint(j.name, v)} status={p.status?.[j.name]}
              bounds={vb[j.name]} legacyId={j.legacy_id} experimental={j.experimental} />
          ))}
        </section>
      ))}

      <section className="section">
        <div className="section-head">
          <h3>Wrist <span className="muted">(optional DOFs)</span></h3>
          <label className="switch">
            <input type="checkbox" id="wrist-enabled" checked={p.wristEnabled} disabled={p.driven} onChange={(e) => p.setWristEnabled(e.target.checked)} />
            <span>{p.wristEnabled ? "on" : "off"}</span>
          </label>
        </div>
        {p.wristEnabled ? spec.joints.filter((j) => j.group === "wrist").map((j) => (
          <JointRow key={j.name} name={j.name} value={p.q[j.name] ?? 0} units={p.units} disabled={p.driven}
            onChange={(v) => p.setJoint(j.name, v)} status={p.status?.[j.name]} bounds={vb[j.name]} legacyId={j.legacy_id} />
        )) : <p className="hint">Off: palm frame = forearm frame. Wrist joints are not modelled.</p>}
      </section>
    </div>
  );
}
