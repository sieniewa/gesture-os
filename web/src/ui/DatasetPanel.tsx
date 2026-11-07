import { useEffect, useRef } from "react";
import { FINGER_JOINTS, JOINT_NAMES, TIPS, LANDMARK_NAMES } from "../core/spec";
import type { Loaded } from "../core/schema";
import { statusOf } from "../core/schema";
import type { FrameMetrics, SequenceEvaluation } from "../core/metrics";
import { fmtDeg, fmtMm, fmtRad, fmtS } from "../core/format";
import type { Units } from "./App";

interface Props {
  dataset: Loaded | null; name: string; error: string | null; onFile: (f: File) => void; onSample: () => void; onClose: () => void;
  frame: number; setFrame: (f: number) => void; playing: boolean; setPlaying: (b: boolean) => void; speed: number; setSpeed: (s: number) => void;
  showRef: boolean; setShowRef: (b: boolean) => void; showPred: boolean; setShowPred: (b: boolean) => void;
  evaluation: SequenceEvaluation | null; current: FrameMetrics | "excluded" | null; units: Units;
}

function Sparkline({ evaluation, frame, onSeek }: { evaluation: SequenceEvaluation; frame: number; onSeek: (f: number) => void }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current!;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = c.clientWidth, h = c.clientHeight;
    c.width = w * dpr; c.height = h * dpr;
    const g = c.getContext("2d")!;
    g.scale(dpr, dpr);
    g.clearRect(0, 0, w, h);
    const vals = evaluation.per_frame.map((f) => (f.excluded ? null : f.mpjpe_m));
    const max = Math.max(1e-6, ...vals.filter((v): v is number => v !== null));
    const n = vals.length;
    const x = (i: number) => (n <= 1 ? 0 : (i / (n - 1)) * (w - 2) + 1);
    const y = (v: number) => h - 14 - (v / max) * (h - 22);
    g.strokeStyle = "#262b33"; g.lineWidth = 1;
    g.beginPath(); g.moveTo(0, y(0) + 0.5); g.lineTo(w, y(0) + 0.5); g.stroke();
    g.fillStyle = "rgba(227,166,75,0.12)"; g.strokeStyle = "#e3a64b"; g.lineWidth = 1.25;
    let open = false;
    g.beginPath();
    vals.forEach((v, i) => {
      if (v === null) { open = false; return; }
      if (!open) { g.moveTo(x(i), y(v)); open = true; } else g.lineTo(x(i), y(v));
    });
    g.stroke();
    g.fillStyle = "#5b6470";
    vals.forEach((v, i) => { if (v === null) g.fillRect(x(i) - 0.5, h - 12, 1, 4); });
    g.strokeStyle = "#dfe3e8"; g.lineWidth = 1;
    g.beginPath(); g.moveTo(x(frame) + 0.5, 2); g.lineTo(x(frame) + 0.5, h - 12); g.stroke();
    g.fillStyle = "#8a929c"; g.font = "10px 'IBM Plex Mono', ui-monospace, monospace";
    g.fillText(`${(max * 1000).toFixed(1)} mm`, 2, 10);
  }, [evaluation, frame]);
  return (
    <canvas ref={ref} className="spark" aria-label="MPJPE per frame; grey ticks mark excluded frames"
      onClick={(e) => {
        const r = (e.target as HTMLCanvasElement).getBoundingClientRect();
        onSeek(Math.round(((e.clientX - r.left) / r.width) * (evaluation.per_frame.length - 1)));
      }} />
  );
}

function Metric({ label, value, unit, n }: { label: string; value: string; unit: string; n?: string }) {
  return (
    <div className="metric">
      <div className="metric-label">{label}</div>
      <div className="metric-value mono">{value}<span className="unit">{unit}</span></div>
      {n && <div className="metric-n mono">{n}</div>}
    </div>
  );
}

