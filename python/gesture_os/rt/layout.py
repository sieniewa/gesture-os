"""Monopolar electrode layouts (spec/emg_layouts/*.json), software-derived montages and per-session placement metadata.

Acquisition principle (M10, approved): record independent MONOPOLAR electrode signals against one common reference and
derive bipolar, CAR and other spatial montages in software. Raw monopolar channels and reference metadata are always kept.

Derivations are linear maps y = x @ M.T (x: (n, n_electrodes) monopolar samples in layout order):
  monopolar             identity
  car_ring              each electrode minus the mean of its ring
  car_all               each electrode minus the mean of all electrodes
  bipolar_longitudinal  ring_1[i] - ring_2[i]  (GRABMyo bipolar pairs W1-W7 ... W6-W12)
  bipolar_transverse    ring[i] - ring[(i + 1) mod n] within each ring (circumferential neighbours)
"""
from __future__ import annotations
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LAYOUT_DIR = ROOT / "spec" / "emg_layouts"
DERIVATIONS = ("monopolar", "car_ring", "car_all", "bipolar_longitudinal", "bipolar_transverse")
PLACEMENT_REQUIRED = ("layout_id", "recorded_as", "arm", "electrode_type", "skin_prep", "circumference_mm",
                      "ring_axial_from_ulnar_styloid_mm", "electrode1_landmark", "index_direction", "reference", "bias", "donning_index")
PHANTOM_REQUIRED = ("layout_id", "recorded_as", "phantom_id", "phantom_description", "reference", "bias", "channel_index")


def load_layout(layout_id: str) -> dict:
    lay = json.loads((LAYOUT_DIR / f"{layout_id}.json").read_text())
    validate_layout(lay)
    return lay


def validate_layout(lay: dict) -> None:
    if lay.get("schema") != "gesture-os/emg-layout@1":
        raise ValueError("not an emg-layout@1 document")
    if lay["recorded_as"] != "monopolar":
        raise ValueError("layouts must be recorded monopolar (derive other montages in software)")
    rings = [r["electrodes"] for r in lay["rings"]]
    if len(rings) != 2 or len(rings[0]) != len(rings[1]) or len(rings[0]) < 3:
        raise ValueError("two rings of equal size (>= 3) are required")
    names = sum(rings, [])
    if len(set(names)) != len(names):
        raise ValueError("duplicate electrode names")
    if lay["reference"]["count"] != 1 or lay["bias"]["count"] != 1:
        raise ValueError("exactly one common reference and one bias electrode")
    if not set(lay["derivations"]) <= set(DERIVATIONS):
        raise ValueError("unknown derivation")


def electrodes(lay: dict) -> list[str]:
    return sum((r["electrodes"] for r in lay["rings"]), [])


def derivation(lay: dict, kind: str) -> tuple[np.ndarray, list[str]]:
    """Return (M, output labels) with y = x @ M.T."""
    names = electrodes(lay)
    idx = {n: i for i, n in enumerate(names)}
    rings = [r["electrodes"] for r in lay["rings"]]
    N = len(names)
    rows, labels = [], []

    def row(pairs):
        v = np.zeros(N)
        for n, w in pairs:
            v[idx[n]] += w
        return v

    if kind == "monopolar":
        return np.eye(N), [f"{n}-REF" for n in names]
    if kind in ("car_ring", "car_all"):
        groups = rings if kind == "car_ring" else [names]
        for g in groups:
            for n in g:
                rows.append(row([(n, 1.0)] + [(m, -1.0 / len(g)) for m in g])); labels.append(f"{n}-CAR")
    elif kind == "bipolar_longitudinal":
        for a, b in zip(*rings):
            rows.append(row([(a, 1.0), (b, -1.0)])); labels.append(f"{a}-{b}")
    elif kind == "bipolar_transverse":
        for g in rings:
            for i, a in enumerate(g):
                b = g[(i + 1) % len(g)]
                rows.append(row([(a, 1.0), (b, -1.0)])); labels.append(f"{a}-{b}")
    else:
        raise ValueError(kind)
    return np.array(rows), labels


