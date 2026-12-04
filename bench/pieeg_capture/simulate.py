"""Hardware-free stand-in for pieeg_core.NativeAcquisition (M11 self-test; evidence R0).

Mimics the behaviour documented in pieeg-core 0.5.1 source (research/m11/pieeg_native_path.json) closely enough to exercise
the capture -> import -> analysis chain, and injects the impairments the bench must detect. It does not import pieeg-core and
says nothing about real hardware.

Scenario keys (all optional): seconds, f0, amp_uv (input amplitude at the ADC input, uV), ladder (input k gets (k+1)/16),
noise_uv, true_uv_per_count ("ads1299_gain1" | "pieeg_decode" | number), ring_overflow [[seq, n]], kernel_overflow [[seq, n]],
f1 + amp1_uv (optional second test tone, M11b timing protocol; absent = unchanged output),
late_reads [[seq, n]], chip2_ppm, chip2_offset_us, bad_chip1 [seq], bad_chip2 [seq], rt_granted, seed.
"""
from __future__ import annotations
import sys

import numpy as np

PIEEG_UV_PER_COUNT = 4.5e6 / 16_777_215
ADS1299_UV_PER_COUNT_GAIN1 = 2 * 4.5e6 / 2 ** 24


def pieeg_decode(counts: np.ndarray) -> np.ndarray:
    """pieeg-core decode_channels applied to true two's-complement codes: negative codes are offset by +2 (C13), scale has no
    gain term (C12), rounding to 0.01 uV."""
    c = np.asarray(counts, np.int64)
    s = np.where(c < 0, c + 2, c)
    return np.round(s * PIEEG_UV_PER_COUNT * 100.0) / 100.0


