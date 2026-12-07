"""gesture-os/emg-session@2 recorder and reader (reads @1 too).

Layout (one directory per session, stored OUTSIDE the repository):
  session.json        metadata: schema, ids (pseudonymous), consent form version, data environment (product|research),
                      contact ('none' | 'phantom' | 'body'), device, electrode placement record (meta['montage'], validated
                      against spec/emg_layouts: monopolar, reference + bias sites, electrode type, ring positions), streams
                      (rate, units, dtype, scale, channels), clock-sync fits, protocol
  <stream>.f32|.i32   little-endian float32 samples or int32 RAW ADC counts (exact), row-major (n, C)
  <stream>.t.i64      little-endian int64 device timestamps (ns) of each sample (regular streams included, for gap audits)
  <stream>.rx.i64     per block: (first sample index, block sequence number, host receive time ns monotonic)   [@1: pairs]
  <stream>.seq.i64    per-sample device sequence counter, when the device provides one (gap detection without inference)
  events.jsonl        one JSON object per line: markers, prompts, labels, state changes, actions, feedback, notes

Body contact (meta contact='body') is refused unless gesture_os.sensing.safety_gate.wear_permitted accepts the attached
human reviewer sign-off for meta['device']['config_id'] and the project owner's separate authorization (M10). E1a/E1b are
developer-only: body sessions need a 'DEV' participant code unless an ethics approval reference is given.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

from .streams import Block, StreamInfo
from . import layout as L

SCHEMA = "gesture-os/emg-session@2"
SCHEMAS_READ = ("gesture-os/emg-session@1", SCHEMA)
REQUIRED_META = ("session_id", "participant_code", "consent_form_version", "data_environment", "contact", "device", "montage", "protocol")
EXT = {"float32": ("f32", "<f4"), "int32": ("i32", "<i4")}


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
        self._check_contact(meta)
        emg = [s for s in streams if s.kind == "emg"]
        if emg:
            errs = L.validate_placement(meta["montage"])
            if errs:
                raise ValueError(f"invalid electrode placement record: {errs}")
            if meta["contact"] == "body" and L.is_phantom(meta["montage"]["layout_id"]):
                raise PermissionError("phantom layouts are bench-only and never valid with contact='body'")
            names = L.electrodes(L.load_layout(meta["montage"]["layout_id"]))
            for s in emg:
                if s.n_channels != len(names) or (s.channel_labels and list(s.channel_labels) != names):
                    raise ValueError("EMG stream channels must be the layout's monopolar electrodes in layout order")
        for s in streams:
            if s.kind != "marker" and s.dtype not in EXT:
                raise ValueError(f"unsupported dtype {s.dtype}")
            if s.dtype == "int32" and not s.scale_to_units:
                raise ValueError("int32 (raw count) streams need scale_to_units")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.meta = {"schema": SCHEMA, **meta,
                     "streams": {s.name: {"kind": s.kind, "n_channels": s.n_channels, "rate_hz": s.nominal_rate_hz, "units": s.units,
                                          "channel_labels": list(s.channel_labels), "dtype": s.dtype, "scale_to_units": s.scale_to_units}
                                 for s in streams if s.kind != "marker"}, "clock_sync": {}}
        self._f = {s.name: [open(self.dir / f"{s.name}.{EXT[s.dtype][0]}", "ab"), open(self.dir / f"{s.name}.t.i64", "ab"),
                            open(self.dir / f"{s.name}.rx.i64", "ab"), None]
                   for s in streams if s.kind != "marker"}
        self._n = {k: 0 for k in self._f}
        self._has_seq: dict[str, bool] = {}
        self._ev = open(self.dir / "events.jsonl", "a")
        self._write_meta()

    @staticmethod
    def _check_contact(meta: dict) -> None:
        c = meta["contact"]
        if c not in ("none", "phantom", "body"):
            raise ValueError("contact must be 'none', 'phantom' or 'body'")
        if c != "body":
            return
        from ..sensing.safety_gate import wear_permitted
        ok, reasons = wear_permitted(meta.get("safety_signoff"), (meta.get("device") or {}).get("config_id"))
        if not ok:
            raise PermissionError(f"body-contact recording refused: {reasons}")
        if not str(meta["participant_code"]).startswith("DEV") and not meta.get("ethics_approval_ref"):
            raise PermissionError("E1a/E1b are developer-only: non-developer participants need an ethics approval reference")

    def _write_meta(self):
        (self.dir / "session.json").write_text(json.dumps(self.meta, indent=1, default=str))

    def write(self, block: Block) -> None:
        if block.stream not in self._f:
            if block.samples.dtype == object or block.rate_hz == 0:
                for lab, t in zip(block.samples[:, 0], block.times_device_ns()):
                    self.event("marker", t_device_ns=int(t), host_ns=block.host_rx_ns, value=str(lab), stream=block.stream)
                return
            raise KeyError(f"unknown stream {block.stream}")
        files = self._f[block.stream]
        sm = self.meta["streams"][block.stream]
        x = np.asarray(block.samples)
        if x.ndim != 2 or x.shape[1] != sm["n_channels"]:
            raise ValueError("channel count mismatch")
        if sm["dtype"] == "int32":
            if not np.issubdtype(x.dtype, np.integer):
                raise TypeError("int32 streams take raw integer counts only (no silent float->int conversion)")
            if x.min(initial=0) < -2**31 or x.max(initial=0) >= 2**31:
                raise ValueError("raw counts exceed int32")
        has = block.sample_seq is not None                  # validate EVERYTHING before writing anything
        if self._has_seq.get(block.stream, has) != has:
            raise ValueError("per-sample sequence numbers must be present in every block of a stream or in none")
        q = None
        if has:
            q = np.asarray(block.sample_seq, np.int64)
            if q.shape != (len(x),):
                raise ValueError("sample_seq must have one entry per sample")
        t = block.times_device_ns().astype("<i8")
        if t.shape != (len(x),):
            raise ValueError("one device timestamp per sample required")
        self._has_seq[block.stream] = has
        files[0].write(x.astype(EXT[sm["dtype"]][1]).tobytes())
        files[1].write(t.tobytes())
        files[2].write(np.array([self._n[block.stream], block.seq, block.host_rx_ns], "<i8").tobytes())
        if q is not None:
            if files[3] is None:
                files[3] = open(self.dir / f"{block.stream}.seq.i64", "ab")
            files[3].write(q.astype("<i8").tobytes())
        self._n[block.stream] += len(x)

    def write_or_log(self, block: Block) -> bool:
        """M14a review: record a block for a live session. A block that cannot be stored in the binary layout (malformed shape,
        counters or timestamps) is not written, but its references and the reason are recorded in events.jsonl
        ("unrecordable_block"), so the diagnostic evidence is not lost. Returns True when the samples were written."""
        try:
            self.write(block)
            return True
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as e:
            shape = getattr(getattr(block, "samples", None), "shape", None)
            self.event("unrecordable_block", stream=str(getattr(block, "stream", None)), seq=repr(getattr(block, "seq", None)),
                       t0_device_ns=repr(getattr(block, "t0_device_ns", None)), host_rx_ns=repr(getattr(block, "host_rx_ns", None)),
                       shape=None if shape is None else list(shape), reason=f"{type(e).__name__}: {e}")
            return False

    def event(self, kind: str, **fields) -> None:
        self._ev.write(json.dumps({"kind": kind, **fields}, default=str) + "\n")

    def set_clock_sync(self, stream: str, fit: dict) -> None:
        self.meta["clock_sync"][stream] = fit
        self._write_meta()

    def close(self) -> None:
        for fh in self._f.values():
            for f in fh:
                if f is not None:
                    f.close()
        self._ev.close()
        self.meta["samples"] = dict(self._n)
        self.meta["per_sample_seq"] = dict(self._has_seq)
        self._write_meta()


def read_session(directory: str | Path) -> dict:
    d = Path(directory)
    meta = json.loads((d / "session.json").read_text())
    if meta.get("schema") not in SCHEMAS_READ:
        raise ValueError("not an emg-session directory")
    v1 = meta["schema"].endswith("@1")
    out = {"meta": meta, "streams": {}, "events": [json.loads(l) for l in (d / "events.jsonl").read_text().splitlines() if l.strip()]}
    for name, s in meta["streams"].items():
        ext, dt = EXT[s.get("dtype", "float32")]
        x = np.fromfile(d / f"{name}.{ext}", dt).reshape(-1, s["n_channels"])
        t = np.fromfile(d / f"{name}.t.i64", "<i8")
        rx = np.fromfile(d / f"{name}.rx.i64", "<i8").reshape(-1, 2 if v1 else 3)
        st = {"x": x, "t_device_ns": t, "rx": rx}
        if v1:
            st["rx_pairs"] = rx
        if (d / f"{name}.seq.i64").exists():
            st["sample_seq"] = np.fromfile(d / f"{name}.seq.i64", "<i8")
        if s.get("dtype") == "int32":
            st["x_units"] = x.astype(np.float64) * s["scale_to_units"]
        out["streams"][name] = st
    return out
