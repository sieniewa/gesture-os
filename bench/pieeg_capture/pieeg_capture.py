#!/usr/bin/env python3
"""PiEEG-16 bench capture through pieeg-core NativeAcquisition (M11, phantom/bench only).

Runs ON THE RASPBERRY PI as its own process. It is the only Gesture OS file that imports pieeg-core (AGPL-3.0-or-later);
gesture_os never imports it and only reads the files written here (format below). Licence of this file: UNDECIDED (owner
decision); written so it can be distributed under AGPL-3.0-or-later if it is ever conveyed with pieeg-core
(docs/m11/pieeg-license-audit.md).

Why not `pieeg-server record --native`: its CSV discards the per-sample sequence number and its subscriber queue drops the
oldest frames uncounted when full (caveats C1, C2 in research/m11/pieeg_native_path.json).

Refuses (never silently changes):
  * rates other than 250/500/1000/2000/4000 (pieeg-core would silently use 250, C3)
  * channel counts other than 8/16 (12-channel configurations acquire 16, C4)
  * contact other than none/phantom (this tool is never used on a person)
  * runs where the read thread did not get SCHED_FIFO (C9), unless --allow-non-rt (recorded in capture.json)

Output directory (format gesture-os/pieeg-native-capture@1):
  capture.json        configuration, versions, RT status, counters, status (running/complete/aborted)
  frames.bin          per frame: seq u64, t_wall f64 (pieeg-core wall clock), x f64[N] (uV as decoded by pieeg-core)
  batches.bin         per read_batch: first_seq u64, n u32, pending u32, host_mono_ns i64, dropped u64, bad0 u64, bad1 u64
  native_stderr.log   everything pieeg-core printed (RT warnings)

Usage (on the Pi, as root or with CAP_SYS_NICE, after `gpiodetect`):
  python3 pieeg_capture.py --out /data/bench/run01 --channels 16 --rate 2000 --seconds 1800 \
      --gpiochip /dev/gpiochip0 --contact phantom --test T3 --config-id <device_config_id> --layout pieeg16-phantom-v1
Self-test without hardware: --simulate <scenario.json>  (uses simulate.py; output marked simulated, evidence R0)
"""
from __future__ import annotations
import argparse
import datetime as dt
import importlib.util
import json
import os
import platform
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SCHEMA = "gesture-os/pieeg-native-capture@1"
RATES = (250, 500, 1000, 2000, 4000)
CHANNELS = (8, 16)
BATCH_DTYPE = np.dtype([("first_seq", "<u8"), ("n", "<u4"), ("pending", "<u4"), ("host_mono_ns", "<i8"),
                        ("dropped", "<u8"), ("bad0", "<u8"), ("bad1", "<u8")])
POLICIES = {0: "SCHED_OTHER", 1: "SCHED_FIFO", 2: "SCHED_RR", 3: "SCHED_BATCH", 5: "SCHED_IDLE"}


def frame_dtype(n: int) -> np.dtype:
    return np.dtype([("seq", "<u8"), ("t_wall", "<f8"), ("x", "<f8", (n,))])


def thread_sched(name: str = "pieeg-native-acq") -> list[dict]:
    """Scheduling policy of this process's threads called `name` (from /proc; Linux only)."""
    out = []
    for task in Path("/proc/self/task").glob("*"):
        try:
            if (task / "comm").read_text().strip() != name[:15]:
                continue
            f = (task / "stat").read_text().rsplit(")", 1)[1].split()   # fields from 3 (state) onward
            out.append({"tid": int(task.name), "rt_priority": int(f[37]), "policy": POLICIES.get(int(f[38]), f[38])})
        except (OSError, IndexError, ValueError):
            continue
    return out


def system_info() -> dict:
    def rd(p):
        try:
            return Path(p).read_text().replace("\x00", "").strip()
        except OSError:
            return None
    osr = rd("/etc/os-release") or ""
    pretty = next((l.split("=", 1)[1].strip('"') for l in osr.splitlines() if l.startswith("PRETTY_NAME=")), None)
    return {"model": rd("/proc/device-tree/model"), "os": pretty, "kernel": platform.release(), "python": platform.python_version(),
            "machine": platform.machine()}


