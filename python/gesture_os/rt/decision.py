"""Sensor-agnostic recognition output consumed by the interaction layer (M14, ADR-001).

`WindowDecision` is the current concrete form of the conceptual MotorState interface: one gesture hypothesis per decision
window with its confidence, class probabilities and device/host timestamps. It was defined in `pipeline.py` (the EMG
decoder module) until M14; it lives here so that the interaction and safety layer (interaction.py, bounded.py, actions.py)
does not import EMG feature or classifier code. `pipeline.WindowDecision` is the same class (re-exported), so every existing
import keeps working and stored behaviour is unchanged.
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
