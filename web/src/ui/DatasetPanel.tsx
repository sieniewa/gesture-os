import { useEffect, useRef } from "react";
import { FINGER_JOINTS, JOINT_NAMES, TIPS, LANDMARK_NAMES } from "../core/spec";
import type { Loaded } from "../core/schema";
import { statusOf } from "../core/schema";
import type { FrameMetrics, SequenceEvaluation } from "../core/metrics";
import { fmtDeg, fmtMm, fmtMmV, fmtRad, fmtS } from "../core/format";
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
    const vals = evaluation.per_frame.map((f) => (f.v1_excluded || f.v1_mpjpe_root_relative_mm == null ? null : f.v1_mpjpe_root_relative_mm / 1000));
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

          {d.prediction && p.evaluation && (() => {
            const v1 = p.evaluation.v1, lg = p.evaluation.aggregate, c = v1.counts;
            const pct = (x: number | null) => (x === null ? "—" : `${(x * 100).toFixed(1)}%`);
            return (
            <section className="section">
              <div className="section-head"><h3>Evaluation</h3><span className="muted small">wrist-relative, no rotation fit</span></div>
              <div className="metric-caption">Current frame</div>
              {p.current === "excluded" ? <div className="notice">Frame excluded: tracking marked invalid.</div> : p.current && (
                <div className="metrics">
                  <Metric label="MPJPE 1–20" value={fmtMmV(p.current.v1.mpjpe_root_relative_mm, 2)} unit="mm" n={`n=${p.current.v1.n_pairs}`} />
                  <Metric label="Fingertip" value={fmtMm(p.current.fingertip_error_m, 2)} unit="mm" n={`n=${p.current.n_fingertips}`} />
                  <Metric label="Joint MAE" value={ang(p.current.joint_mae_rad)} unit={angU} n={`n=${p.current.n_joints}`} />
                </div>
              )}

              <div className="metric-group-title"><span className="metric-caption">Session · GOS-Bench-1 v1</span><span className="badge-approved" title={v1.status}>approved</span></div>
              <div className="metrics">
                <Metric label="MPJPE root-rel." value={fmtMmV(v1.mpjpe_root_relative_mm, 2)} unit="mm" n={`${c.frames_scored} frames`} />
                <Metric label="Fingertip" value={fmtMmV(v1.fingertip_error_mm, 2)} unit="mm" />
                <Metric label="Joint MAE" value={ang(v1.joint_mae_rad)} unit={angU} n={`n=${c.joint_pairs}`} />
              </div>
              <table className="metric-table mono">
                <tbody>
                  <tr><td className="lbl">MPJPE pooled · median · P95</td><td>{fmtMmV(v1.mpjpe_root_relative_pooled_mm, 2)} · {fmtMmV(v1.mpjpe_root_relative_median_mm, 2)} · {fmtMmV(v1.mpjpe_root_relative_p95_mm, 2)} mm</td></tr>
                  <tr><td className="lbl">Coverage landmarks · joints</td><td>{pct(v1.coverage_landmarks)} · {pct(v1.coverage_joints)}</td></tr>
                  <tr><td className="lbl">PCK@5/10/20/25 mm (cond.)</td><td>{["5", "10", "20", "25"].map((t) => pct(v1.pck_conditional[t])).join(" ")}</td></tr>
                  <tr><td className="lbl">PCK@5/10/20/25 mm (end-to-end)</td><td>{["5", "10", "20", "25"].map((t) => pct(v1.pck_end_to_end[t])).join(" ")}</td></tr>
                  <tr><td className="lbl">PCK-AUC 0–50 mm cond. · e2e</td><td>{v1.pck_auc_conditional?.toFixed(3) ?? "—"} · {v1.pck_auc_end_to_end?.toFixed(3) ?? "—"}</td></tr>
                  <tr><td className="lbl">Fingertip T · I · M · R · L</td><td>{["thumb", "index", "middle", "ring", "pinky"].map((n) => fmtMmV(v1.fingertip_error_per_finger_mm[n], 1)).join(" · ")} mm</td></tr>
                  <tr><td className="lbl">Thumb opposition I · M · R · L</td><td>{["index", "middle", "ring", "pinky"].map((n) => fmtMmV(v1.thumb_opposition_err_mm[n], 1)).join(" · ")} mm</td></tr>
                  <tr><td className="lbl">Rigid-aligned MPJPE <span className="badge-diag">diagnostic</span></td><td>{fmtMmV(v1.mpjpe_rigid_aligned_mm, 2)} mm</td></tr>
                  <tr><td className="lbl">PA-MPJPE similarity <span className="badge-diag">diagnostic</span></td><td>{fmtMmV(v1.pa_mpjpe_similarity_mm, 2)} mm</td></tr>
                  <tr><td className="lbl">Bone-length std (max)</td><td>{fmtMmV(v1.bone_length_std_max_mm, 3)} mm</td></tr>
                  <tr><td className="lbl">Frames ref-valid · scored</td><td>{c.frames_ref_valid} · {c.frames_scored} of {c.frames}</td></tr>
                </tbody>
              </table>

              <div className="metric-group-title"><span className="metric-caption">Legacy pooled (21 landmarks)</span><span className="badge-legacy">{p.evaluation.metric_versions.legacy}</span></div>
              <table className="metric-table mono">
                <tbody>
                  <tr><td className="lbl">MPJPE · fingertip</td><td>{fmtMm(lg.mpjpe_m, 2)} · {fmtMm(lg.fingertip_error_m, 2)} mm</td></tr>
                  <tr><td className="lbl">Joint MAE</td><td>{ang(lg.joint_mae_rad)} {angU}</td></tr>
                  <tr><td className="lbl">Frames excluded</td><td>{lg.frames_excluded} of {lg.frames}</td></tr>
                </tbody>
              </table>
              <div className="metric-caption">MPJPE 1–20 per frame</div>
              <Sparkline evaluation={p.evaluation} frame={p.frame} onSeek={p.setFrame} />
              <p className="hint">Not implemented: jitter, latency, finger identification, cross-session degradation, uncertainty calibration.</p>
            </section>
            );
          })()}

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