class LayoutMontage:
    """Drop-in replacement for rt.pipeline.Montage built from a layout derivation (apply(x) -> derived channels)."""

    def __init__(self, lay: dict, kind: str):
        self.kind = kind
        self.M, self.labels = derivation(lay, kind)

    def apply(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(x) @ self.M.T


def geometry(lay: dict, circumference_mm: float) -> dict:
    """Nominal inter-electrode distances for a measured circumference (arc spacing within a ring, ring spacing)."""
    n = len(lay["rings"][0]["electrodes"])
    arc = circumference_mm / n
    chord = circumference_mm / math.pi * math.sin(math.pi / n)
    return {"electrodes_per_ring": n, "arc_spacing_mm": arc, "chord_spacing_mm": chord, "ring_spacing_mm": lay["ring_spacing_mm"]}


def validate_placement(meta: dict, lay: dict | None = None) -> list[str]:
    """Problems with a per-session placement record (empty list = valid). The record is stored as session meta['montage']."""
    if "layout_id" not in meta:
        return ["missing placement field: layout_id"]
    lay = lay or load_layout(meta["layout_id"])
    if lay.get("kind") == "phantom":
        return _validate_phantom_wiring(meta, lay)
    errs = [f"missing placement field: {k}" for k in PLACEMENT_REQUIRED if k not in meta]
    if errs:
        return errs
    if meta["recorded_as"] != "monopolar":
        errs.append("recorded_as must be 'monopolar' (derive bipolar/CAR in software)")
    if meta["arm"] not in ("left", "right"):
        errs.append("arm must be 'left' or 'right'")
    if not str(meta["electrode_type"]).startswith(("gel_", "dry_")):
        errs.append("electrode_type must start with 'gel_' or 'dry_' (gel and dry are never pooled)")
    ax = meta["ring_axial_from_ulnar_styloid_mm"]
    if not (isinstance(ax, list) and len(ax) == 2 and all(isinstance(v, (int, float)) for v in ax)):
        errs.append("ring_axial_from_ulnar_styloid_mm must be two measured distances")
    elif abs(abs(ax[1] - ax[0]) - lay["ring_spacing_mm"]) > 5.0:
        errs.append(f"measured ring spacing {abs(ax[1] - ax[0]):.1f} mm deviates > 5 mm from the layout ({lay['ring_spacing_mm']} mm)")
    for k in ("reference", "bias"):
        if not isinstance(meta[k], dict) or not meta[k].get("site") or not meta[k].get("electrode_type"):
            errs.append(f"{k} must record site and electrode_type")
    if isinstance(meta.get("reference"), dict) and isinstance(meta.get("bias"), dict) and meta["reference"].get("site") == meta["bias"].get("site"):
        errs.append("reference and bias must be at different sites")
    if "channel_order" in meta and meta["channel_order"] != electrodes(lay):
        errs.append("channel_order differs from the layout electrode order")
    imp = meta.get("impedance_kohm")
    if imp is not None and (len(imp) != len(electrodes(lay))):
        errs.append("impedance_kohm must have one value (or null) per electrode")
    return errs


def is_phantom(layout_id: str) -> bool:
    return load_layout(layout_id).get("kind") == "phantom"


def _validate_phantom_wiring(meta: dict, lay: dict) -> list[str]:
    """Bench wiring record for phantom layouts (M11). Phantom layouts are never valid for body contact (checked by the recorder)."""
    errs = [f"missing phantom wiring field: {k}" for k in PHANTOM_REQUIRED if k not in meta]
    if errs:
        return errs
    if meta["recorded_as"] != "monopolar":
        errs.append("recorded_as must be 'monopolar'")
    if list(meta["channel_index"]) != list(lay["acquisition"]["channel_index"]):
        errs.append("channel_index differs from the phantom layout")
    for k in ("reference", "bias"):
        if not isinstance(meta[k], dict) or not meta[k].get("connection"):
            errs.append(f"{k} must record its phantom connection")
    return errs
