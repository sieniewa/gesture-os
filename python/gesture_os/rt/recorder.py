"""gesture-os/emg-session@1 recorder and reader.

Layout (one directory per session, stored OUTSIDE the repository):
  session.json        metadata: schema, ids (pseudonymous), consent form version, data environment (product|research),
                      device, electrode montage/channel map, streams (rate, units, dtype, channels), clock-sync fits, protocol
  <stream>.f32        little-endian float32 samples, row-major (n, C)
  <stream>.t.i64      little-endian int64 device timestamps (ns) of each sample (regular streams included, for gap audits)
  <stream>.rx.i64     host receive time (ns, monotonic) of each block's first sample, with block start index (pairs)
  events.jsonl        one JSON object per line: markers, prompts, labels, state changes, actions, feedback, notes
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

from .streams import Block, StreamInfo

SCHEMA = "gesture-os/emg-session@1"
REQUIRED_META = ("session_id", "participant_code", "consent_form_version", "data_environment", "device", "montage", "protocol")


class SessionRecorder:
    def __init__(self, directory: str | Path, meta: dict, streams: list[StreamInfo], repo_root: Path | None = None):
        self.dir = Path(directory)
        if repo_root is not None and self.dir.resolve().is_relative_to(Path(repo_root).resolve()):
            raise ValueError("recordings are never stored inside the repository")
        missing = [k for k in REQUIRED_META if k not in meta]
        if missing:
            raise ValueError(f"missing session metadata: {missing}")
        if meta["data_environment"] not in ("product", "research-noncommercial"):
            raise ValueError("data_environment must be 'product' or 'research-noncommercial'")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.meta = {"schema": SCHEMA, **meta, "streams": {s.name: {"kind": s.kind, "n_channels": s.n_channels, "rate_hz": s.nominal_rate_hz,
                                                                    "units": s.units, "channel_labels": list(s.channel_labels), "dtype": "float32"}
                                                           for s in streams if s.kind != "marker"}, "clock_sync": {}}
        self._f = {s.name: (open(self.dir / f"{s.name}.f32", "ab"), open(self.dir / f"{s.name}.t.i64", "ab"), open(self.dir / f"{s.name}.rx.i64", "ab"))
                   for s in streams if s.kind != "marker"}
        self._n = {k: 0 for k in self._f}
        self._ev = open(self.dir / "events.jsonl", "a")
        self._write_meta()

    def _write_meta(self):
        (self.dir / "session.json").write_text(json.dumps(self.meta, indent=1, default=str))

    def write(self, block: Block) -> None:
        if block.stream not in self._f:
            if block.samples.dtype == object or block.rate_hz == 0:
                for lab, t in zip(block.samples[:, 0], block.times_device_ns()):
                    self.event("marker", t_device_ns=int(t), host_ns=block.host_rx_ns, value=str(lab), stream=block.stream)
                return
            raise KeyError(f"unknown stream {block.stream}")
        fs, ft, fr = self._f[block.stream]
        x = np.asarray(block.samples, "<f4")
        if x.ndim != 2 or x.shape[1] != self.meta["streams"][block.stream]["n_channels"]:
            raise ValueError("channel count mismatch")
        fs.write(x.tobytes()); ft.write(block.times_device_ns().astype("<i8").tobytes())
        fr.write(np.array([self._n[block.stream], block.host_rx_ns], "<i8").tobytes())
        self._n[block.stream] += len(x)

    def event(self, kind: str, **fields) -> None:
        self._ev.write(json.dumps({"kind": kind, **fields}, default=str) + "\n")

    def set_clock_sync(self, stream: str, fit: dict) -> None:
        self.meta["clock_sync"][stream] = fit
        self._write_meta()

    def close(self) -> None:
        for fs, ft, fr in self._f.values():
            fs.close(); ft.close(); fr.close()
        self._ev.close()
        self.meta["samples"] = dict(self._n)
        self._write_meta()


def read_session(directory: str | Path) -> dict:
    d = Path(directory)
    meta = json.loads((d / "session.json").read_text())
    if meta.get("schema") != SCHEMA:
        raise ValueError("not an emg-session@1 directory")
    out = {"meta": meta, "streams": {}, "events": [json.loads(l) for l in (d / "events.jsonl").read_text().splitlines() if l.strip()]}
    for name, s in meta["streams"].items():
        x = np.fromfile(d / f"{name}.f32", "<f4").reshape(-1, s["n_channels"])
        t = np.fromfile(d / f"{name}.t.i64", "<i8")
        rx = np.fromfile(d / f"{name}.rx.i64", "<i8").reshape(-1, 2)
        out["streams"][name] = {"x": x, "t_device_ns": t, "rx_pairs": rx}
    return out
