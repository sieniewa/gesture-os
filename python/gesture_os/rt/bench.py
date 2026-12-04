"""E1a bench analysis (M10): test-signal and phantom measurements of an acquisition chain, before any body contact.

All functions take recorded arrays (emg-session@2 or vendor exports converted to it). Units: samples in microvolts unless stated,
times in ns (int64), frequencies in Hz. Nothing here assumes a particular device; gates live in research/m10/bench_gates.json.

Key idea for loss auditing: sequence counters only reveal drops that happen AFTER the counter is assigned. A continuous
low-frequency test sine reveals drops anywhere in the chain: its phase must advance by 2*pi*f0*(delta sample index)/fs.
"""
from __future__ import annotations
import numpy as np

from .streams import ClockSync


# ---------------------------------------------------------------- continuity
def sequence_audit(seq: np.ndarray, step: int = 1) -> dict:
    """Gaps/duplicates/reordering in a per-sample (or per-block) sequence counter."""
    s = np.asarray(seq, np.int64)
    d = np.diff(s)
    gaps = d > step
    lost = int(((d[gaps] - step) // step).sum())
    return {"n": int(len(s)), "gaps": int(gaps.sum()), "lost": lost, "duplicates": int((d == 0).sum()),
            "out_of_order": int((d < 0).sum()), "longest_gap": int(d[gaps].max() // step - 1) if gaps.any() else 0,
            "loss_fraction": lost / max(1, lost + len(s))}


def sine_fit(x: np.ndarray, t: np.ndarray, f0: float) -> tuple[float, float, float]:
    """Least-squares a*sin + b*cos + c at f0 for samples x at times t (s). Returns (amplitude, phase rad, offset)."""
    A = np.column_stack([np.sin(2 * np.pi * f0 * t), np.cos(2 * np.pi * f0 * t), np.ones_like(t)])
    (a, b, c), *_ = np.linalg.lstsq(A, x, rcond=None)
    return float(np.hypot(a, b)), float(np.arctan2(b, a)), float(c)


def phase_continuity(x: np.ndarray, fs: float, f0: float, sample_index: np.ndarray | None = None, win: int | None = None,
                     tol_samples: float = 0.5) -> dict:
    """Detect samples missing from the record even where the sequence counter shows none ('silent drops').

    x: one channel carrying a continuous test sine of frequency f0; sample_index: the index each sample claims to have
    (from the sequence counter; default 0..n-1). Fits the phase of consecutive windows on the claimed time axis; a phase jump
    of k samples means k samples are missing between windows (unambiguous for |k| < fs / (2 f0))."""
    x = np.asarray(x, float)
    idx = np.arange(len(x)) if sample_index is None else np.asarray(sample_index, np.int64)
    win = win or int(round(4 * fs / f0))
    ph, starts = [], []
    for s in range(0, len(x) - win + 1, win):
        _, p, _ = sine_fit(x[s:s + win], (idx[s:s + win] - idx[s]) / fs, f0)
        ph.append(p); starts.append(idx[s])
    ph, starts = np.array(ph), np.array(starts)
    expected = 2 * np.pi * f0 * np.diff(starts) / fs
    resid = np.angle(np.exp(1j * (np.diff(ph) - expected)))       # wrapped to (-pi, pi]
    k = resid * fs / (2 * np.pi * f0)                              # samples missing (positive) between window starts
    bad = np.abs(k) > tol_samples
    # a drop inside a window splits its jump over two boundaries, so the total uses ALL boundaries (noise averages out)
    return {"windows": int(len(ph)), "discontinuities": int(bad.sum()), "missing_samples_est": float(np.round(k.sum())),
            "max_abs_jump_samples": float(np.abs(k).max()) if len(k) else 0.0, "unambiguous_limit_samples": fs / (2 * f0)}


# ---------------------------------------------------------------- timing
def effective_rate(t_device_ns: np.ndarray, nominal_hz: float, seq: np.ndarray | None = None) -> dict:
    """Sample rate on the device clock. With a sequence counter, counted samples include visible gaps (rate is not biased by loss)."""
    t = np.asarray(t_device_ns, np.int64)
    span = (len(t) - 1) if seq is None else int(np.asarray(seq)[-1] - np.asarray(seq)[0])
    gap = np.ones(len(t) - 1, bool) if seq is None else (np.diff(np.asarray(seq)) == 1)
    dt = np.diff(t)[gap] / 1e9
    rate = span / ((t[-1] - t[0]) / 1e9)
    return {"rate_hz": float(rate), "rate_error_ppm": float((rate / nominal_hz - 1) * 1e6),
            "dt_jitter_us_p95": float(np.percentile(np.abs(dt - 1 / nominal_hz), 95) * 1e6)}


def clock_audit(block_first_device_ns: np.ndarray, block_host_rx_ns: np.ndarray) -> dict:
    """Device->host offset, drift (ppm) and transport delay from per-block (device time of first sample, host receive time)."""
    cs = ClockSync()
    for d, h in zip(block_first_device_ns, block_host_rx_ns):
        cs.add(int(d), int(h))
    return cs.fit()


def loopback_latency(injected_host_ns: np.ndarray, detected_host_ns: np.ndarray) -> dict:
    """Latency from a host-commanded test event (e.g. GPIO pulse into a phantom channel) to its detection on the host."""
    lat = (np.asarray(detected_host_ns, np.int64) - np.asarray(injected_host_ns, np.int64)) / 1e9
    return {"n": int(len(lat)), "p50_s": float(np.percentile(lat, 50)), "p95_s": float(np.percentile(lat, 95)), "max_s": float(lat.max())}


def edge_times(x: np.ndarray, t_ns: np.ndarray, threshold: float, refractory_s: float = 0.05) -> np.ndarray:
    """Rising threshold crossings of |x| (first sample above threshold), with a refractory period."""
    a = np.abs(np.asarray(x, float)) > threshold
    on = np.flatnonzero(a[1:] & ~a[:-1]) + 1
    out, last = [], -np.inf
    for i in on:
        if (t_ns[i] - last) / 1e9 >= refractory_s:
            out.append(int(t_ns[i])); last = t_ns[i]
    return np.array(out, np.int64)


# ---------------------------------------------------------------- analogue performance
def band_rms(x: np.ndarray, fs: float, lo: float = 20.0, hi: float = 450.0) -> np.ndarray:
    """RMS per channel within [lo, hi] Hz (FFT mask, mean removed)."""
    x = np.atleast_2d(np.asarray(x, float).T).T
    X = np.fft.rfft(x - x.mean(0), axis=0)
    f = np.fft.rfftfreq(len(x), 1 / fs)
    m = (f >= lo) & (f <= hi)
    p = (np.abs(X[m]) ** 2).sum(0) * 2 / len(x) ** 2
    return np.sqrt(p)


def sine_response(x: np.ndarray, fs: float, f0: float, amp_in: float) -> dict:
    """Per-channel gain error, phase and inter-channel skew for a sine of known input amplitude applied to all channels."""
    x = np.asarray(x, float)
    t = np.arange(len(x)) / fs
    fits = [sine_fit(x[:, c], t, f0) for c in range(x.shape[1])]
    amp = np.array([a for a, _, _ in fits]); ph = np.array([p for _, p, _ in fits])
    rel = np.angle(np.exp(1j * (ph - ph[0])))
    resid = x - np.column_stack([a * np.sin(2 * np.pi * f0 * t + p) + c for a, p, c in fits])
    return {"gain_error_pct": ((amp / amp_in - 1) * 100).tolist(), "skew_us": (rel / (2 * np.pi * f0) * 1e6).tolist(),
            "max_abs_skew_us": float(np.abs(rel).max() / (2 * np.pi * f0) * 1e6),
            "sinad_db": (20 * np.log10(amp / np.sqrt(2) / resid.std(0))).tolist()}


def stepped_sine(segments: list[tuple[float, np.ndarray]], fs: float, amp_in: float) -> dict:
    """Magnitude response (dB, per channel) from segments recorded at stepped frequencies [(f, x_segment), ...]."""
    out = {}
    for f, seg in segments:
        t = np.arange(len(seg)) / fs
        amps = np.array([sine_fit(seg[:, c], t, f)[0] for c in range(seg.shape[1])])
        out[float(f)] = (20 * np.log10(amps / amp_in)).tolist()
    return out


def crosstalk_db(x: np.ndarray, fs: float, f0: float, driven: int) -> dict:
    t = np.arange(len(x)) / fs
    amps = np.array([sine_fit(np.asarray(x[:, c], float), t, f0)[0] for c in range(x.shape[1])])
    others = np.delete(amps, driven)
    return {"worst_db": float(20 * np.log10(others.max() / amps[driven])), "per_channel_db": (20 * np.log10(amps / amps[driven])).tolist()}


def cmrr_db(x: np.ndarray, fs: float, f0: float, cm_amp_in: float) -> list[float]:
    """Common-mode rejection per channel: common-mode sine of amplitude cm_amp_in applied to all inputs (incl. REF) vs bias."""
    t = np.arange(len(x)) / fs
    return [float(20 * np.log10(cm_amp_in / max(sine_fit(np.asarray(x[:, c], float), t, f0)[0], 1e-12))) for c in range(x.shape[1])]


def lead_off_detection(event_t_ns: np.ndarray, flag_t_ns: np.ndarray, max_delay_s: float = 1.0) -> dict:
    """Each electrode-off event must be followed by a lead-off flag within max_delay_s."""
    ev, fl = np.asarray(event_t_ns, np.int64), np.sort(np.asarray(flag_t_ns, np.int64))
    delays = []
    for e in ev:
        j = np.searchsorted(fl, e)
        delays.append((fl[j] - e) / 1e9 if j < len(fl) else np.inf)
    d = np.array(delays)
    return {"events": int(len(ev)), "detected": int((d <= max_delay_s).sum()), "max_delay_s": float(d.max()) if len(d) else 0.0}


# ---------------------------------------------------------------- synthetic bench sessions (R0, for testing the analysis)
def synthetic_bench(fs: float = 2000.0, n_ch: int = 16, seconds: float = 20.0, f0: float = 7.3, amp_uv: float = 500.0,
                    noise_uv: float = 1.0, seq_drops: tuple = (), silent_drops: tuple = (), skew_us: tuple = (),
                    clock_ppm: float = 0.0, block: int = 20, delay_ms: tuple = (2.0, 6.0), seed: int = 0) -> dict:
    """A recorded test-sine session with injected impairments.

    seq_drops: (start_sample, n) spans removed AND visible in the sequence counter; silent_drops: spans removed with the counter
    continuing as if nothing happened; skew_us: per-channel sampling delay; clock_ppm: device clock error vs host."""
    rng = np.random.default_rng(seed)
    n = int(seconds * fs)
    true_idx = np.arange(n)
    sk = np.zeros(n_ch); sk[:len(skew_us)] = np.asarray(skew_us) * 1e-6
    tt = true_idx[:, None] / fs - sk[None, :]
    x = amp_uv * np.sin(2 * np.pi * f0 * tt) + rng.normal(0, noise_uv, (n, n_ch))
    keep = np.ones(n, bool)
    for s, k in tuple(seq_drops) + tuple(silent_drops):
        keep[s:s + k] = False
    x, idx = x[keep], true_idx[keep]
    seq = idx.copy()
    for s, k in silent_drops:                                       # counter assigned after the loss: no visible gap
        seq[idx >= s + k] -= k
    t_dev = np.round(seq * 1e9 / fs).astype(np.int64)
    b_first = t_dev[::block]
    true_t = idx[::block] / fs * (1 + clock_ppm * 1e-6)              # host sees the true elapsed time of the device clock
    host = np.round((true_t + 5.0 + block / fs + rng.uniform(*delay_ms, len(b_first)) / 1e3) * 1e9).astype(np.int64)
    return {"x": x, "seq": seq, "t_device_ns": t_dev, "block_first_device_ns": b_first, "block_host_rx_ns": host, "fs": fs, "f0": f0,
            "amp_uv": amp_uv}
