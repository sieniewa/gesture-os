"""Gesture OS Hand Lab — Python reference SDK.

The kinematic model is defined by ``spec/hand_model.json`` (shared with the
browser Hand Lab). This package is the computational reference; the TypeScript
port in ``web/src/core`` is checked against it by parity fixtures.
"""
from .spec import load_spec, HandSpec
from .kinematics import HandModel, FKResult
from .schema import PoseFrame, PoseSequence, Provenance, load_json, save_json
from . import metrics, synthetic, adapters

__version__ = "0.5.0"
__all__ = ["load_spec", "HandSpec", "HandModel", "FKResult", "PoseFrame", "PoseSequence",
           "Provenance", "load_json", "save_json", "metrics", "synthetic", "adapters"]
