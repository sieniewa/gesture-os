import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import sampleText from "../../samples/synthetic_preset_tour.json?raw";
import { SPEC, JOINT_NAMES, RingMount, VARIANTS, applyVariant } from "../core/spec";
import { evaluatePinch, padGeometry, solverBounds, checksForCondition } from "../core/opposition";
import { evaluateContact } from "../core/contact";
import { evaluatePinchV1 } from "../core/oppositionContact";
import { RealDataPanel } from "./RealDataPanel";
import study from "../../samples/m3a_study.json";
import { OppositionPanel, STUDY_CONDITIONS } from "./OppositionPanel";
import { forward, Handedness, JointValues } from "../core/kinematics";
import { evaluateSequences, frameMetrics } from "../core/metrics";
import { parseDataset, Loaded, SchemaError } from "../core/schema";
import type { Vec3 } from "../core/math";
import { Viewport, HandDraw, ViewOptions, Annotation } from "./Viewport";
import { PosePanel } from "./PosePanel";
import { DatasetPanel } from "./DatasetPanel";
import { InspectPanel } from "./InspectPanel";
import { ExportPanel } from "./ExportPanel";

export type HandMode = "right" | "left" | "both";
export type Units = "deg" | "rad";
type Tab = "dataset" | "inspect" | "opposition" | "real" | "export";

const initialPose = (): JointValues => ({ ...SPEC.presets.open });
const DEFAULT_VIEW: ViewOptions = {
  showIndices: false, showNames: false, showWorldAxes: true, showGrid: true,
  showPalmFrame: true, showRingFrame: false, showJointFrames: false, trajectory: "off",
};

