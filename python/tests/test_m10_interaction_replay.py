"""M10 interaction replay: run_config on a small synthetic decision stream, and invariants of the committed replay output
(dispatcher disabled, zero executed external actions, selection frozen and chosen on development data by the declared rule)."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
import m10_interaction_replay as R  # noqa: E402

FS = R.FS


def synthetic_decisions(confused_nonvocab: bool):
    """One episode (activation + lateral_prehension) and one non-vocabulary segment, decisions every 50 ms."""
    classes = np.array(sorted(["rest", "hand_open", "lateral_prehension", "hand_close", "index_extension", "thumb_index_opposition",
                               "wrist_extension", "wrist_flexion"]))
    plan = [("rest", 1.5), ("hand_open", 0.8), ("rest", 1.0), ("lateral_prehension", 5.0), ("rest", 2.0),
            ("nonvocab", 5.0), ("rest", 2.0)]                               # still ARMED (8 s timeout) at the non-vocab onset
    seg, pos, labels = [], 0, []
    for lab, sec in plan:
        n = int(sec * FS)
        labels += [lab] * n
        pos += n
    starts = np.cumsum([0] + [int(s * FS) for _, s in plan])
    seg = [("activation", "lateral_prehension", starts[1], starts[2]), ("gesture", "lateral_prehension", starts[3], starts[4]),
           ("episode", "lateral_prehension", starts[1], starts[5]), ("nonvocab", "nv", starts[5], starts[6])]
    idx = np.arange(int(0.2 * FS), pos, int(0.05 * FS))
    P = np.full((len(idx), len(classes)), 0.01)
    for k, i in enumerate(idx):
        lab = labels[i]
        if lab == "nonvocab":
            lab = "index_extension" if confused_nonvocab else "rest"
        P[k, list(classes).index(lab)] = 0.93
    P /= P.sum(1, keepdims=True)
    dist = np.where(np.array([labels[i] for i in idx]) == "nonvocab", 50.0, 1.0)
    return {"t": (idx / FS * 1e9).astype(np.int64), "P": P, "dist": dist, "classes": classes, "idx": idx, "n_samples": np.array(pos),
            "seg": np.array(seg, dtype=object), "thr": np.array([10.0, 8.0, 6.0]), "truth": np.array([labels[i] for i in idx], object)}


def test_run_config_counts_episode_and_nonvocab_commands():
    D = synthetic_decisions(confused_nonvocab=True)
    naive = R.run_config(D, R.NAIVE)
    assert naive["success"] == 1 and naive["activation_attempts"] == 1 and naive["activations_detected"] == 1
    assert naive["unintended_by_segment"]["nonvocab"] == 1 and naive["executed_external_actions"] == 0 and naive["shadow_actions"] == 2
    guarded = R.run_config(D, {**R.NAIVE, "open_set_quantile": 0.99})              # distance 50 > threshold -> rejected
    assert guarded["success"] == 1 and guarded["unintended_commands"] == 0
    oneshot = R.run_config(D, {**R.NAIVE, "one_shot": True})                         # disarmed after the intended command
    assert oneshot["success"] == 1 and oneshot["unintended_commands"] == 0


def test_committed_replay_invariants():
    p = ROOT / "web/samples/m10_interaction_replay.json"
    if not p.exists():
        return
    o = json.loads(p.read_text())
    sel = json.loads(R.SEL_PATH.read_text())
    assert o["dispatcher_mode"] == "disabled" and all(v["executed_external_actions"] == 0 for v in o["test_heldout"].values())
    assert sel["selected"] == o["selection"]["selected"] and o["selection"]["reselected"] is False
    assert o["n_configs"] == len(list(R.configs()))
    dev_sel, dev_naive = sel["dev_selected"], sel["dev_naive"]
    assert dev_sel["success_fraction"] >= 0.8 * dev_naive["success_fraction"] - 1e-12
    assert dev_sel["unintended_commands_per_h"] <= dev_naive["unintended_commands_per_h"]
    assert o["provenance"]["evidence"].startswith("software verification")
