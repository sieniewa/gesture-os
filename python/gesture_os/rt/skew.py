"""Inter-chip sampling offset: the two-level timing protocol (M11b, architect directive §1). Evidence level = that of the input.

Four timing layers are kept apart, because only the first is the sampling instant:

  ADC conversion timing     when each ADS1299 latches a sample (DRDY falling edge, after a conversion latency that is identical
                            for both chips at identical settings). Measured directly only with a logic analyser on DRDY1/DRDY2
                            (`drdy_analysis`); indirectly from the phase of a common test sine (`measure_run`).
  SPI readout delay         when the host clocks the sample out (CS/SCLK). Sequential reads (pieeg-core reads chip 2 after chip 1,
                            C5) delay the READ, not the conversion: read order says nothing about sampling instants. A readout
                            that does not finish before the next DRDY loses or repeats conversions (slips).
  host receive timing       when a batch reaches user space (capture batches.bin, host monotonic ns): transport jitter. Relevant
                            to the latency budget (H18, BG10), irrelevant to inter-chip skew (`host_receive_audit`).
  timestamp reconstruction  the sample timestamps used downstream: t = (seq - seq0) / fs from the per-sample sequence counter,
                            never per-frame wall clock (C8) (`timestamp_reconstruction_check`).

Simultaneous sampling is never inferred from the code path ("do not infer simultaneous sampling from sequential software
reads"): the offset is MEASURED on the bench from a common test sine on one channel of each chip.

Level 1, RAW offset: per run and per window, reported with its variation (median, p1/p99, smoothed span, slips, drift,
per-window resolution), split into a whole-sample part and a sub-sample part. A within-chip control pair (two channels of
the same chip, sampled simultaneously by design) gives the measurement floor plus analog channel mismatch.

Level 2, CONSTANT-SKEW CORRECTION: allowed only when calibrated on INDEPENDENT runs: disjoint from the evaluation runs and
from their restarts, the same exact device configuration, >= 3 restarts per rate, run medians agreeing within a spread
tolerance, slip-free and drift-free. The correction is applied to the DATA (`apply_correction`: whole-sample realignment,
plus a causal linear-interpolation fractional delay when the sub-sample part is not negligible) and the residual is
re-measured on the corrected evaluation runs. Without a valid calibration no correction is permitted and the residual is
the raw offset.

Gates (`research/m11b/bench_timing_gates.json`, PROPOSED; corrected-residual limit provisional, architect):
  BG7  raw offset: REPORT ONLY (value and variation per run).
  BG7b p99 |corrected residual| <= 50 us on every evaluation and sustained run.
  BG14 composite; every sub-check must pass: a raw offset determined (resolution, control pair), b correction validity,
       c stability across restarts and rates, d sustained acquisition, e compatibility with the timing budget (an excessive
       raw offset fails), f ADC conversion timing confirmed on DRDY edges (logic analyser) and SPI readouts without overrun.
A missing measurement is a failure with the reason "not measured", never a pass.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .bench import _smoothed_span_us

GATES_PATH = Path(__file__).resolve().parents[3] / "research/m11b/bench_timing_gates.json"


def load_timing_gates(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or GATES_PATH).read_text())


def _wrap(phi):
    return np.angle(np.exp(1j * np.asarray(phi)))


# ----------------------------------------------------------------------------- level 1: raw offset of one run
def window_offsets(x: np.ndarray, fs: float, ch_a: int, ch_b: int, f_coarse: float, f_fine: float | None = None,
                   sample_index: np.ndarray | None = None, win: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Per-window time offset of channel b relative to channel a (s; positive = b samples LATER) from a common test sine.

    Both tones (if two) are fitted jointly per window (sin/cos at each frequency + DC). The coarse tone (e.g. 7.3 Hz) is
    unambiguous over +-1/(2 f_coarse); the fine tone (e.g. 100 Hz) is ~f_fine/f_coarse times more precise and is unwrapped
    onto the coarse estimate. Rows may be missing (sample_index carries the true sample numbers)."""
    x = np.asarray(x, float)
    idx = np.arange(len(x)) if sample_index is None else np.asarray(sample_index, np.int64)
    win = win or int(round(4 * fs / f_coarse))
    freqs = [f_coarse] + ([f_fine] if f_fine else [])
    off, tmid = [], []
    for s in range(0, len(x) - win + 1, win):
        t = (idx[s:s + win] - idx[s]) / fs
        cols = []
        for f in freqs:
            cols += [np.sin(2 * np.pi * f * t), np.cos(2 * np.pi * f * t)]
        A = np.column_stack(cols + [np.ones_like(t)])
        coef, *_ = np.linalg.lstsq(A, x[s:s + win][:, [ch_a, ch_b]], rcond=None)
        ph = [np.arctan2(coef[2 * i + 1], coef[2 * i]) for i in range(len(freqs))]    # each (2,): channel a, b
        o = float(_wrap(ph[0][1] - ph[0][0]) / (2 * np.pi * f_coarse))
        if f_fine:
            of = float(_wrap(ph[1][1] - ph[1][0]) / (2 * np.pi * f_fine))
            o = of + round((o - of) * f_fine) / f_fine
        off.append(o)
        tmid.append((idx[s] + win / 2) / fs)
    return np.array(off), np.array(tmid)