class SimulatedNativeAcquisition:
    def __init__(self, num_channels: int, sample_rate: int, scenario: dict):
        if num_channels not in (8, 16):
            raise RuntimeError("num_channels must be 8, 16")
        self.n, self.fs, self.sc = num_channels, float(sample_rate), dict(scenario)
        self.dropped, self.pending, self._bad = 0, 0, [0, 0, 0]
        self._frames, self._pos, self.finished = None, 0, False

    # ------------------------------------------------------------------ API of pieeg_core.NativeAcquisition
    @property
    def bad_frames(self):
        return list(self._bad)

    def start(self):
        if not self.sc.get("rt_granted", True):
            print("[pieeg-native] SCHED_FIFO(prio 80) failed (simulated); continuing at normal priority", file=sys.stderr, flush=True)
        self._frames = self._generate()

    def read_batch(self, max_frames: int = 256):
        fr = self._frames
        if self._pos >= len(fr["seq"]):
            self.finished = True
            return []
        j = min(self._pos + max_frames, len(fr["seq"]))
        out = [(int(fr["seq"][i]), float(fr["t"][i]), fr["x"][i].tolist()) for i in range(self._pos, j)]
        self._last_t = fr["t"][j - 1]
        self._pos = j
        return out

    def stop(self):
        pass

    # ------------------------------------------------------------------ simulator extras (used only in --simulate mode)
    def rt_status(self):
        ok = self.sc.get("rt_granted", True)
        return [{"tid": 0, "policy": "SCHED_FIFO" if ok else "SCHED_OTHER", "rt_priority": 80 if ok else 0}]

    def now_mono_ns(self) -> int:
        rng = self._rng
        return int((self._last_t - self._t0_wall + 10.0 + rng.uniform(0.0005, 0.004)) * 1e9)

    # ------------------------------------------------------------------ generation
    def _generate(self) -> dict:
        sc, fs, n = self.sc, self.fs, self.n
        rng = self._rng = np.random.default_rng(sc.get("seed", 0))
        lsb = sc.get("true_uv_per_count", "ads1299_gain1")
        lsb = {"ads1299_gain1": ADS1299_UV_PER_COUNT_GAIN1, "pieeg_decode": PIEEG_UV_PER_COUNT}.get(lsb, lsb)
        f0, amp, noise = sc.get("f0", 7.3), sc.get("amp_uv", 500.0), sc.get("noise_uv", 1.0)
        n_edges = int(sc.get("seconds", 20.0) * fs)
        lost_k = sum(k for _, k in sc.get("kernel_overflow", []))
        true_idx = np.arange(n_edges + lost_k)
        keep = np.ones(len(true_idx), bool)
        for s, k in sc.get("kernel_overflow", []):                     # edges never reach user space: seq continues
            keep[s - 1:s - 1 + k] = False
        e = true_idx[keep]                                            # conversion index of each serviced chip-1 edge
        seq = np.arange(1, len(e) + 1, dtype=np.int64)
        t1 = e / fs
        # chip 2: separate start and (optionally) separate clock; read after waiting for its next DRDY edge (C5)
        ppm, off0 = sc.get("chip2_ppm", 0.0), sc.get("chip2_offset_us", 120.0) * 1e-6
        fs2, read_s = fs * (1 + ppm * 1e-6), 60e-6
        j = np.ceil((t1 + read_s - off0) * fs2).astype(np.int64)
        for i in range(1, len(j)):                                    # one new chip-2 edge per frame at least
            if j[i] <= j[i - 1]:
                j[i] = j[i - 1] + 1
        t2 = off0 + j / fs2
        ratio = (np.arange(n) % 16 + 1) / 16.0 if sc.get("ladder", True) else np.ones(n)
        tt = np.where(np.arange(n) < 8, 0, 1)
        T = np.where(tt[None, :] == 0, t1[:, None], t2[:, None])
        v = amp * ratio[None, :] * np.sin(2 * np.pi * f0 * T) + rng.normal(0, noise, (len(e), n))
        if sc.get("amp1_uv"):                                         # second tone (no extra random draws: same noise)
            v = v + sc["amp1_uv"] * ratio[None, :] * np.sin(2 * np.pi * sc["f1"] * T)
        counts = np.clip(np.round(v / lsb), -2 ** 23, 2 ** 23 - 1).astype(np.int64)
        for s, k in sc.get("late_reads", []):                         # late service: chip 1 re-read for queued edges (C6);
            counts[s - 1:s - 1 + k, :8] = counts[s - 2, :8]           # chip 2 is read on its own next DRDY edge
        x = pieeg_decode(counts)
        keepf = np.ones(len(seq), bool)
        for s in sc.get("bad_chip1", []):                              # counted, still delivered (C15)
            x[s - 1, :8] = pieeg_decode(rng.integers(-2 ** 23, 2 ** 23, 8))
            self._bad[0] += 1
        for s in sc.get("bad_chip2", []):                              # dropped: sequence gap
            keepf[s - 1] = False
            self._bad[1] += 1
        for s, k in sc.get("ring_overflow", []):                       # ring overflow: counted + sequence gap (C18)
            keepf[s - 1:s - 1 + k] = False
            self.dropped += k
        self._t0_wall = 1.80e9
        t_wall = self._t0_wall + t1 + rng.uniform(0, 200e-6, len(t1))
        return {"seq": seq[keepf], "t": t_wall[keepf], "x": x[keepf], "counts": counts[keepf]}


def write_stock_csv(frames_seq_t_x, path, queue_drops=()):
    """Write what `pieeg-server record` would write (CSV `timestamp,ch1..chN`, no seq), after the subscriber queue silently
    dropped the frame spans in queue_drops [(index, n)] (C1, C2)."""
    seq, t, x = frames_seq_t_x
    keep = np.ones(len(seq), bool)
    for i, k in queue_drops:
        keep[i:i + k] = False
    with open(path, "w") as f:
        f.write(",".join(["timestamp"] + [f"ch{i + 1}" for i in range(x.shape[1])]) + "\n")
        for ti, xi in zip(t[keep], x[keep]):
            f.write(f"{round(float(ti), 6)}," + ",".join(repr(float(v)) for v in xi) + "\n")
