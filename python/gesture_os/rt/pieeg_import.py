"""Import PiEEG-16 bench recordings into gesture-os/emg-session@2 (M11).

Reads FILES only: never imports pieeg-core (AGPL; docs/m11/pieeg-license-audit.md). Two inputs:

  * gesture-os/pieeg-native-capture@1 directories written by bench/pieeg_capture/pieeg_capture.py (per-sample sequence numbers,
    capture counters, host monotonic receive times per batch);
  * stock `pieeg-server record` CSV files (`timestamp,ch1..chN`): no sequence numbers, so visible loss is UNVERIFIABLE and only
    phase continuity can find gaps (caveats C1/C2).

Values arrive as microvolts decoded by pieeg-core: uV = round(4.5e6 * s / (2^24 - 1), 2) with s = code for code >= 0 and
s = code + 2 for code < 0 (C12, C13). The importer inverts this to the decoded integer s and then to the raw 24-bit code; codes
-2/-1 vs 0/1 are ambiguous and are flagged, never guessed silently. Raw codes are stored as int32 with the scale chosen for the
session (default: pieeg-core's) and the alternative ADS1299 gain-1 scale recorded beside it until T14 settles which is right.
"""
from __future__ import annotations
import csv
import json
from pathlib import Path

import numpy as np

from .recorder import SessionRecorder
from .streams import Block, StreamInfo
from . import layout as L

CAPTURE_SCHEMA = "gesture-os/pieeg-native-capture@1"
PIEEG_UV_PER_COUNT = 4.5e6 / 16_777_215
ADS1299_UV_PER_COUNT_GAIN1 = 2 * 4.5e6 / 2 ** 24
BATCH_DTYPE = np.dtype([("first_seq", "<u8"), ("n", "<u4"), ("pending", "<u4"), ("host_mono_ns", "<i8"),
                        ("dropped", "<u8"), ("bad0", "<u8"), ("bad1", "<u8")])


def frame_dtype(n: int) -> np.dtype:
    return np.dtype([("seq", "<u8"), ("t_wall", "<f8"), ("x", "<f8", (n,))])


def uv_to_decoded(uv: np.ndarray) -> tuple[np.ndarray, int]:
    """Integer s that pieeg-core's decode turned into uv; second value = samples that do not round-trip (not pieeg values)."""
    uv = np.asarray(uv, float)
    s = np.round(uv / PIEEG_UV_PER_COUNT).astype(np.int64)
    bad = int(np.sum(np.abs(np.round(s * PIEEG_UV_PER_COUNT * 100) / 100 - uv) > 0.0051))
    return s, bad


