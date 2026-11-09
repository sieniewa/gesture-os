"""M7 committed outputs: hand-side adjudication, population layer, experimental prior, splay decision (regression checks)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
S = ROOT / "web/samples"


def load(name):
    return json.loads((S / name).read_text())


def test_handside_adjudication_summary():
    h = load("m7_bham_handside.json")
    s = h["summary"]
    assert s["recorded_side_counts"] == {"right": 25, "left": 4} and not s["unresolved"]
    assert s["matches_dominance"] == s["n_participants_with_data"]
    assert sorted(s["source_mirrored"]) == ["B009", "B011", "B022"]
    assert s["filtered_chirality_counts"] == {"right": 28, "left": 0}
    rows = h["participants"]
    assert not any(r["reflect_filtered_to_canonical_right"] for p, r in rows.items() if p != "B018")
    assert rows["B018"]["recorded_side"] == "left" and rows["B018"]["reflect_filtered_to_canonical_right"] is None
    assert len(s["m6_wrong_canonicalisation"]) == 12


def test_m6_outputs_archived_not_overwritten():
    old = load("m6_bham_handside_M6_PRE_CHIRALITY_AUDIT.json")
    assert sum(v.get("side") == "left" for v in old.values()) == 12          # the historical (defective) decision, kept verbatim
    assert (S / "m6_bham_multi_M6_PRE_CHIRALITY_AUDIT.json").exists() and not (S / "m6_bham_multi.json").exists()


def test_per_participant_outputs_use_m7_decision():
    for f in sorted(S.glob("bham_thumb_B*.json")):
        d = json.loads(f.read_text())
        assert d["hand_decision"]["recorded_side"] in ("left", "right") and d["hand_decision"]["reflect_filtered_to_canonical_right"] is False
        assert "recorded side" in d["hand_side"]


def test_dersimonian_laird():
    from m7_bham_population import dl
    r = dl([1.0, 1.0, 1.0], [0.1, 0.1, 0.1])
    assert r["tau"] == 0 and r["mu"] == pytest.approx(1.0)
    r = dl([0.0, 2.0, 4.0, 6.0], [0.1] * 4)
    assert r["tau"] == pytest.approx(np.std([0, 2, 4, 6], ddof=1), rel=0.05) and r["I2"] > 0.99


def test_population_prior_is_experimental_and_canonical_unchanged():
    p = ROOT / "spec/priors/thumb_effective_axes_bham_m7.json"
    if not p.exists():
        pytest.skip("prior not generated")
    pr = json.loads(p.read_text())
    assert pr["status"].startswith("EXPERIMENTAL") and "NOT canonical" in pr["status"]
    assert pr["example_profile_B002"]["label"].startswith("EXAMPLE PROFILE")
    assert "PROPOSED" in pr["coupling"]["signed_k"]["status"]
    assert np.allclose(np.array(pr["covariance_rad2"]), np.array(pr["covariance_rad2"]).T)
    spec = json.loads((ROOT / "spec/hand_model.json").read_text())
    assert spec["model_version"] == "0.5.0" and "thumb_effective_axes_bham_m7" not in json.dumps(spec)


def test_splay_decision_s0_unchanged():
    assert load("m7_splay_feasibility.json")["decision"] == "S0 unchanged (M7 directive)"


def test_population_signed_k_and_lopo():
    pop = load("m7_bham_population.json")
    sk = pop["signed_k"]
    assert sk["n_participants"] == 28 and sk["n_negative"] == 28 and sk["median"] < 0
    imp = pop["chirality_impact"]
    assert imp["n_canonicalisation_changed"] == 12 and imp["k_sign_flipped_where_changed"] == 12
    assert max(imp["max_abs_change_invariants_deg"].values()) < 1e-6        # reflection-invariant quantities unchanged
    lo = load("m7_bham_lopo.json")
    assert len(lo["participants"]) == 28
    assert lo["summary"]["paired"]["K0 - K-pop (heldout_task)"]["ci95"][0] > 0   # population signed k generalises


def test_kfit_never_worse_than_default_solver():
    """Robust fit is never materially worse (0.01°; max_nfev-limited runs differ by ~1e-5°). FreeK can be flat in k (B012: k -0.72 vs -1.19
    within 0.003°), one more reason k is reported as structure-dependent."""
    for p, v in load("m7_bham_kfit.json")["participants"].items():
        for m in ("K", "FreeK"):
            assert v[m]["train_robust"] <= v[m]["train_default"] + 0.01, (p, m)
