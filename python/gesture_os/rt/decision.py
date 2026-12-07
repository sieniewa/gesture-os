"""Sensor-agnostic recognition output consumed by the interaction layer (M14, ADR-001).

`WindowDecision` is the current concrete form of the conceptual MotorState interface: one gesture hypothesis per decision
window with its confidence, class probabilities and device/host timestamps. It was defined in `pipeline.py` (the EMG
decoder module) until M14; it lives here so that the interaction and safety layer (interaction.py, bounded.py, actions.py)
does not import EMG feature or classifier code. `pipeline.WindowDecision` is the same class (re-exported), so every existing
import keeps working and stored behaviour is unchanged.

M14a: `valid=False` marks a decision that carries no usable observation (acquisition fault, recovery interval after a fault,
bad or unknown signal quality). Its label is None and its confidence 0. The interaction layer treats it as signal loss
(default-deny): it never confirms, starts or completes anything. The two new fields have defaults, so every existing
construction is unchanged.

M14a review: `acquisition` records how the observation was acquired: "live" (a `Pipeline(live=True)` under LIVE_POLICY),
"replay" (historical replay policy) or "unspecified" (built by hand). The live entry point (`rt.supervisor.Supervisor`)
accepts only "live", so a live session cannot run on the permissive replay policy by accident.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class WindowDecision:
    label: object                  # gesture hypothesis; the configured reject label = rejected/unknown; None = no decision
    confidence: float
    t_window_end_device_ns: int
    t_decided_host_ns: int
    probabilities: dict
    valid: bool = True             # M14a: False = no usable observation (acquisition fault, recovery interval, unknown quality)
    fault: str | None = None       # M14a: why the decision is invalid (continuity/quality fault kinds); None when valid
    acquisition: str = "unspecified"   # M14a review: "live" | "replay" | "unspecified" (see module docstring)