def decoded_to_code(s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Raw two's-complement code from the decoded integer (inverse of the +2 negative offset). Returns (code, ambiguous mask):
    s in {0, 1} may be code s or code s - 2; the non-negative reading is used and flagged."""
    s = np.asarray(s, np.int64)
    code = np.where(s < 0, s - 2, s)
    return code, (s == 0) | (s == 1)


def read_capture(directory: str | Path) -> dict:
    d = Path(directory)
    meta = json.loads((d / "capture.json").read_text())
    if meta.get("schema") != CAPTURE_SCHEMA:
        raise ValueError("not a pieeg-native-capture@1 directory")
    n = meta["config"]["channels"]
    fr = np.fromfile(d / "frames.bin", frame_dtype(n)) if (d / "frames.bin").exists() else np.zeros(0, frame_dtype(n))
    ba = np.fromfile(d / "batches.bin", BATCH_DTYPE) if (d / "batches.bin").exists() else np.zeros(0, BATCH_DTYPE)
    stderr = (d / "native_stderr.log").read_text(errors="replace") if (d / "native_stderr.log").exists() else ""
    return {"meta": meta, "frames": fr, "batches": ba, "stderr": stderr}


def _phantom_montage(layout_id: str, phantom: dict | None) -> dict:
    lay = L.load_layout(layout_id)
    if lay.get("kind") != "phantom":
        raise ValueError("bench imports use phantom layouts only")
    ph = phantom or {}
    return {"layout_id": layout_id, "recorded_as": "monopolar", "phantom_id": ph.get("phantom_id", "unspecified"),
            "phantom_description": ph.get("description", "see bench log"),
            "reference": {"connection": ph.get("reference", "REF/SRB1 pin to phantom common")},
            "bias": {"connection": ph.get("bias", "as recorded in the bench log")},
            "channel_index": lay["acquisition"]["channel_index"]}


def _session_meta(session_id, contact, device_config_id, montage, protocol, extra) -> dict:
    if contact not in ("none", "phantom"):
        raise PermissionError("bench imports are contact 'none' or 'phantom' only")
    return {"session_id": session_id, "participant_code": "BENCH", "consent_form_version": "n/a (no person)",
            "data_environment": "research-noncommercial", "contact": contact,
            "device": {"name": "PiEEG-16 + Raspberry Pi (B1-bench)", "config_id": device_config_id}, "montage": montage,
            "protocol": protocol, **extra}


def capture_to_session(capture_dir: str | Path, out_dir: str | Path, phantom: dict | None = None, scale: str = "pieeg_decode",
                       repo_root: Path | None = None) -> dict:
    """Convert a capture directory to an emg-session@2 directory. Returns an import report (also stored in session.json)."""
    cap = read_capture(capture_dir)
    m = cap["meta"]
    if m.get("status") not in ("complete", "stopped_by_operator"):
        raise ValueError(f"capture status is {m.get('status')!r}: {m.get('abort_reason', '')}")
    lay = L.load_layout(m["layout"])
    idx = lay["acquisition"]["channel_index"]
    fs = float(m["config"]["rate_hz"])
    fr = cap["frames"]
    s_all, not_pieeg = uv_to_decoded(fr["x"])
    code_all, amb_all = decoded_to_code(s_all)
    code, amb = code_all[:, idx], amb_all[:, idx]
    seq = fr["seq"].astype(np.int64)
    uvpc = {"pieeg_decode": PIEEG_UV_PER_COUNT, "ads1299_gain1": ADS1299_UV_PER_COUNT_GAIN1}[scale]
    report = {"source": CAPTURE_SCHEMA, "frames": int(len(fr)), "acquired_channels": int(m["config"]["channels"]),
              "kept_channels": [int(i) for i in idx], "sequence_available": True, "values_not_pieeg_decoded": not_pieeg,
              "ambiguous_codes": int(amb.sum()), "scale_used": scale, "uv_per_count": {"pieeg_decode": PIEEG_UV_PER_COUNT,
              "ads1299_gain1": ADS1299_UV_PER_COUNT_GAIN1}, "scale_status": "UNRESOLVED until T14 (C12)",
              "capture_counters": m.get("counters"), "realtime": m.get("realtime"), "simulated": m.get("simulated"),
              "native_stderr_lines": [l for l in cap["stderr"].splitlines() if l.strip()][:20]}
    meta = _session_meta(f"bench-{Path(capture_dir).name}", m["contact"], m["device_config_id"], _phantom_montage(m["layout"], phantom),
                         {"bench_test": m["test"], "capture": {k: m.get(k) for k in ("config", "load", "system", "pieeg_core_version",
                                                                                      "started_utc", "provenance")}},
                         {"import_report": report})
    names = L.electrodes(lay)
    st = StreamInfo("emg", "emg", len(idx), fs, "uV", tuple(names), dtype="int32", scale_to_units=uvpc)
    rec = SessionRecorder(out_dir, meta, [st], repo_root=repo_root)
    t_dev = np.round((seq - seq[0]) * 1e9 / fs).astype(np.int64) if len(seq) else np.zeros(0, np.int64)
    pos = 0
    for k, b in enumerate(cap["batches"]):
        n = int(b["n"])
        rec.write(Block("emg", code[pos:pos + n].astype(np.int64), int(t_dev[pos]) if n else 0, fs, int(b["host_mono_ns"]),
                        t_device_ns=t_dev[pos:pos + n], seq=k, sample_seq=seq[pos:pos + n]))
        pos += n
    if pos != len(fr):
        raise ValueError("batches.bin does not account for every frame")
    rec.event("capture_counters", **(m.get("counters") or {}))
    rec.close()
    np.save(Path(out_dir) / "decoded_full.npy", s_all)            # all acquired channels, pieeg-decoded integers (T14, chip audits)
    return report


def stock_csv_to_session(csv_path: str | Path, out_dir: str | Path, rate_hz: float, layout_id: str, device_config_id: str,
                         contact: str = "phantom", phantom: dict | None = None, scale: str = "pieeg_decode",
                         repo_root: Path | None = None) -> dict:
    """Stock `pieeg-server record` CSV -> emg-session@2 WITHOUT per-sample sequence numbers (continuity from seq UNVERIFIABLE)."""
    with open(csv_path) as f:
        rows = list(csv.reader(f))
    hdr, data = rows[0], np.array(rows[1:], float)
    if hdr[0] != "timestamp":
        raise ValueError("not a pieeg-server CSV")
    lay = L.load_layout(layout_id)
    idx = lay["acquisition"]["channel_index"]
    t_wall, uv = data[:, 0], data[:, 1:]
    s, not_pieeg = uv_to_decoded(uv)
    code, amb = decoded_to_code(s)
    report = {"source": "pieeg-server CSV", "frames": int(len(data)), "sequence_available": False,
              "continuity_from_sequence": "UNVERIFIABLE (stock recorder discards seq, C1; queue drops uncounted, C2)",
              "values_not_pieeg_decoded": not_pieeg, "ambiguous_codes": int(amb[:, idx].sum()), "scale_used": scale,
              "scale_status": "UNRESOLVED until T14 (C12)", "wall_clock_span_s": float(t_wall[-1] - t_wall[0]) if len(t_wall) > 1 else 0.0,
              "samples_expected_from_wall_clock": int(round((t_wall[-1] - t_wall[0]) * rate_hz)) + 1 if len(t_wall) > 1 else len(t_wall)}
    meta = _session_meta(f"bench-csv-{Path(csv_path).stem}", contact, device_config_id, _phantom_montage(layout_id, phantom),
                         {"bench_test": "stock-csv"}, {"import_report": report})
    uvpc = {"pieeg_decode": PIEEG_UV_PER_COUNT, "ads1299_gain1": ADS1299_UV_PER_COUNT_GAIN1}[scale]
    st = StreamInfo("emg", "emg", len(idx), rate_hz, "uV", tuple(L.electrodes(lay)), dtype="int32", scale_to_units=uvpc)
    rec = SessionRecorder(out_dir, meta, [st], repo_root=repo_root)
    rec.write(Block("emg", code[:, idx], 0, rate_hz, 0))          # device time ASSUMES contiguity (flagged above)
    rec.close()
    np.save(Path(out_dir) / "decoded_full.npy", s)
    return report
