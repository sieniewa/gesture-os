"""M9 first live signal viewer (E1a): scrolling multichannel traces, per-channel RMS (contact/quality check) and stream health.

  python tools/m9_live_view.py --synthetic                 # synthetic demo stream (software check, labelled synthetic)
  python tools/m9_live_view.py --session <emg-session dir> # replay a recorded gesture-os/emg-session@1 directory
  python tools/m9_live_view.py --synthetic --snapshot out.png   # headless: render one frame to a file
Needs matplotlib (not a CI dependency). Device adapters plug in through gesture_os.rt.sources.DeviceAdapter once a rig is approved.
Display only: no actions are ever dispatched from this tool.
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.rt.sources import ReplaySource, synthetic_emg  # noqa: E402
from gesture_os.rt.pipeline import StreamingFilter  # noqa: E402
from gesture_os.rt.streams import RingBuffer  # noqa: E402


def make_source(a):
    if a.session:
        from gesture_os.rt.recorder import read_session
        s = read_session(a.session); m = s["meta"]["streams"]["emg"]
        return ReplaySource(s["streams"]["emg"]["x"], m["rate_hz"], 20.0, realtime=not a.snapshot), m["rate_hz"], "recorded"
    fs = 2000.0
    lab = np.repeat(np.array([0, 1, 0, 2, 0, 3] * 5), int(1.5 * fs))
    return ReplaySource(synthetic_emg(lab, fs, 16), fs, 20.0, realtime=not a.snapshot), fs, "SYNTHETIC"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--synthetic", action="store_true"); ap.add_argument("--session")
    ap.add_argument("--seconds", type=float, default=4.0); ap.add_argument("--snapshot"); a = ap.parse_args()
    import matplotlib
    if a.snapshot:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    src, fs, tag = make_source(a)
    C = src.x.shape[1]
    filt, rb = StreamingFilter(fs, C), RingBuffer(int(a.seconds * fs), C)
    fig, (ax, axr) = plt.subplots(1, 2, figsize=(12, 7), gridspec_kw={"width_ratios": [4, 1]})
    fig.suptitle(f"Gesture OS E1a live view — {tag} — {C} ch @ {fs:.0f} Hz (display only)")
    lines = [ax.plot([], [], lw=0.6)[0] for _ in range(C)]
    bars = axr.barh(range(C), np.zeros(C))
    ax.set_xlim(0, a.seconds); ax.set_ylim(-1, C); ax.set_xlabel("s"); ax.set_yticks(range(C)); ax.set_yticklabels([f"ch{i + 1}" for i in range(C)])
    axr.set_title("RMS (20-450 Hz)"); axr.set_yticks([])
    n = 0
    for blk in src.blocks():
        if blk.stream != "emg":
            continue
        rb.push(type(blk)(blk.stream, filt.process(blk.samples), blk.t0_device_ns, blk.rate_hz, blk.host_rx_ns, seq=blk.seq))
        n += 1
        if n % 5:
            continue
        x = rb.last(int(a.seconds * fs)); t = np.arange(len(x)) / fs
        scale = 3 * np.percentile(np.abs(x), 99) + 1e-9
        for i, ln in enumerate(lines):
            ln.set_data(t, x[:, i] / scale + i)
        rms = np.sqrt(np.mean(x[-int(0.2 * fs):] ** 2, axis=0))
        for b, v in zip(bars, rms):
            b.set_width(v)
        axr.set_xlim(0, max(rms.max() * 1.2, 1e-9))
        ax.set_title(f"blocks {n}  gaps {rb.gaps}")
        if a.snapshot and rb.total >= a.seconds * fs:
            fig.savefig(a.snapshot, dpi=80); print(f"saved {a.snapshot}"); return
        if not a.snapshot:
            plt.pause(0.001)
    if a.snapshot:
        fig.savefig(a.snapshot, dpi=80); print(f"saved {a.snapshot}")


if __name__ == "__main__":
    main()
