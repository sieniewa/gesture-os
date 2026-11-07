import { useMemo, useRef, useState } from "react";
import type { FKResult, Handedness, JointValues } from "../core/kinematics";
import type { Loaded } from "../core/schema";
import type { SequenceEvaluation } from "../core/metrics";
import { landmarksExport, poseToSequence } from "../core/export";
import { SPEC } from "../core/spec";

type What = "pose" | "landmarks" | "evaluation" | "dataset";
interface Props { q: JointValues; handedness: Handedness; wristEnabled: boolean; fk: FKResult; dataset: Loaded | null; evaluation: SequenceEvaluation | null }

export function ExportPanel({ q, handedness, wristEnabled, fk, dataset, evaluation }: Props) {
  const [what, setWhat] = useState<What>("pose");
  const [msg, setMsg] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);

  const content = useMemo(() => {
    if (what === "pose") return poseToSequence(q, handedness, wristEnabled);
    if (what === "landmarks") return landmarksExport(fk);
    if (what === "evaluation") return evaluation ? {
      schema: "gesture-os/evaluation@1", model: { id: SPEC.model_id, version: SPEC.model_version },
      metric_definitions: {
        legacy: "gos-handlab-legacy-v0: pooled over all valid (frame, entry) pairs, 21 landmarks incl. wrist, wrist-relative, tracking-invalid frames excluded",
        v1: "gos-bench-1-v1 (approved M1 review): mpjpe_root_relative_mm = landmarks 1-20 wrist-relative, no rotation/scale fit, frame mean -> session mean; *_mm fields in millimetres; missing predictions reduce coverage and end-to-end PCK, never scored as zero error; mpjpe_rigid_aligned_mm (no scale) and pa_mpjpe_similarity_mm (with scale) are diagnostics only",
        definitions_source: "python/gesture_os/metrics.py",
      },
      ...evaluation,
    } : null;
    return dataset ? (dataset.prediction ? { schema: "gesture-os/pose-comparison@1", units: dataset.reference.units, label: dataset.label, reference: dataset.reference, prediction: dataset.prediction } : dataset.reference) : null;
  }, [what, q, handedness, wristEnabled, fk, dataset, evaluation]);
  const text = content ? JSON.stringify(content, null, 1) : "";
  const filename = { pose: "handlab_pose.json", landmarks: "handlab_landmarks.json", evaluation: "handlab_evaluation.json", dataset: "handlab_dataset.json" }[what];

  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setMsg("Copied to clipboard."); }
    catch { area.current?.select(); setMsg("Clipboard unavailable here; the text is selected, press Ctrl/Cmd+C."); }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setMsg("Download started. In the hosted preview downloads are blocked; use Copy instead.");
  };

  return (
    <div className="panel-inner">
      <section className="section">
        <div className="seg wrap" role="group" aria-label="Export content">
          <button className={what === "pose" ? "on" : ""} onClick={() => setWhat("pose")}>Manual pose</button>
          <button className={what === "landmarks" ? "on" : ""} onClick={() => setWhat("landmarks")}>Landmarks</button>
          <button className={what === "evaluation" ? "on" : ""} onClick={() => setWhat("evaluation")} disabled={!evaluation}>Evaluation</button>
          <button className={what === "dataset" ? "on" : ""} onClick={() => setWhat("dataset")} disabled={!dataset}>Dataset</button>
        </div>
        <p className="hint">
          {what === "pose" && "Current manual pose as a one-frame gesture-os/pose-sequence@1 (provenance: interactive)."}
          {what === "landmarks" && "21 landmarks of the displayed reference hand, metres; invalid landmarks are null."}
          {what === "evaluation" && "Per-frame and pooled metrics for the loaded comparison, with metric definitions."}
          {what === "dataset" && "The loaded dataset, re-serialised unchanged."}
        </p>
        <div className="row-gap">
          <button className="btn primary" onClick={copy} disabled={!text}>Copy JSON</button>
          <button className="btn ghost" onClick={download} disabled={!text}>Download {filename}</button>
        </div>
        {msg && <div className="small muted" role="status">{msg}</div>}
        <textarea id="export-text" ref={area} className="export-text mono" readOnly value={text || "Nothing to export yet."} spellCheck={false} />
      </section>
    </div>
  );
}