def summarize_offsets(off: np.ndarray, tmid: np.ndarray, fs: float, tol_samples: float = 0.3) -> dict:
    """Variation of a per-window offset trace: robust spread, slips (steps of ~a sample period), drift, first->last change."""
    off, tmid = np.asarray(off, float), np.asarray(tmid, float)
    n = len(off)
    if n == 0:
        return {"windows": 0}
    med = float(np.median(off))
    r = {"windows": int(n), "offset_us_median": med * 1e6, "offset_us_p1": float(np.percentile(off, 1) * 1e6),
         "offset_us_p99": float(np.percentile(off, 99) * 1e6), "offset_us_std": float(np.std(off) * 1e6),
         "offset_us_span_smoothed": _smoothed_span_us(off) if n >= 2 else 0.0,
         "abs_offset_us_p99": float(np.percentile(np.abs(off), 99) * 1e6), "abs_offset_us_max": float(np.max(np.abs(off)) * 1e6),
         "whole_samples": int(round(med * fs)), "subsample_us": (med - round(med * fs) / fs) * 1e6}
    if n < 3:
        r.update(slips=0, slip_samples_est=0, resolution_us=float("nan"), median_uncertainty_us=float("nan"), drift_ppm=0.0,
                 drift_ppm_upper=float("inf"), first_last_change_us=0.0)
        return r
    d = np.diff(off)
    resid = (d - np.median(d)) * fs
    bad = np.abs(resid) > tol_samples
    mad = float(np.median(np.abs(d - np.median(d))))
    sig = 1.4826 * mad / math.sqrt(2)                                     # per-window noise (robust to slips)
    k = max(1, n // 10)
    tc = tmid - tmid.mean()
    sxx = float(np.sum(tc ** 2))
    slope = float(np.sum(tc * (off - off.mean())) / sxx) if sxx > 0 else 0.0
    slope_se = sig / math.sqrt(sxx) if sxx > 0 else float("inf")         # per-window noise -> standard error of the slope
    r.update(slips=int(np.sum(bad & ~np.r_[False, bad[:-1]])), slip_samples_est=int(np.round(np.abs(resid[bad]).sum())) if bad.any() else 0,
             resolution_us=sig * 1e6, median_uncertainty_us=1.2533 * sig / math.sqrt(n) * 1e6, drift_ppm=slope * 1e6,
             drift_ppm_upper=(abs(slope) + 2 * slope_se) * 1e6,
             first_last_change_us=float((np.median(off[-k:]) - np.median(off[:k])) * 1e6), duration_s=float(tmid[-1] - tmid[0]))
    return r


def measure_run(x: np.ndarray, fs: float, ch_a: int, ch_b: int, f_coarse: float = 7.3, f_fine: float | None = None,
                sample_index: np.ndarray | None = None, control: tuple[int, int] | None = None, keep_trace: bool = False) -> dict:
    """Level-1 measurement of one run: chip-B test channel vs chip-A test channel, plus the within-chip control pair."""
    off, tm = window_offsets(x, fs, ch_a, ch_b, f_coarse, f_fine, sample_index)
    r = summarize_offsets(off, tm, fs)
    r.update(rate_hz=float(fs), f_coarse=f_coarse, f_fine=f_fine, pair=[int(ch_a), int(ch_b)])
    if control is not None:
        oc, tc = window_offsets(x, fs, control[0], control[1], f_coarse, f_fine, sample_index)
        c = summarize_offsets(oc, tc, fs)
        r["control"] = {"pair": [int(control[0]), int(control[1])], "offset_us_median": c["offset_us_median"],
                        "resolution_us": c.get("resolution_us")}
    if keep_trace:
        r["trace"] = {"offsets_s": off, "tmid_s": tm}
    return r


# ----------------------------------------------------------------------------- level 2: correction
def correction_from_constant(constant_s: float, fs: float, integer_only_tol_us: float) -> dict:
    """Whole-sample realignment if the sub-sample part is within tolerance, else whole + causal linear-interpolation fraction."""
    q = constant_s * fs
    if abs(constant_s - round(q) / fs) * 1e6 <= integer_only_tol_us:
        n, f, mode = int(round(q)), 0.0, "whole_samples"
    else:
        n, f, mode = int(math.floor(q)), float(q - math.floor(q)), "whole_plus_linear_fraction"
    return {"constant_us": constant_s * 1e6, "mode": mode, "shift_samples": n, "fraction": f,
            "applied_shift_us": (n + f) / fs * 1e6,
            "added_latency_s": max(0, -n) / fs + (1 / fs if (n < 0 and f > 0) else 0.0)}


def common_mode_residual(tau_s: float, f_hz: float) -> float:
    """Amplitude of v(t) - v(t - tau) relative to v for a common-mode sine: 2 |sin(pi f tau)| (~ 2 pi f tau when small). This is
    how much of a common signal survives in a bipolar derived in software from channels on chips sampling tau apart."""
    return float(2 * abs(math.sin(math.pi * f_hz * tau_s)))


def interpolation_gain(fraction: float, f_hz: float, fs: float) -> float:
    """|H| of the linear-interpolation fractional delay at f_hz (1 = no attenuation)."""
    w = 2 * np.pi * f_hz / fs
    return float(abs((1 - fraction) + fraction * np.exp(-1j * w)))


def apply_correction(x: np.ndarray, chip_b_cols, corr: dict, sample_index: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Shift chip-B columns onto chip-A sampling instants: x_B at sample position k - (n + f), i.e. (1-f) B[k-n] + f B[k-n-1].

    Uses the sequence numbers, so a visible gap never pairs the wrong samples: rows whose source samples are missing become NaN
    (returned mask False). Causal (uses only earlier chip-B samples) whenever the shift is >= 0."""
    x = np.asarray(x, float)
    idx = np.arange(len(x)) if sample_index is None else np.asarray(sample_index, np.int64)
    cols = list(chip_b_cols)
    n, f = corr["shift_samples"], corr["fraction"]

    def take(src):
        p = np.clip(np.searchsorted(idx, src), 0, len(idx) - 1)
        return p, idx[p] == src

    p0, ok0 = take(idx - n)
    xc = x.copy()
    if f > 0:
        p1, ok1 = take(idx - n - 1)
        ok = ok0 & ok1
        xc[:, cols] = (1 - f) * x[p0][:, cols] + f * x[p1][:, cols]
    else:
        ok = ok0
        xc[:, cols] = x[p0][:, cols]
    xc[~ok] = np.nan
    return xc, ok


# ----------------------------------------------------------------------------- runs, calibration, evaluation
@dataclass
class TimingRun:
    run_id: str
    config_id: str                  # exact device configuration (board revision, firmware/library versions, channels, gain, rate)
    rate_hz: float
    restart: str                    # acquisition restart / power-cycle identifier
    role: str                       # "calibration" | "evaluation" | "sustained"
    x: np.ndarray                   # (n, channels) samples
    ch_a: int                       # test-tone channel on chip A
    ch_b: int                       # test-tone channel on chip B
    chip_b_cols: list               # every column read from chip B (corrected together)
    control: tuple | None           # two channels of chip A (within-chip control pair)
    f_coarse: float = 7.3
    f_fine: float | None = None
    sample_index: np.ndarray | None = None
    note: str = ""
    _m: dict = field(default=None, repr=False)

    def measurement(self) -> dict:
        if self._m is None:
            self._m = measure_run(self.x, self.rate_hz, self.ch_a, self.ch_b, self.f_coarse, self.f_fine, self.sample_index, self.control)
            self._m["duration_s_total"] = len(self.x) / self.rate_hz
        return self._m


def calibrate(runs: list[TimingRun], G: dict) -> dict:
    """Per rate: constant skew = median of the calibration-run medians, valid only if the protocol conditions hold."""
    tol = G["tolerances"]
    P = G["protocol"]["calibration"]
    out = {}
    for rate in sorted({r.rate_hz for r in runs if r.role == "calibration"}):
        cal = [r for r in runs if r.role == "calibration" and r.rate_hz == rate]
        ms = [r.measurement() for r in cal]
        med = np.array([m["offset_us_median"] for m in ms])
        c_us = float(np.median(med))
        checks = {
            "restarts": {"value": len({r.restart for r in cal}), "limit": P["min_restarts_per_rate"],
                         "pass": len({r.restart for r in cal}) >= P["min_restarts_per_rate"]},
            "min_duration": {"value": float(min(m["duration_s_total"] for m in ms)), "limit": P["min_duration_s"],
                             "pass": all(m["duration_s_total"] >= P["min_duration_s"] for m in ms)},
            "spread_of_run_medians": {"value": float(np.ptp(med)), "limit": tol["calibration_spread_us"],
                                      "pass": bool(np.ptp(med) <= tol["calibration_spread_us"])},
            "slip_free": {"value": int(sum(m["slips"] for m in ms)), "limit": 0, "pass": all(m["slips"] == 0 for m in ms)},
            "within_run_span": {"value": float(max(m["offset_us_span_smoothed"] for m in ms)), "limit": tol["within_run_span_us"],
                                "pass": all(m["offset_us_span_smoothed"] <= tol["within_run_span_us"] for m in ms)},
            "single_config": {"value": sorted({r.config_id for r in cal}), "pass": len({r.config_id for r in cal}) == 1},
        }
        valid = all(v["pass"] for v in checks.values())
        corr = correction_from_constant(c_us * 1e-6, rate, tol["integer_only_tol_us"])
        out[rate] = {"rate_hz": rate, "constant_us": c_us, "run_medians_us": med.tolist(), "run_ids": [r.run_id for r in cal],
                     "restarts": sorted({r.restart for r in cal}), "config_id": cal[0].config_id, "checks": checks, "valid": valid,
                     "correction": corr if valid else None,
                     "whole_samples": int(round(c_us * 1e-6 * rate)), "subsample_us": c_us - round(c_us * 1e-6 * rate) / rate * 1e6}
    return out


def _residual(run: TimingRun, cal: dict) -> dict:
    """Corrected residual of one run (re-measured on the corrected data); the raw offset when no valid calibration exists."""
    c = cal.get(run.rate_hz)
    if not c or not c["valid"]:
        m = run.measurement()
        return {"corrected": False, "why": (c or {}).get("blocked_by") or "no valid independent calibration for this rate: correction not permitted",
                "abs_us_p99": m["abs_offset_us_p99"], "abs_us_max": m["abs_offset_us_max"], "median_us": m["offset_us_median"]}
    xc, ok = apply_correction(run.x, run.chip_b_cols, c["correction"], run.sample_index)
    idx = np.arange(len(run.x)) if run.sample_index is None else np.asarray(run.sample_index)
    off, tm = window_offsets(xc[ok], run.rate_hz, run.ch_a, run.ch_b, run.f_coarse, run.f_fine, idx[ok])
    s = summarize_offsets(off, tm, run.rate_hz)
    return {"corrected": True, "correction": c["correction"], "rows_dropped": int((~ok).sum()), "abs_us_p99": s["abs_offset_us_p99"],
            "abs_us_max": s["abs_offset_us_max"], "median_us": s["offset_us_median"], "span_us": s["offset_us_span_smoothed"]}


def drdy_analysis(drdy_a_ns, drdy_b_ns, fs: float, cs_a_ns=None, cs_b_ns=None) -> dict:
    """ADC conversion timing and SPI readout from a logic-analyser record (one common time base).

    Conversion offset: for each chip-B DRDY falling edge, the time since the nearest chip-A edge, wrapped to (-T/2, T/2].
    Readout (cs_*_ns = (CS falling = transfer start, CS rising = transfer end) arrays): a transfer services the last DRDY edge
    before it starts; latency = transfer end - that edge; OVERRUN = the transfer ends after the chip's next DRDY edge (the data
    register changed during the read); MISSED = a DRDY edge with no transfer started before the next edge (conversion lost)."""
    a, b = np.asarray(drdy_a_ns, np.int64), np.asarray(drdy_b_ns, np.int64)
    T = 1e9 / fs
    p = np.clip(np.searchsorted(a, b), 1, len(a) - 1)
    near = np.where(np.abs(b - a[p - 1]) <= np.abs(b - a[p]), a[p - 1], a[p])
    d = (b - near).astype(float)
    d = (d + T / 2) % T - T / 2
    out = {"edges": [int(len(a)), int(len(b))], "conversion_offset_us_median": float(np.median(d) / 1e3),
           "conversion_offset_us_p1": float(np.percentile(d, 1) / 1e3), "conversion_offset_us_p99": float(np.percentile(d, 99) / 1e3),
           "conversion_offset_us_span": float((np.percentile(d, 99) - np.percentile(d, 1)) / 1e3),
           "period_error_ppm": [float((np.median(np.diff(e)) / T - 1) * 1e6) for e in (a, b)],
           "period_jitter_us_p99": [float(np.percentile(np.abs(np.diff(e) - np.median(np.diff(e))), 99) / 1e3) for e in (a, b)]}
    rd = {}
    for name, e, cs in (("a", a, cs_a_ns), ("b", b, cs_b_ns)):
        if cs is None:
            continue
        st, en = (np.asarray(v, np.int64) for v in cs)
        q = np.searchsorted(e, st, side="right") - 1                       # serviced edge: last DRDY before the transfer starts
        okq = (q >= 0) & (q < len(e) - 1)
        q, st, en = q[okq], st[okq], en[okq]
        lat = (en - e[q]).astype(float)
        serviced = np.unique(q)
        span = np.arange(serviced.min(), serviced.max() + 1) if len(serviced) else np.array([], int)
        rd[name] = {"transfers": int(len(q)), "latency_us_p50": float(np.percentile(lat, 50) / 1e3) if len(lat) else None,
                    "latency_us_max": float(lat.max() / 1e3) if len(lat) else None,
                    "overruns": int(np.sum(en > e[q + 1])), "missed_conversions": int(len(span) - len(serviced)),
                    "repeated_reads": int(len(q) - len(serviced))}
    out["readout"] = rd
    return out


def host_receive_audit(batch_first_seq, batch_n, host_rx_ns, fs: float, bin_s: float = 10.0) -> dict:
    """Host receive timing of capture batches against the sequence-reconstructed sample timeline (not a skew measure).

    delay_k = host receive time - reconstructed time of the batch's last sample; the constant part (unknown clock offset plus
    fixed transport delay) and drift are removed with a lower envelope (minimum per bin, linear fit). The remaining EXCESS is
    host-side jitter. The fixed transport delay itself needs the loopback test (T8, BG10)."""
    first = np.asarray(batch_first_seq, np.int64)
    last = first + np.asarray(batch_n, np.int64) - 1
    h = np.asarray(host_rx_ns, np.int64)
    t_rec = (last - first[0]) / fs                                          # s
    dly = (h - h[0]) / 1e9 - t_rec
    bins = np.floor(t_rec / bin_s).astype(int)
    env_t, env_d = [], []
    for b in np.unique(bins):
        m = bins == b
        j = np.argmin(dly[m])
        env_t.append(t_rec[m][j]); env_d.append(dly[m][j])
    env_t, env_d = np.array(env_t), np.array(env_d)
    slope, icpt = (np.polyfit(env_t, env_d, 1) if len(env_t) >= 2 else (0.0, env_d[0]))
    exc = dly - (icpt + slope * t_rec)
    gaps = np.diff(h) / 1e6
    return {"batches": int(len(h)), "frames_per_batch_median": float(np.median(batch_n)), "frames_per_batch_max": int(np.max(batch_n)),
            "excess_ms_p50": float(np.percentile(exc, 50) * 1e3), "excess_ms_p99": float(np.percentile(exc, 99) * 1e3),
            "excess_ms_max": float(exc.max() * 1e3), "max_gap_between_batches_ms": float(gaps.max()) if len(gaps) else 0.0,
            "host_vs_device_rate_ppm": float(slope * 1e6)}


def timestamp_reconstruction_check(t_device_ns, seq, fs: float, tol_ns: int = 1) -> dict:
    """Downstream sample timestamps must be (seq - seq0) / fs (C8): never per-frame wall clock, monotonic, gaps visible."""
    t, s = np.asarray(t_device_ns, np.int64), np.asarray(seq, np.int64)
    expect = np.round((s - s[0]) * 1e9 / fs).astype(np.int64)
    dev = np.abs(t - t[0] - expect)
    return {"samples": int(len(t)), "max_deviation_ns": int(dev.max()), "monotonic": bool(np.all(np.diff(t) > 0)),
            "sequence_reconstructed": bool(dev.max() <= tol_ns)}


def evaluate_timing(runs: list[TimingRun], G: dict | None = None, loopback_p95_s: float | None = None,
                    drdy: dict | None = None, rates: list | None = None, correction_permitted: bool = True,
                    correction_block_reason: str | None = None) -> dict:
    """BG7 (report), BG7b and BG14 (composite) from calibration, evaluation and sustained runs of ONE device configuration.

    drdy: {rate_hz: drdy_analysis(...) result} from a logic-analyser record (BG14f); loopback_p95_s: T8 result (BG10).
    correction_permitted=False (M12: synchronization architecture not verified, `sync.evaluate_sequence`) blocks every
    correction: calibrations are still computed and reported (`valid_protocol`), but none is valid for correction, so BG7b is
    evaluated on the raw offset and BG14b fails. The default (True) is the M11b behaviour, unchanged."""
    G = G or load_timing_gates()
    tol, P = G["tolerances"], G["protocol"]
    rates = sorted(rates or P["rates_hz"])
    cal = calibrate(runs, G)
    if not correction_permitted:
        for c in cal.values():
            c["valid_protocol"], c["valid"], c["correction"] = c["valid"], False, None
            c["blocked_by"] = correction_block_reason or "synchronization architecture not verified: correction not permitted"
    ev = [r for r in runs if r.role in ("evaluation", "sustained")]
    allr = runs
    rep = {"status": G["status"], "configs": sorted({r.config_id for r in allr}), "calibration": {}, "runs": {}}
    for rate, c in cal.items():
        rep["calibration"][str(int(rate))] = c
    # ---- BG7 (report only) and per-run results
    for r in allr:
        m = r.measurement()
        rep["runs"][r.run_id] = {"role": r.role, "rate_hz": r.rate_hz, "restart": r.restart, "config_id": r.config_id, "note": r.note,
                                 "raw": {k: v for k, v in m.items() if k != "trace"}}
    res = {r.run_id: _residual(r, cal) for r in ev}
    for k, v in res.items():
        rep["runs"][k]["residual"] = v
    rep["BG7"] = {"gate": "BG7-raw-offset", "kind": "report", "pass": None,
                  "per_run": {r.run_id: {"median_us": r.measurement()["offset_us_median"], "p1_us": r.measurement()["offset_us_p1"],
                                         "p99_us": r.measurement()["offset_us_p99"], "span_us": r.measurement()["offset_us_span_smoothed"],
                                         "whole_samples": r.measurement()["whole_samples"], "subsample_us": r.measurement()["subsample_us"]}
                              for r in allr}}
    # ---- BG7b
    lim = G["gates"]["BG7b"]["limit_us"]
    worst = max((v["abs_us_p99"] for v in res.values()), default=None)
    rep["BG7b"] = {"gate": "BG7b-corrected-residual", "metric": "p99 |corrected residual| per evaluation/sustained run", "limit_us": lim,
                   "value_us": worst, "per_run": {k: v["abs_us_p99"] for k, v in res.items()},
                   "corrected": all(v["corrected"] for v in res.values()) if res else False,
                   "pass": bool(res) and worst <= lim and all(v["corrected"] or v["abs_us_p99"] <= lim for v in res.values()),
                   "why": None if res else "not measured: no evaluation runs"}
    # ---- BG14 sub-checks
    sub = {}
    ms = {r.run_id: r.measurement() for r in allr}
    res_ok = [m.get("resolution_us", float("inf")) <= tol["resolution_us"] for m in ms.values()]
    ctrl = [m.get("control") for m in ms.values()]
    sub["a_raw_offset_determined"] = {
        "pass": bool(allr) and all(res_ok) and all(c is not None and abs(c["offset_us_median"]) <= tol["control_pair_us"] for c in ctrl)
        and all(m["windows"] >= P["min_windows"] for m in ms.values()),
        "resolution_us_worst": max((m.get("resolution_us", float("nan")) for m in ms.values()), default=None),
        "control_pair_us_worst": max((abs(c["offset_us_median"]) for c in ctrl if c), default=None),
        "missing_control": [k for k, m in ms.items() if m.get("control") is None]}
    disjoint_ids = not ({r.run_id for r in allr if r.role == "calibration"} & {r.run_id for r in ev})
    disjoint_restarts = not ({r.restart for r in allr if r.role == "calibration"} & {r.restart for r in ev})
    per_rate_eval = {rate: len({r.restart for r in ev if r.role == "evaluation" and r.rate_hz == rate}) for rate in rates}
    sub["b_correction_validity"] = {
        "pass": bool(allr) and disjoint_ids and disjoint_restarts and len({r.config_id for r in allr}) == 1
        and all(rate in cal and cal[rate]["valid"] for rate in rates)
        and all(n >= P["evaluation"]["min_restarts_per_rate"] for n in per_rate_eval.values()),
        "calibration_valid_per_rate": {str(int(r)): bool(r in cal and cal[r]["valid"]) for r in rates},
        "calibration_disjoint_from_evaluation": {"run_ids": disjoint_ids, "restarts": disjoint_restarts},
        "single_device_config": len({r.config_id for r in allr}) == 1, "evaluation_restarts_per_rate": {str(int(k)): v for k, v in per_rate_eval.items()}}
    dev = {r.run_id: abs(ms[r.run_id]["offset_us_median"] - cal[r.rate_hz]["constant_us"]) for r in ev if r.rate_hz in cal}
    xr = {str(int(rate)): {"whole_samples": cal[rate]["whole_samples"], "subsample_us": cal[rate]["subsample_us"]} for rate in rates if rate in cal}
    sub_spread = [v["subsample_us"] for v in xr.values()]
    sub["c_stability_restarts_rates"] = {
        "pass": bool(ev) and all(r.rate_hz in cal for r in ev) and all(v <= tol["calibration_spread_us"] for v in dev.values())
        and all(m["slips"] == 0 for m in ms.values()) and all(rate in cal for rate in rates),
        "eval_median_minus_constant_us": dev, "slips_total": int(sum(m["slips"] for m in ms.values())),
        "rate_decomposition": xr,
        "subsample_part_consistent_across_rates": bool(len(sub_spread) < 2 or np.ptp(sub_spread) <= tol["calibration_spread_us"]),
        "note": "a per-rate correction is permitted; an inconsistent sub-sample part across rates is reported, not failed"}
    sus = [r for r in allr if r.role == "sustained"]
    sus_rates = {r.rate_hz for r in sus if ms[r.run_id]["duration_s_total"] >= P["sustained"]["min_duration_s"]}
    # projected offset change over the longest session, from the UPPER bound of |drift| (|slope| + 2 SE): a short or noisy run
    # cannot demonstrate stability over a long session
    proj = {r.run_id: ms[r.run_id]["drift_ppm_upper"] * 1e-6 * P["sustained"]["max_session_s"] * 1e6 for r in sus}
    sub["d_sustained"] = {
        "pass": bool(sus) and all(rate in sus_rates for rate in rates)
        and all(ms[r.run_id]["slips"] == 0 and abs(ms[r.run_id]["first_last_change_us"]) <= tol["sustained_change_us"]
                and ms[r.run_id]["offset_us_span_smoothed"] <= tol["within_run_span_us"] and proj[r.run_id] <= tol["sustained_change_us"]
                and res[r.run_id]["abs_us_p99"] <= lim for r in sus),
        "runs": {r.run_id: {"duration_s": ms[r.run_id]["duration_s_total"], "slips": ms[r.run_id]["slips"],
                            "first_last_change_us": ms[r.run_id]["first_last_change_us"], "span_us": ms[r.run_id]["offset_us_span_smoothed"],
                            "drift_ppm": ms[r.run_id]["drift_ppm"], "drift_ppm_upper": ms[r.run_id]["drift_ppm_upper"],
                            "projected_change_over_max_session_us": proj[r.run_id],
                            "corrected_p99_us": res[r.run_id]["abs_us_p99"]} for r in sus},
        "rates_with_long_enough_run": sorted(sus_rates), "why": None if sus else "not measured: no sustained run"}
    excessive = {r.run_id: abs(ms[r.run_id]["offset_us_median"]) * 1e-6 * r.rate_hz for r in allr}
    align_lat = max((c["correction"]["added_latency_s"] for c in cal.values() if c["valid"]), default=0.0)
    B = G["budget"]
    worst_res = worst if worst is not None else float("nan")
    bip = {f"{f:g}_hz": common_mode_residual(worst_res * 1e-6, f) for f in B["bipolar_error_frequencies_hz"]}
    gain = {}
    for rate, c in cal.items():
        if c["valid"] and c["correction"]["fraction"] > 0:
            gain[str(int(rate))] = {f"{f:g}_hz": interpolation_gain(c["correction"]["fraction"], f, rate) for f in B["bipolar_error_frequencies_hz"]}
    mg = B.get("min_interpolation_gain")
    gain_ok = mg is None or all(interpolation_gain(c["correction"]["fraction"], mg["f_hz"], rate) >= mg["gain"]
                                for rate, c in cal.items() if c["valid"] and c["correction"]["fraction"] > 0)
    tot = None if loopback_p95_s is None else loopback_p95_s + align_lat
    sub["e_timing_budget"] = {
        "pass": bool(allr) and all(v <= tol["max_raw_offset_samples"] for v in excessive.values()) and tot is not None
        and tot <= B["acquisition_transport_s"] and align_lat <= B["alignment_latency_s"] and gain_ok,
        "fractional_correction_gain_ok": gain_ok,
        "raw_offset_samples_worst": max(excessive.values(), default=None), "raw_offset_limit_samples": tol["max_raw_offset_samples"],
        "alignment_latency_s": align_lat, "loopback_p95_s": loopback_p95_s,
        "acquisition_transport_s": tot, "acquisition_transport_limit_s": B["acquisition_transport_s"],
        "cross_chip_bipolar_common_mode_residual_at_bg7b": bip, "fractional_interpolation_gain": gain,
        "why": None if loopback_p95_s is not None else "not measured: loopback latency (T8, BG10) missing"}
    dr = drdy or {}
    dch = {}
    for rate in rates:
        d = dr.get(rate) or dr.get(str(int(rate)))
        if d is None or rate not in cal:
            dch[str(int(rate))] = {"pass": False, "why": "not measured: no logic-analyser DRDY record" if d is None else "no calibration"}
            continue
        c_us = cal[rate]["constant_us"]
        T_us = 1e6 / rate
        n = round((c_us - d["conversion_offset_us_median"]) / T_us)
        mismatch = c_us - d["conversion_offset_us_median"] - n * T_us
        ovr = sum(v["overruns"] + v["missed_conversions"] + v["repeated_reads"] for v in d.get("readout", {}).values())
        dch[str(int(rate))] = {"paired_whole_samples": int(n), "phase_minus_drdy_us": float(mismatch), "readout_overruns": int(ovr),
                               "conversion_offset_span_us": d["conversion_offset_us_span"],
                               "readout_measured": sorted(d.get("readout", {}).keys()),
                               "pass": abs(mismatch) <= tol["drdy_consistency_us"] and ovr == 0 and len(d.get("readout", {})) == 2
                               and d["conversion_offset_us_span"] <= tol["within_run_span_us"]}
    sub["f_adc_conversion_timing"] = {"pass": all(v["pass"] for v in dch.values()) and bool(dch), "per_rate": dch,
                                      "note": "phase-measured constant = whole samples paired by the read order + DRDY conversion offset "
                                              "+ analog channel mismatch; the mismatch must stay within tolerance"}
    rep["BG14"] = {"gate": "BG14-timing-validity", "subchecks": sub, "pass": all(v["pass"] for v in sub.values()),
                   "failed": [k for k, v in sub.items() if not v["pass"]]}
    rep["bench_timing_pass"] = bool(rep["BG7b"]["pass"] and rep["BG14"]["pass"])
    return rep


def parse_transitions_csv(path: str | Path, mapping: dict) -> dict:
    """Logic-analyser transitions CSV (first column time in s, one column per probed signal; Saleae Logic 2 / sigrok style)
    -> {"drdy_a_ns", "drdy_b_ns", "cs_a_ns", "cs_b_ns"}: DRDY falling edges; CS (start, end) = (falling, rising) edge arrays.
    mapping: {"DRDY1": "<column>", "DRDY2": ..., "CS1": ..., "CS2": ...} (CS optional)."""
    import csv
    with open(path, newline="") as fh:
        rows = list(csv.reader(fh))
    head, data = rows[0], rows[1:]
    t = np.array([float(r[0]) for r in data])
    col = {h.strip(): i for i, h in enumerate(head)}

    def edges(sig, falling):
        v = np.array([int(float(r[col[mapping[sig]]])) for r in data])
        k = np.flatnonzero((v[1:] < v[:-1]) if falling else (v[1:] > v[:-1])) + 1
        return np.round(t[k] * 1e9).astype(np.int64)

    out = {"drdy_a_ns": edges("DRDY1", True), "drdy_b_ns": edges("DRDY2", True)}
    for sig, k in (("CS1", "cs_a_ns"), ("CS2", "cs_b_ns")):
        if sig not in mapping:
            out[k] = None
            continue
        st, en = edges(sig, True), edges(sig, False)                      # CS active low: falling = start, rising = end
        en = en[np.searchsorted(en, st[0]):] if len(st) else en
        n = min(len(st), len(en))
        out[k] = (st[:n], en[:n])
    return out