export function DatasetPanel(p: Props) {
  const fileInput = useRef<HTMLInputElement>(null);
  const d = p.dataset;
  const frames = d?.reference.frames ?? [];
  const ang = (r: number | null) => (p.units === "deg" ? fmtDeg(r, 2) : fmtRad(r, 4));
  const angU = p.units === "deg" ? "°" : "rad";

  return (
    <div className="panel-inner">
      <section className="section">
        <div className="row-gap wrap">
          <button className="btn" onClick={() => fileInput.current?.click()}>Load pose JSON…</button>
          <button className="btn ghost" onClick={p.onSample}>Load synthetic sample</button>
          {d && <button className="btn ghost" onClick={p.onClose}>Close</button>}
          <input ref={fileInput} id="file-input" type="file" accept=".json,application/json" hidden
            onChange={(e) => { const f = e.target.files?.[0]; if (f) p.onFile(f); e.target.value = ""; }} />
        </div>
        {p.error && <div className="error" role="alert">{p.error}</div>}
        {!d && (
          <p className="hint">
            Accepts <code>gesture-os/pose-sequence@1</code> and <code>gesture-os/pose-comparison@1</code> files
            (units m / rad / ns). Joint values of <code>null</code> are shown as unavailable and never filled in.
          </p>
        )}
      </section>

      {d && (
        <>
          <section className="section">
            <div className="section-head"><h2>{d.label || p.name}</h2></div>
            <ProvenanceCard title="Reference" prov={d.reference.provenance} />
            {d.prediction && <ProvenanceCard title="Prediction" prov={d.prediction.provenance} />}
            {(d.reference.provenance.kind === "synthetic" || d.prediction?.provenance.kind === "synthetic") && (
              <div className="notice warn">Synthetic data. Errors shown here are artificial and say nothing about any sensor's accuracy.</div>
            )}
            <dl className="kv mono">
              <dt>file</dt><dd>{p.name}</dd>
              <dt>frames</dt><dd>{frames.length}</dd>
              <dt>duration</dt><dd>{fmtS(frames[frames.length - 1].t_ns - frames[0].t_ns)} s</dd>
              <dt>handedness</dt><dd>{d.reference.handedness}</dd>
              <dt>wrist DOFs</dt><dd>{d.reference.wrist_enabled ? "modelled" : "not modelled"}</dd>
            </dl>
          </section>

          <section className="section">
            <div className="transport">
              <button className="btn icon" aria-label="First frame" onClick={() => p.setFrame(0)}>⏮</button>
              <button className="btn icon" aria-label="Previous frame" onClick={() => p.setFrame(Math.max(0, p.frame - 1))}>◀</button>
              <button className="btn icon primary" aria-label={p.playing ? "Pause" : "Play"} onClick={() => p.setPlaying(!p.playing)}>{p.playing ? "❚❚" : "▶"}</button>
              <button className="btn icon" aria-label="Next frame" onClick={() => p.setFrame(Math.min(frames.length - 1, p.frame + 1))}>▶</button>
              <button className="btn icon" aria-label="Last frame" onClick={() => p.setFrame(frames.length - 1)}>⏭</button>
              <select id="speed" className="select mono" value={p.speed} onChange={(e) => p.setSpeed(parseFloat(e.target.value))} aria-label="Playback speed">
                {[0.1, 0.25, 0.5, 1, 2, 4].map((s) => <option key={s} value={s}>{s}×</option>)}
              </select>
            </div>
            <input id="scrub" type="range" className="scrub" min={0} max={frames.length - 1} step={1} value={p.frame}
              onChange={(e) => p.setFrame(parseInt(e.target.value, 10))} aria-label="Frame" />
            <div className="row-between mono small">
              <span>frame {p.frame + 1} / {frames.length}</span>
              <span>t = {fmtS(frames[p.frame].t_ns)} s</span>
              <span className={frames[p.frame].tracking_valid === false || d.prediction?.frames[p.frame].tracking_valid === false ? "bad" : "ok"}>
                {frames[p.frame].tracking_valid === false || d.prediction?.frames[p.frame].tracking_valid === false ? "tracking invalid" : "tracking valid"}
              </span>
            </div>
            <div className="row-gap">
              <label className="check"><input type="checkbox" id="show-ref" checked={p.showRef} onChange={(e) => p.setShowRef(e.target.checked)} /> Reference</label>
              {d.prediction && <label className="check"><input type="checkbox" id="show-pred" checked={p.showPred} onChange={(e) => p.setShowPred(e.target.checked)} /> Prediction</label>}
            </div>
          </section>

          {d.prediction && p.evaluation && (
            <section className="section">
              <div className="section-head"><h3>Evaluation</h3><span className="muted small">wrist-relative, no rotation alignment</span></div>
              <div className="metric-caption">Current frame</div>
              {p.current === "excluded" ? <div className="notice">Frame excluded: tracking marked invalid.</div> : p.current && (
                <div className="metrics">
                  <Metric label="Joint MAE" value={ang(p.current.joint_mae_rad)} unit={angU} n={`n=${p.current.n_joints}`} />
                  <Metric label="MPJPE" value={fmtMm(p.current.mpjpe_m, 2)} unit="mm" n={`n=${p.current.n_landmarks}`} />
                  <Metric label="Fingertip" value={fmtMm(p.current.fingertip_error_m, 2)} unit="mm" n={`n=${p.current.n_fingertips}`} />
                </div>
              )}
              <div className="metric-caption">Whole sequence (pooled)</div>
              <div className="metrics">
                <Metric label="Joint MAE" value={ang(p.evaluation.aggregate.joint_mae_rad)} unit={angU} n={`n=${p.evaluation.aggregate.n_joint_samples}`} />
                <Metric label="MPJPE" value={fmtMm(p.evaluation.aggregate.mpjpe_m, 2)} unit="mm" n={`n=${p.evaluation.aggregate.n_landmark_samples}`} />
                <Metric label="Fingertip" value={fmtMm(p.evaluation.aggregate.fingertip_error_m, 2)} unit="mm" n={`n=${p.evaluation.aggregate.n_fingertip_samples}`} />
              </div>
              <div className="small muted">{p.evaluation.aggregate.frames_excluded} of {p.evaluation.aggregate.frames} frames excluded (tracking invalid)</div>
              <div className="metric-caption">MPJPE per frame</div>
              <Sparkline evaluation={p.evaluation} frame={p.frame} onSeek={p.setFrame} />
            </section>
          )}

          <section className="section">
            <div className="section-head"><h3>Joints at this frame</h3></div>
            <div className="table-wrap">
              <table className="table mono">
                <thead><tr><th>joint</th><th>ref</th>{d.prediction && <><th>pred</th><th>|Δ|</th><th>σ</th></>}<th>status</th></tr></thead>
                <tbody>
                  {(d.reference.wrist_enabled ? JOINT_NAMES : FINGER_JOINTS).map((j) => {
                    const rf = frames[p.frame], pf = d.prediction?.frames[p.frame];
                    const a = rf.joints[j] ?? null, b = pf ? pf.joints[j] ?? null : null;
                    const st = pf ? statusOf(pf, j) : statusOf(rf, j);
                    const rst = statusOf(rf, j);
                    return (
                      <tr key={j} className={st === "unavailable" || rst === "unavailable" ? "row-missing" : st === "ambiguous" ? "row-amb" : ""}>
                        <td>{j}</td><td>{ang(a)}</td>
                        {d.prediction && <><td>{ang(b)}</td><td>{a === null || b === null ? "—" : ang(Math.abs(a - b))}</td>
                          <td>{pf?.uncertainty?.[j] !== undefined ? ang(pf.uncertainty[j]) : "—"}</td></>}
                        <td><span className={`st st-${rst === "unavailable" ? rst : st}`}>{rst === "unavailable" ? "ref n/a" : st}</span></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {d.prediction && p.current && p.current !== "excluded" && (
              <div className="tips mono small">
                {TIPS.map((t) => (
                  <span key={t}>{LANDMARK_NAMES[t].replace("_TIP", "").toLowerCase()} {fmtMm(p.current !== "excluded" && p.current ? p.current.per_landmark_err_m[t] : null, 1)} mm</span>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

function ProvenanceCard({ title, prov }: { title: string; prov: Loaded["reference"]["provenance"] }) {
  return (
    <div className="prov">
      <div className="prov-head"><span className="prov-title">{title}</span><span className={`kind-badge kind-${prov.kind}`}>{prov.kind}</span></div>
      <dl className="kv mono small">
        {prov.source && <><dt>source</dt><dd>{prov.source}</dd></>}
        <dt>modality</dt><dd>{prov.sensing_modality || "unspecified"}</dd>
        {prov.generator && <><dt>generator</dt><dd>{prov.generator}</dd></>}
      </dl>
      {prov.notes && <p className="small muted">{prov.notes}</p>}
    </div>
  );
}