export function App() {
  const [manualQ, setManualQ] = useState<JointValues>(initialPose);
  const [handMode, setHandMode] = useState<HandMode>("right");
  const [wristEnabled, setWristEnabled] = useState(false);
  const [units, setUnits] = useState<Units>("deg");
  const [view, setView] = useState<ViewOptions>(DEFAULT_VIEW);
  const [tab, setTab] = useState<Tab>("dataset");
  const [trailKey, setTrailKey] = useState(0);
  const [viewKey, setViewKey] = useState(0);
  const [ringMount, setRingMount] = useState<RingMount | null>(null); // hypothetical; real placement UNDECIDED
  const [variantId, setVariantId] = useState("A");                     // A = canonical; Opposition tab uses Bc / Ec                     // A = canonical approved model
  const [oppFinger, setOppFinger] = useState("index");
  const [oppCondition, setOppCondition] = useState("baseline");
  const [cmcOffset, setCmcOffset] = useState<number[] | null>(null);   // set only from the Opposition tab (study condition)
  const [showPads, setShowPads] = useState(true);
  const [contactType, setContactType] = useState("pulp");
  const [showPatches, setShowPatches] = useState(true);
  const activeSpec = useMemo(() => {
    const base = variantId === "A" || !VARIANTS[variantId] ? SPEC : applyVariant(SPEC, VARIANTS[variantId]);
    if (!cmcOffset) return base;
    const s = JSON.parse(JSON.stringify(base));
    const th = s.chains.find((c: any) => c.name === "thumb");
    th.base_position = th.base_position.map((v: number, i: number) => v + cmcOffset[i]);
    s.variant = { ...(s.variant ?? { variant_id: variantId, label: "canonical", status: "" }), label: `${s.variant?.label ?? "canonical"} · CMC offset (${cmcOffset.map((v) => (v * 1000).toFixed(0)).join(", ")}) mm` };
    return s;
  }, [variantId, cmcOffset]);
  const oppCond = STUDY_CONDITIONS.find((c) => c.id === oppCondition);
  useEffect(() => {
    // variants may add joints (e.g. thumb_mcp_abd): give them their neutral value so manual poses stay complete
    setManualQ((q) => { const o = { ...q }; for (const j of activeSpec.joints) if (!(j.name in o)) o[j.name] = 0; return o; });
  }, [activeSpec]);

  const [dataset, setDataset] = useState<Loaded | null>(null);
  const [datasetName, setDatasetName] = useState("");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [showRef, setShowRef] = useState(true);
  const [showPred, setShowPred] = useState(true);

  // ---- dataset loading -------------------------------------------------------
  const loadText = useCallback((text: string, name: string) => {
    try {
      const d = parseDataset(text);
      setDataset(d); setDatasetName(name); setFrame(0); setPlaying(false); setLoadError(null);
      setTrailKey((k) => k + 1); setTab("dataset");
    } catch (e) {
      setLoadError(e instanceof SchemaError ? e.message : `Could not read file: ${(e as Error).message}`);
    }
  }, []);
  const loadFile = useCallback((f: File) => {
    f.text().then((t) => loadText(t, f.name), (e) => setLoadError(String(e)));
  }, [loadText]);
  const loadSample = useCallback(() => loadText(sampleText, "synthetic_preset_tour.json"), [loadText]);
  const closeDataset = useCallback(() => { setDataset(null); setPlaying(false); setTrailKey((k) => k + 1); }, []);

  // ---- playback ---------------------------------------------------------------
  const playhead = useRef(0);
  useEffect(() => {
    if (!dataset) return;
    playhead.current = dataset.reference.frames[frame]?.t_ns ?? 0;
  }, [frame, dataset]);
  useEffect(() => {
    if (!playing || !dataset) return;
    const frames = dataset.reference.frames;
    const t0 = frames[0].t_ns, tEnd = frames[frames.length - 1].t_ns;
    let last = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      const dt = now - last; last = now;
      let t = playhead.current + dt * 1e6 * speed;
      if (t > tEnd) t = t0 + (t - tEnd) % Math.max(tEnd - t0, 1);
      playhead.current = t;
      let lo = 0, hi = frames.length - 1;
      while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (frames[mid].t_ns <= t) lo = mid; else hi = mid - 1; }
      setFrame((f) => (f === lo ? f : lo));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, dataset, speed]);

  // ---- derived state ------------------------------------------------------------
  const refFrame = dataset?.reference.frames[frame];
  const predFrame = dataset?.prediction?.frames[frame];
  const dsHand = (dataset?.reference.handedness ?? "right") as Handedness;
  const dsWrist = !!dataset?.reference.wrist_enabled;

  const evaluation = useMemo(() => (dataset?.prediction ? evaluateSequences(dataset.reference, dataset.prediction) : null), [dataset]);
  const currentMetrics = useMemo(() => {
    if (!dataset?.prediction || !refFrame || !predFrame) return null;
    if (refFrame.tracking_valid === false || predFrame.tracking_valid === false) return "excluded" as const;
    return frameMetrics(refFrame.joints, predFrame.joints, dsHand, dsWrist && !!dataset.prediction.wrist_enabled,
      dataset.reference.calibration, dataset.prediction.calibration);
  }, [dataset, refFrame, predFrame, dsHand, dsWrist]);

  const shownQ: JointValues = refFrame ? refFrame.joints : manualQ;
  const primaryFk = useMemo(() => dataset
    ? forward(refFrame!.joints, dsHand, dsWrist, dataset.reference.calibration, null, ringMount)
    : forward(manualQ, handMode === "left" ? "left" : "right", wristEnabled, null, null, ringMount, activeSpec),
  [dataset, refFrame, dsHand, dsWrist, manualQ, handMode, wristEnabled, ringMount, activeSpec]);

  const hands: HandDraw[] = useMemo(() => {
    const zero: Vec3 = [0, 0, 0];
    if (dataset) {
      const out: HandDraw[] = [];
      if (showRef) out.push({ id: "ref", fk: primaryFk, offset: zero, style: "reference" });
      if (showPred && predFrame && dataset.prediction)
        out.push({ id: "pred", fk: forward(predFrame.joints, dsHand, dsWrist && !!dataset.prediction.wrist_enabled, dataset.prediction.calibration), offset: zero, style: "prediction" });
      return out;
    }
    if (handMode === "both") {
      return [
        { id: "right", fk: forward(manualQ, "right", wristEnabled, null, null, ringMount, activeSpec), offset: [0.095, 0, 0], style: "reference" },
        { id: "left", fk: forward(manualQ, "left", wristEnabled, null, null, ringMount, activeSpec), offset: [-0.095, 0, 0], style: "reference" },
      ];
    }
    return [{ id: "manual", fk: primaryFk, offset: zero, style: "reference" }];
  }, [dataset, showRef, showPred, predFrame, primaryFk, dsHand, dsWrist, handMode, manualQ, wristEnabled, ringMount, activeSpec]);

  const setJoint = useCallback((name: string, v: number) => setManualQ((q) => ({ ...q, [name]: v })), []);
  const applyPreset = useCallback((p: string) => setManualQ({ ...activeSpec.presets[p] }), [activeSpec]);
  const oppHand = handMode === "left" ? "left" : "right";
  const livePinch = useMemo(() => {
    if (tab !== "opposition" || dataset || wristEnabled || handMode === "both") return null;
    return evaluatePinch(manualQ, oppFinger, oppHand, activeSpec, true, oppCond?.pinch_type ?? "pulp",
      solverBounds(activeSpec, "visualization", oppCond?.thumb_lower_deg ?? undefined), "R0", checksForCondition(oppCond), oppCond?.pad_scale ?? 1);
  }, [tab, dataset, wristEnabled, handMode, manualQ, oppFinger, oppHand, activeSpec, oppCond]);
  const livePinchV1 = useMemo(() => {
    if (tab !== "opposition" || dataset || wristEnabled || handMode === "both") return null;
    const ck = checksForCondition(oppCond);
    try {
      return evaluatePinchV1(manualQ, oppFinger, activeSpec, oppCond?.pinch_type ?? "pulp",
        solverBounds(activeSpec, "visualization", oppCond?.thumb_lower_deg ?? undefined), "R0", { curl: ck.curl, sideways_tilt: ck.sideways_tilt });
    } catch { return null; }
  }, [tab, dataset, wristEnabled, handMode, manualQ, oppFinger, activeSpec, oppCond]);
  const liveContact = useMemo(() => {
    if (tab !== "opposition" || dataset || wristEnabled || handMode === "both") return null;
    try { return evaluateContact(manualQ, oppFinger, contactType, oppHand, activeSpec); } catch { return null; }
  }, [tab, dataset, wristEnabled, handMode, manualQ, oppFinger, contactType, oppHand, activeSpec]);
  const annotations: Annotation[] = useMemo(() => {
    if (tab !== "opposition" || dataset || handMode === "both" || wristEnabled) return [];
    const out: Annotation[] = [];
    if (showPatches && liveContact) {
      for (const pp of liveContact.permitted_pairs) {
        const on = pp.thumb_point_in_patch && pp.target_point_in_patch && pp.capsule_gap_m <= 0.002;
        for (const smp of liveContact.patch_samples.filter((x) => x.name === pp.thumb_patch || x.name === pp.target_patch))
          for (const p of smp.points) out.push({ p, color: on ? "#6dba8c" : "#d9b25a", radius: 0.0006 });
        out.push({ p: pp.contact_point_hand_m, color: "#ffffff", radius: 0.0015 });
      }
    }
    if (!showPads) return out;
    for (const [chain, color] of [["thumb", "#e8c46a"], [oppFinger, "#7fd0c8"]] as const) {
      const g = padGeometry(manualQ, chain, oppHand, activeSpec);
      if (g) out.push({ p: g.c, dir: g.n, length: 0.022, color });
    }
    return out;
  }, [tab, showPads, showPatches, liveContact, dataset, handMode, wristEnabled, manualQ, oppFinger, oppHand, activeSpec]);
  const selectCondition = useCallback((c: string) => {
    setOppCondition(c);
    const cond = STUDY_CONDITIONS.find((x) => x.id === c);
    setCmcOffset(cond?.cmc_offset_m ?? null);
    setContactType(cond?.pinch_type ?? "pulp");
  }, []);
  const loadSolution = useCallback((c: string, v: string, f: string) => {
    const st = study as any;
    const sol = st.results?.constrained?.[c]?.[v]?.[f];
    if (!sol?.best) return;
    setDataset(null); setPlaying(false); setWristEnabled(false); if (handMode === "both") setHandMode("right");
    selectCondition(c); setVariantId(v); setOppFinger(f); setManualQ({ ...sol.best.q }); setTrailKey((k) => k + 1);
  }, [handMode, selectCondition]);
  const reset = useCallback(() => {
    setManualQ(initialPose()); setWristEnabled(false); setHandMode("right"); setView(DEFAULT_VIEW); setRingMount(null); setVariantId("A"); setCmcOffset(null); setOppCondition("baseline");
    setTrailKey((k) => k + 1); setViewKey((k) => k + 1);
  }, []);
  const copyFrameToManual = useCallback(() => {
    if (!refFrame) return;
    const q: JointValues = {};
    for (const n of JOINT_NAMES) q[n] = refFrame.joints[n] ?? (n.startsWith("wrist") ? 0 : null);
    const missing = JOINT_NAMES.filter((n) => !n.startsWith("wrist") && (q[n] === null || q[n] === undefined));
    if (missing.length) {
      setLoadError(`Frame has unavailable joints (${missing.join(", ")}); manual mode needs complete values, so they were not copied.`);
      return;
    }
    setManualQ(q); setWristEnabled(dsWrist); setHandMode(dsHand); closeDataset();
  }, [refFrame, dsWrist, dsHand, closeDataset]);

  const showRealPose = useCallback((q: JointValues) => {
    // fitted canonical pose from an external dataset: unobserved joints stay null (FK marks their distal landmarks invalid)
    setDataset(null); setPlaying(false); setWristEnabled(false); setVariantId("A"); setCmcOffset(null);
    if (handMode === "both") setHandMode("right");
    setManualQ(q);
  }, [handMode]);

  const kind = dataset ? dataset.reference.provenance.kind : tab === "real" ? "external R1" : "interactive";

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          <span className="brand-name">Gesture OS</span>
          <span className="brand-sub">Hand Lab</span>
          <span className="version">model {SPEC.model_version}</span>
        </div>
        <div className="topbar-meta">
          <span className={`kind-badge kind-${kind}`} title="Provenance of the pose currently displayed">{kind}</span>
          {dataset?.prediction && dataset.prediction.provenance.kind !== kind && (
            <span className={`kind-badge kind-${dataset.prediction.provenance.kind}`}>pred: {dataset.prediction.provenance.kind}</span>
          )}
          <span className="chip mono">m · rad · ns</span>
          <span className="chip mono">{dataset ? dsHand : handMode} hand</span>
        </div>
      </header>

      <aside className="panel panel-left">
        <PosePanel
          q={shownQ} driven={!!dataset} units={units} setUnits={setUnits} setJoint={setJoint}
          applyPreset={applyPreset} handMode={handMode} setHandMode={setHandMode}
          wristEnabled={dataset ? dsWrist : wristEnabled} setWristEnabled={setWristEnabled}
          onReset={reset} onNeutral={() => applyPreset("neutral")} status={refFrame?.status}
          onCopyFrame={copyFrameToManual} onCloseDataset={closeDataset} spec={dataset ? SPEC : activeSpec}
        />
      </aside>

      <main className="stage">
        <Viewport hands={hands} options={view} trailResetKey={trailKey} viewResetKey={viewKey} onDropFile={loadFile} annotations={annotations} />
        <div className="stage-legend">
          {dataset ? (
            <>
              {showRef && <span><i className="sw sw-ref" />reference</span>}
              {showPred && dataset.prediction && <span><i className="sw sw-pred" />prediction</span>}
              <span className="muted">t = {refFrame ? (refFrame.t_ns / 1e9).toFixed(3) : "—"} s · frame {frame + 1}/{dataset.reference.frames.length}</span>
            </>
          ) : (
            <span className="muted">Drag to orbit · right-drag to pan · scroll to zoom · drop a pose JSON here</span>
          )}
        </div>
        <div className="stage-tools">
          <button className="btn ghost sm" onClick={() => setViewKey((k) => k + 1)}>Reset view</button>
        </div>
      </main>

      <aside className="panel panel-right">
        <nav className="tabs" role="tablist">
          {(["dataset", "inspect", "opposition", "real", "export"] as Tab[]).map((t) => (
            <button key={t} role="tab" aria-selected={tab === t} className={`tab ${tab === t ? "on" : ""}`} onClick={() => setTab(t)}>
              {t === "dataset" ? "Dataset" : t === "inspect" ? "Inspect" : t === "opposition" ? "Opposition" : t === "real" ? "Real data" : "Export"}
            </button>
          ))}
        </nav>
        {tab === "dataset" && (
          <DatasetPanel
            dataset={dataset} name={datasetName} error={loadError} onFile={loadFile} onSample={loadSample} onClose={closeDataset}
            frame={frame} setFrame={(f) => { setFrame(f); }} playing={playing} setPlaying={setPlaying} speed={speed} setSpeed={setSpeed}
            showRef={showRef} setShowRef={setShowRef} showPred={showPred} setShowPred={setShowPred}
            evaluation={evaluation} current={currentMetrics} units={units}
          />
        )}
        {tab === "inspect" && (
          <InspectPanel view={view} setView={setView} fk={primaryFk} ringMount={ringMount} setRingMount={setRingMount} onClearTrails={() => setTrailKey((k) => k + 1)}
            frame={refFrame} provenance={dataset?.reference.provenance} predProvenance={dataset?.prediction?.provenance} />
        )}
        {tab === "opposition" && (
          <OppositionPanel variant={variantId} setVariant={setVariantId} finger={oppFinger} setFinger={setOppFinger}
            condition={oppCondition} setCondition={selectCondition}
            live={livePinch} liveV1={livePinchV1} onLoadSolution={loadSolution} showPads={showPads} setShowPads={setShowPads}
            contact={liveContact} contactType={contactType} setContactType={setContactType} showPatches={showPatches} setShowPatches={setShowPatches} />
        )}
        {tab === "real" && (
          <RealDataPanel onPose={showRealPose} units={units} />
        )}
        {tab === "export" && (
          <ExportPanel q={manualQ} handedness={handMode === "left" ? "left" : "right"} wristEnabled={wristEnabled}
            fk={primaryFk} dataset={dataset} evaluation={evaluation} />
        )}
      </aside>
    </div>
  );
}