def _load_simulator(scenario_path: str, channels: int, rate: int):
    spec = importlib.util.spec_from_file_location("pieeg_sim", Path(__file__).with_name("simulate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    scen = json.loads(Path(scenario_path).read_text())
    return mod.SimulatedNativeAcquisition(channels, rate, scen), "simulated", scen


def open_native(a):
    import pieeg_core                                      # AGPL-3.0-or-later; only imported here, in this separate process
    acq = pieeg_core.NativeAcquisition(num_channels=a.channels, sample_rate=a.rate, gpiochip=a.gpiochip,
                                       spi_speed_hz=a.spi_hz, rt_priority=a.rt_priority, cpu_affinity=a.cpu_affinity)
    return acq, getattr(pieeg_core, "__version__", "unknown")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--channels", type=int, required=True)
    ap.add_argument("--rate", type=int, required=True)
    ap.add_argument("--seconds", type=float, required=True)
    ap.add_argument("--gpiochip")
    ap.add_argument("--spi-hz", type=int, default=4_000_000)
    ap.add_argument("--rt-priority", type=int, default=80)
    ap.add_argument("--cpu-affinity", type=int, default=-1)
    ap.add_argument("--contact", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--config-id", required=True)
    ap.add_argument("--layout", required=True, help="phantom layout id (e.g. pieeg16-phantom-v1, pieeg12-phantom-v1)")
    ap.add_argument("--cpu-load", type=int, default=0, help="number of busy-loop processes during capture (T13)")
    ap.add_argument("--load-note", default="")
    ap.add_argument("--allow-non-rt", action="store_true")
    ap.add_argument("--simulate", help="scenario JSON for the hardware-free simulator (R0 self-test only)")
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)

    if a.rate not in RATES:
        ap.error(f"--rate must be one of {RATES} (pieeg-core would silently fall back to 250 SPS)")
    if a.channels not in CHANNELS:
        ap.error("--channels must be 8 or 16 (PiEEG has no 12-channel mode: acquire 16 and use a 12-channel layout)")
    if a.contact not in ("none", "phantom"):
        ap.error("this capture tool is bench-only: --contact must be 'none' or 'phantom'")
    if not a.simulate and not a.gpiochip:
        ap.error("--gpiochip is required (check with gpiodetect; pieeg-core's default /dev/gpiochip4 is wrong on a Pi 4)")
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        ap.error("--out must be a new or empty directory")
    out.mkdir(parents=True, exist_ok=True)

    err_fd = os.open(out / "native_stderr.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    saved_err = os.dup(2)
    os.dup2(err_fd, 2)                                     # pieeg-core (Rust) writes its RT warnings to fd 2

    meta = {"schema": SCHEMA, "status": "running", "test": a.test, "device_config_id": a.config_id, "layout": a.layout,
            "contact": a.contact, "note": a.note,
            "config": {"channels": a.channels, "rate_hz": a.rate, "gpiochip": a.gpiochip, "spi_hz": a.spi_hz, "rt_priority": a.rt_priority,
                       "cpu_affinity": a.cpu_affinity, "seconds": a.seconds},
            "load": {"cpu_load_processes": a.cpu_load, "note": a.load_note},
            "system": system_info(), "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "started_mono_ns": time.monotonic_ns(),
            "frame_dtype": {"seq": "<u8", "t_wall": "<f8", "x": f"<f8[{a.channels}]"}, "batch_dtype": BATCH_DTYPE.descr}
    if a.simulate:
        acq, version, scen = _load_simulator(a.simulate, a.channels, a.rate)
        meta.update(simulated=True, provenance={"kind": "synthetic", "evidence_level": "R0", "scenario": scen,
                                                "note": "simulator output; says nothing about hardware"})
    else:
        acq, version = open_native(a)
        meta.update(simulated=False, provenance={"kind": "bench_measurement", "evidence_level": "bench (phantom)"})
    meta["pieeg_core_version"] = version
    (out / "capture.json").write_text(json.dumps(meta, indent=1))

    stop = {"flag": False}
    signal.signal(signal.SIGINT, lambda *_: stop.update(flag=True))
    signal.signal(signal.SIGTERM, lambda *_: stop.update(flag=True))
    loads = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(a.cpu_load)]
    fdt = frame_dtype(a.channels)
    n_frames = 0
    rc = 0
    try:
        acq.start()
        if not a.simulate:
            time.sleep(0.2)
        rt = acq.rt_status() if a.simulate else thread_sched()
        meta["realtime"] = {"threads": rt, "sched_fifo": bool(rt) and all(t["policy"] == "SCHED_FIFO" for t in rt),
                            "allowed_non_rt": a.allow_non_rt}
        if not meta["realtime"]["sched_fifo"] and not a.allow_non_rt:
            meta["status"] = "aborted"
            meta["abort_reason"] = "read thread is not SCHED_FIFO (run as root / grant CAP_SYS_NICE, or pass --allow-non-rt to record a labelled non-RT run)"
            rc = 3
            return rc
        t_end = time.monotonic() + a.seconds
        with open(out / "frames.bin", "wb") as ff, open(out / "batches.bin", "wb") as fb:
            while not stop["flag"]:
                if a.simulate:
                    if acq.finished:
                        break
                elif time.monotonic() >= t_end:
                    break
                batch = acq.read_batch(256)
                host = acq.now_mono_ns() if a.simulate else time.monotonic_ns()
                if not batch:
                    if not a.simulate:
                        time.sleep(0.001)
                    continue
                arr = np.empty(len(batch), fdt)
                arr["seq"] = [b[0] for b in batch]
                arr["t_wall"] = [b[1] for b in batch]
                arr["x"] = np.asarray([b[2] for b in batch], float)
                ff.write(arr.tobytes())
                bad = list(acq.bad_frames) + [0, 0]
                np.array([(batch[0][0], len(batch), acq.pending, host, acq.dropped, bad[0], bad[1])], BATCH_DTYPE).tofile(fb)
                n_frames += len(batch)
        meta["status"] = "complete" if not stop["flag"] else "stopped_by_operator"
    finally:
        try:
            acq.stop()
        except Exception as e:                             # record, never hide
            meta.setdefault("errors", []).append(f"stop: {e!r}")
        for p in loads:
            p.kill()
        meta.update(frames_written=n_frames, stopped_utc=dt.datetime.now(dt.timezone.utc).isoformat(), stopped_mono_ns=time.monotonic_ns(),
                    counters={"dropped": int(acq.dropped), "bad_frames": [int(v) for v in acq.bad_frames], "pending_at_stop": int(acq.pending)})
        (out / "capture.json").write_text(json.dumps(meta, indent=1))
        os.dup2(saved_err, 2)
        os.close(err_fd)
    print(json.dumps({"status": meta["status"], "frames": n_frames, "counters": meta["counters"], "realtime": meta.get("realtime")}))
    return rc


if __name__ == "__main__":
    sys.exit(main())
