"""Synchronization-architecture prerequisite for inter-chip timing (architect directive M12 §2) and logic-analyser
resolvability (§1). Evidence level = that of the input; every simulation helper here is R0.

Why a prerequisite: the M11b two-level protocol (`skew.py`) can calibrate and remove a CONSTANT inter-chip skew. A constant
skew exists only if the two ADS1299 convert on a common (shared or locked) clock AND their conversion phase is reproducible
across acquisition restarts. Neither follows from the software: pieeg-core reads chip 2 after chip 1 (C5), but sequential SPI
readout does not mean sequential, or simultaneous, ADC acquisition. Both properties are MEASURED here on DRDY edges recorded
by a verified logic analyser (one time base for every channel, so the analyser's own crystal error cancels in the relative
frequency):

  step 1  clock relation    relative DRDY frequency of chip B vs chip A per record (`clock_relation`)
  step 2  START and DRDY    conversion phase across restarts (`start_relation`), START opcode timing decoded from SPI
                            (`decode_spi`, `start_opcode_analysis`) and the START pin state when it is probed
  step 3  conversion and readout timing (skew.drdy_analysis, M11b)
  steps 4-8 the M11b gates (BG14a-f, BG7b) inside `evaluate_sequence`, with the correction blocked unless steps 1, 2 pass

`evaluate_sequence` reports the eight steps of the directive in order. The raw offset (BG7) is always reported; a correction
is applied to the data only when the architecture is SYNCHRONIZED. Channel scope (`acquisition_scope`) labels a single-chip
8-channel experiment REDUCED_SCOPE_8CH: inter-chip timing is not applicable to it and it never counts towards the 12- or
16-channel acquisition requirement (H3).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

from . import skew as K

SPEC_PATH = Path(__file__).resolve().parents[3] / "research/m12/timing_sequence.json"

VERDICTS = ("SYNCHRONIZED", "COMMON_CLOCK_PHASE_VARIES", "SEPARATE_CLOCKS", "INDETERMINATE", "NOT_MEASURED")
STEP_STATUSES = ("PASS", "FAIL", "NOT_MEASURED", "BLOCKED", "NOT_APPLICABLE")
ADS1299_START = 0x08


def load_sequence_spec(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or SPEC_PATH).read_text())


# ============================================================================ logic-analyser records
def transitions_from_csv(path: str | Path, mapping: dict) -> dict:
    """Transitions CSV (first column time in s, then one column per probed signal; Saleae Logic 2 / sigrok style) ->
    {"t_ns": row times, <signal>: level after each row (int8)} for every signal in mapping {signal: column}."""
    with open(path, newline="") as fh:
        rows = list(csv.reader(fh))
    head, data = [h.strip() for h in rows[0]], rows[1:]
    col = {h: i for i, h in enumerate(head)}
    out = {"t_ns": np.round(np.array([float(r[0]) for r in data]) * 1e9).astype(np.int64)}
    for sig, c in mapping.items():
        out[sig] = np.array([int(float(r[col[c]])) for r in data], np.int8)
    return out


def edges(t_ns, v, falling: bool) -> np.ndarray:
    v = np.asarray(v)
    k = np.flatnonzero((v[1:] < v[:-1]) if falling else (v[1:] > v[:-1])) + 1
    return np.asarray(t_ns, np.int64)[k]


def cs_windows(t_ns, cs) -> tuple[np.ndarray, np.ndarray]:
    """Active-low chip select: (start = falling, end = next rising) edge arrays."""
    st, en = edges(t_ns, cs, True), edges(t_ns, cs, False)
    en = en[np.searchsorted(en, st[0]):] if len(st) else en
    n = min(len(st), len(en))
    return st[:n], en[:n]


def pin_summary(t_ns, v) -> dict:
    """State of a probed control pin (e.g. START) over a record: static level or its edges."""
    v = np.asarray(v)
    ch = np.flatnonzero(v[1:] != v[:-1]) + 1
    return {"transitions": int(len(ch)), "static": bool(len(ch) == 0), "initial_level": int(v[0]), "final_level": int(v[-1]),
            "rising_ns": edges(t_ns, v, False)[:16].tolist(), "falling_ns": edges(t_ns, v, True)[:16].tolist()}


def decode_spi(t_ns, cs, sclk, mosi, miso=None, cpol: int = 0, cpha: int = 1) -> list[dict]:
    """Decode SPI transfers from aligned transition rows (all signals sampled on one time base).

    Bits are taken at the sampling edge (CPHA 0: leading edge; CPHA 1: trailing edge; leading = rising for CPOL 0), MSB first.
    A bit is AMBIGUOUS when its data line changed in the same analyser sample as the sampling edge: the analyser was too
    coarse to resolve setup time, so the decoded value cannot be trusted (a resolvability indicator, not a decode error by
    itself). ADS1299 / PiEEG: mode 1 (CPOL 0, CPHA 1)."""
    t = np.asarray(t_ns, np.int64)
    sclk, mosi = np.asarray(sclk), np.asarray(mosi)
    miso = None if miso is None else np.asarray(miso)
    sample_rising = (cpol == 0) == (cpha == 0)
    se = np.flatnonzero((sclk[1:] > sclk[:-1]) if sample_rising else (sclk[1:] < sclk[:-1])) + 1
    st, en = cs_windows(t, cs)
    out = []
    for a, b in zip(st, en):
        k = se[(t[se] > a) & (t[se] < b)]
        res = {"t_start_ns": int(a), "t_end_ns": int(b), "bits": int(len(k)), "incomplete_bits": int(len(k) % 8)}
        for name, line in (("mosi", mosi), ("miso", miso)):
            if line is None:
                continue
            bits = line[k].astype(int)
            amb = int(np.sum(line[k] != line[k - 1]))
            by = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits) - 7, 8)]
            res[name] = by
            res[f"{name}_ambiguous_bits"] = amb
        out.append(res)
    return out


def start_opcode_times(transfers: list[dict], opcode: int = ADS1299_START) -> list[int]:
    """CS-start times of single-byte transfers carrying the opcode (pieeg-core sends each command as its own transfer)."""
    return [tr["t_start_ns"] for tr in transfers if tr.get("mosi") == [opcode]]


# ============================================================================ step 1: clock relation
def _fit_period(e_ns: np.ndarray) -> dict:
    e = np.asarray(e_ns, np.float64)
    d = np.diff(e)
    med = float(np.median(d))
    good = (d > 0.5 * med) & (d < 1.5 * med)
    # mean of single-period intervals (telescopes to an end-to-end estimate): the median of analyser-quantized intervals is
    # off by up to one analyser sample, which would mis-index edges after ~T / (2 q) periods
    T0 = float(np.mean(d[good]))
    k = np.concatenate([[0.0], np.cumsum(np.maximum(np.round(d / T0), 1.0))])   # edge index; a missing edge advances it by 2
    kc = k - k.mean()
    T = float(np.sum(kc * (e - e.mean())) / np.sum(kc * kc))
    r = e - e.mean() - T * kc
    dof = max(len(e) - 2, 1)
    sig = float(np.sqrt(np.sum(r * r) / dof))
    return {"T_ns": T, "se_T_ns": sig / float(np.sqrt(np.sum(kc * kc))), "resid_ns_rms": sig, "edges": int(len(e)),
            "missing_edges": int(k[-1] + 1 - len(e)), "duration_s": float((e[-1] - e[0]) / 1e9)}


def clock_relation(drdy_a_ns, drdy_b_ns, fs: float, spec: dict | None = None) -> dict:
    """Relative conversion-clock frequency of chip B vs chip A from one logic-analyser record (one time base).

    COMMON_CLOCK if the UPPER bound (|rel| + 3 SE) projected over max_session_s stays within sustained_change_us: no drift
    could exceed the M11b tolerance in the longest session. SEPARATE_CLOCKS if even the LOWER bound exceeds it. A record
    shorter than min_record_s or with fewer than min_edges edges is INDETERMINATE. A measured common clock is consistent with
    a shared or locked clock; it is not documentation of the wiring (asked of the supplier)."""
    S = (spec or load_sequence_spec())["tolerances"]
    fa, fb = _fit_period(drdy_a_ns), _fit_period(drdy_b_ns)
    rel = fa["T_ns"] / fb["T_ns"] - 1.0                       # relative FREQUENCY f_B / f_A - 1
    se = math.hypot(fb["se_T_ns"] / fb["T_ns"], fa["se_T_ns"] / fa["T_ns"])
    proj = lambda r: abs(r) * S["max_session_s"] * 1e6           # noqa: E731  (us of offset change over the session)
    upper, lower = proj(abs(rel) + 3 * se), proj(max(abs(rel) - 3 * se, 0.0))
    short = min(fa["duration_s"], fb["duration_s"]) < S["min_record_s"] or min(fa["edges"], fb["edges"]) < S["min_edges"]
    if short:
        cls, why = "INDETERMINATE", f"record shorter than {S['min_record_s']:g} s or fewer than {S['min_edges']} edges"
    elif upper <= S["sustained_change_us"]:
        cls, why = "COMMON_CLOCK", "relative frequency indistinguishable from zero at the drift tolerance"
    elif lower > S["sustained_change_us"]:
        cls, why = "SEPARATE_CLOCKS", "relative frequency differs from zero beyond the drift tolerance"
    else:
        cls, why = "INDETERMINATE", "uncertainty straddles the drift tolerance (longer record or finer analyser needed)"
    T_nom = 1e9 / fs
    return {"class": cls, "why": why, "relative_ppm": rel * 1e6, "relative_ppm_se": se * 1e6,
            "projected_change_us_upper": upper, "projected_change_us_lower": lower, "limit_us": S["sustained_change_us"],
            "max_session_s": S["max_session_s"],
            "absolute_period_error_ppm": [(f["T_ns"] / T_nom - 1) * 1e6 for f in (fa, fb)],
            "absolute_note": "absolute errors include the analyser's own time-base error (report only); the relative value does not",
            "chip_a": fa, "chip_b": fb}


# ============================================================================ step 2: START and DRDY
def conversion_phase_us(drdy_a_ns, drdy_b_ns, fs: float) -> float:
    """Circular-median conversion phase of chip B relative to chip A in [0, T) us (DRDY falling edges)."""
    T = 1e9 / fs
    a, b = np.asarray(drdy_a_ns, np.int64), np.asarray(drdy_b_ns, np.int64)
    p = np.clip(np.searchsorted(a, b, side="right") - 1, 0, len(a) - 1)
    d = ((b - a[p]).astype(float)) % T
    z = np.exp(2j * np.pi * d / T)
    mu = np.angle(np.mean(z))
    dev = np.angle(z * np.exp(-1j * mu))                          # robust centre: median deviation around the mean direction
    c = (mu + float(np.median(dev))) * T / (2 * np.pi)
    return float((c % T) / 1e3)


def start_relation(phases_us: dict, fs: float, spec: dict | None = None) -> dict:
    """Conversion phase per restart {restart: phase_us in [0, T)}: DETERMINISTIC if the circular spread across >= min
    restarts is within start_phase_spread_us; VARIES_PER_RESTART otherwise."""
    S = (spec or load_sequence_spec())["tolerances"]
    T_us = 1e6 / fs
    if len(phases_us) < S["min_restarts_per_rate"]:
        return {"class": "INSUFFICIENT_RESTARTS", "restarts": len(phases_us), "min_restarts": S["min_restarts_per_rate"],
                "phases_us": phases_us, "spread_us": None}
    v = np.array(list(phases_us.values()))
    mu = np.angle(np.mean(np.exp(2j * np.pi * v / T_us)))
    dev = np.angle(np.exp(2j * np.pi * v / T_us) * np.exp(-1j * mu)) * T_us / (2 * np.pi)
    spread = float(dev.max() - dev.min())
    return {"class": "DETERMINISTIC" if spread <= S["start_phase_spread_us"] else "VARIES_PER_RESTART",
            "restarts": len(phases_us), "phases_us": phases_us, "spread_us": spread, "limit_us": S["start_phase_spread_us"],
            "circular_mean_us": float((mu * T_us / (2 * np.pi)) % T_us)}


def start_opcode_analysis(start_a_ns: int, start_b_ns: int, drdy_a_ns, drdy_b_ns, fs: float, spec: dict | None = None) -> dict:
    """START opcode instants of both chips (decoded from SPI) vs their first DRDY edges and the conversion phase.

    With a common clock and START latched on it, the conversion phase equals the START gap modulo the sample period (the
    settling time after START is identical at identical settings); `follows_start_gap` tests that prediction."""
    S = (spec or load_sequence_spec())["tolerances"]
    T = 1e9 / fs
    a, b = np.asarray(drdy_a_ns, np.int64), np.asarray(drdy_b_ns, np.int64)
    fa, fb = a[a > start_a_ns], b[b > start_b_ns]
    gap = float(start_b_ns - start_a_ns)
    pred = (gap % T) / 1e3
    meas = conversion_phase_us(a, b, fs)
    diff = ((meas - pred + T / 2e3) % (T / 1e3)) - T / 2e3
    return {"start_gap_us": gap / 1e3, "predicted_phase_us": pred, "measured_phase_us": meas, "difference_us": float(diff),
            "follows_start_gap": bool(abs(diff) <= S["start_gap_prediction_us"]),
            "settle_us": [float((fa[0] - start_a_ns) / 1e3) if len(fa) else None, float((fb[0] - start_b_ns) / 1e3) if len(fb) else None]}


# ============================================================================ instrument acceptance and requirements
def la0_acceptance(la0: dict | None, spec: dict | None = None, f_sclk_hz: float | None = None) -> dict:
    """Instrument acceptance LA0 (PROPOSED) from the bench record of the analyser check; a missing record fails."""
    A = (spec or load_sequence_spec())["instrument_acceptance"]
    if not la0:
        return {"pass": False, "why": "not measured: no LA0 instrument-acceptance record"}
    req = analyser_requirements(f_sclk_hz or la0.get("f_sclk_hz", 4e6))
    checks = {
        "spi_decode": {"value": la0.get("spi_byte_errors"), "bytes": la0.get("spi_bytes"),
                       "pass": la0.get("spi_byte_errors") == 0 and (la0.get("spi_bytes") or 0) >= A["min_bytes"]},
        "continuous_capture": {"value_s": la0.get("continuous_s"), "dropped": la0.get("dropped_samples"),
                               "pass": (la0.get("continuous_s") or 0) >= A["min_continuous_s"] and la0.get("dropped_samples") == 0},
        "channel_skew": {"value_samples": la0.get("channel_skew_samples"),
                         "pass": la0.get("channel_skew_samples") is not None and la0["channel_skew_samples"] <= A["max_channel_skew_samples"]},
        "sample_rate": {"value_hz": la0.get("sample_rate_hz"), "spi_decode_min_hz": req["spi_decode"]["min_sample_rate_hz"],
                        "pass": (la0.get("sample_rate_hz") or 0) >= req["spi_decode"]["min_sample_rate_hz"]},
    }
    return {"pass": all(c["pass"] for c in checks.values()), "checks": checks,
            "why": None if all(c["pass"] for c in checks.values()) else "failed: " + ", ".join(k for k, c in checks.items() if not c["pass"])}


def analyser_requirements(f_sclk_hz: float = 4e6, rates_hz=(1000, 2000), tol_us: float = 20.0, samples_per_sclk: float = 4.0,
                          quantization_fraction: float = 0.05) -> dict:
    """Logic-analyser requirements for B1 bench timing (PROPOSED engineering rules, not vendor specifications).

    timing capture (DRDY1, DRDY2, CS1, CS2, START): edge quantization <= quantization_fraction x the 20 us tolerance;
    SPI decode (adds SCLK, MOSI, MISO): >= samples_per_sclk samples per SCLK period (4x is a common rule of thumb; it has
    no margin for slow edges or threshold effects, so LA0 decides). Levels: Raspberry Pi GPIO, 3.3 V CMOS."""
    q_max_s = quantization_fraction * tol_us * 1e-6
    return {
        "signals": {"DRDY1": "GPIO 26 (header pin 37)", "DRDY2": "GPIO 13 (header pin 33)", "CS1": "SPI0 CE0, GPIO 8 (pin 24)",
                    "CS2": "GPIO 19 (pin 35, software chip select)", "SCLK": "GPIO 11 (pin 23)", "MOSI": "GPIO 10 (pin 19)",
                    "MISO": "GPIO 9 (pin 21)", "START": "ADS1299 START pin: test point NOT documented; probe only at a documented point",
                    "GND": "Raspberry Pi ground (header pin 39 or another GND pin)"},
        "signal_source": "PiEEG-16 docs, Connection & specification pages (DRDY/CS GPIOs); Raspberry Pi SPI0 pins (SCLK/MOSI/MISO)",
        "logic_level_v": 3.3,
        "timing_capture": {"channels": 5, "channels_min": 4, "max_quantization_us": q_max_s * 1e6,
                           "min_sample_rate_hz": 1.0 / q_max_s, "recommended_sample_rate_hz": 4e6,
                           "min_duration_s": 120.0, "note": "relative DRDY frequency is independent of the analyser's crystal error"},
        "spi_decode": {"channels": 8, "channels_min": 6, "f_sclk_hz": f_sclk_hz, "samples_per_sclk": samples_per_sclk,
                       "min_sample_rate_hz": samples_per_sclk * f_sclk_hz, "min_duration_s": 10.0},
        "per_rate_period_us": {str(r): 1e6 / r for r in rates_hz},
        "usb2_note": "an 8-channel analyser streaming 1 byte per sample at R MS/s needs R MB/s sustained over USB 2.0 (480 Mbit/s "
                     "signalling): streaming without drops at the chosen rate is verified in LA0, never assumed",
        "status": "PROPOSED; no analyser selected or purchased",
    }


def assess_analyser(cls: dict, f_sclk_hz: float = 4e6) -> dict:
    """Paper assessment of an analyser CLASS {channels, max_sample_rate_hz, logic_threshold_ok} against the requirements:
    PASS_ON_PAPER / MARGINAL / FAIL per capture mode. Paper only: LA0 on the bench decides."""
    req = analyser_requirements(f_sclk_hz)
    out = {}
    for mode in ("timing_capture", "spi_decode"):
        r = req[mode]
        fs = cls["max_sample_rate_hz"]
        ratio = fs / r["min_sample_rate_hz"]
        ok_ch = cls["channels"] >= r["channels_min"]
        status = ("FAIL" if (ratio < 1 or not ok_ch or not cls.get("logic_threshold_ok", False))
                  else "MARGINAL" if ratio < 2 else "PASS_ON_PAPER")
        why = [w for w, bad in ((f"{cls['channels']} channels < {r['channels_min']}", not ok_ch),
                                (f"sample rate below {r['min_sample_rate_hz'] / 1e6:g} MS/s", ratio < 1),
                                ("3.3 V logic threshold not confirmed", not cls.get("logic_threshold_ok", False))) if bad]
        out[mode] = {"status": status, "sample_rate_ratio": ratio, "channels_ok": ok_ch,
                     "samples_per_sclk": fs / f_sclk_hz if mode == "spi_decode" else None, "why": why or None}
    return out


# ============================================================================ channel scope, dropped samples
def acquisition_scope(channels_used: int, chips: int, acquired_channels: int | None = None) -> dict:
    """Channel-scope label (directive M12 §2 fallback 3): an 8-channel single-chip result never counts towards the 12- or
    16-channel acquisition requirement (H3) and demonstrates no inter-chip synchronization."""
    acq = acquired_channels if acquired_channels is not None else 8 * chips
    if chips == 1 and channels_used <= 8:
        lab = "REDUCED_SCOPE_8CH"
    elif chips == 2 and acq == 16 and channels_used == 16:
        lab = "FULL_16CH"
    elif chips == 2 and acq == 16 and channels_used >= 12:
        lab = "FULL_12CH"
    else:
        lab = "OTHER"
    return {"label": lab, "channels_used": channels_used, "chips": chips, "acquired_channels": acq,
            "counts_towards": {"12ch": lab in ("FULL_12CH", "FULL_16CH"), "16ch": lab == "FULL_16CH"},
            "inter_chip_timing_applicable": chips >= 2,
            "note": ("separately labelled reduced-scope experiment: does not demonstrate the 12- or 16-channel acquisition "
                     "requirement or multi-chip synchronization") if lab == "REDUCED_SCOPE_8CH" else None}


def dropped_samples(sample_index) -> dict:
    s = np.asarray(sample_index, np.int64)
    d = np.diff(s)
    return {"samples": int(len(s)), "gaps": int(np.sum(d > 1)), "missing": int(np.sum(d[d > 1] - 1)),
            "duplicates": int(np.sum(d == 0)), "backwards": int(np.sum(d < 0)),
            "pass": bool(len(s) > 0 and np.all(d == 1))}


# ============================================================================ assessment and the eight steps
def sync_assessment(records: list[dict], rates, instrument_ok: bool, spec: dict | None = None) -> dict:
    """records: [{rate_hz, restart, drdy_a_ns, drdy_b_ns, start_opcodes_ns: (a, b) | None, start_pin: pin_summary | None}]
    (calibration restarts; one record each). Verdict per protocol rate and overall; correction_permitted only if every
    protocol rate is SYNCHRONIZED and the instrument passed LA0."""
    S = spec or load_sequence_spec()
    per = {}
    for rate in sorted(rates):
        R = [r for r in records if float(r["rate_hz"]) == float(rate)]
        if not instrument_ok or not R:
            per[str(int(rate))] = {"verdict": "NOT_MEASURED",
                                   "why": "instrument not verified (LA0)" if not instrument_ok else "no logic-analyser record at this rate"}
            continue
        clk = {r["restart"]: clock_relation(r["drdy_a_ns"], r["drdy_b_ns"], rate, S) for r in R}
        ph = {r["restart"]: conversion_phase_us(r["drdy_a_ns"], r["drdy_b_ns"], rate) for r in R}
        st = start_relation(ph, rate, S)
        op = {r["restart"]: start_opcode_analysis(r["start_opcodes_ns"][0], r["start_opcodes_ns"][1], r["drdy_a_ns"], r["drdy_b_ns"], rate, S)
              for r in R if r.get("start_opcodes_ns")}
        pins = {r["restart"]: r["start_pin"] for r in R if r.get("start_pin")}
        classes = {v["class"] for v in clk.values()}
        if "SEPARATE_CLOCKS" in classes:
            verdict = "SEPARATE_CLOCKS"
        elif classes != {"COMMON_CLOCK"} or st["class"] == "INSUFFICIENT_RESTARTS":
            verdict = "INDETERMINATE"
        elif st["class"] == "DETERMINISTIC":
            verdict = "SYNCHRONIZED"
        else:
            verdict = "COMMON_CLOCK_PHASE_VARIES"
        per[str(int(rate))] = {"verdict": verdict, "clock_relation": clk, "start_relation": st, "start_opcodes": op or None,
                               "start_pin": pins or None,
                               "start_opcodes_follow_gap": (all(v["follows_start_gap"] for v in op.values()) if op else None)}
    ok = bool(per) and all(v["verdict"] == "SYNCHRONIZED" for v in per.values())
    worst = next((v for v in ("NOT_MEASURED", "SEPARATE_CLOCKS", "INDETERMINATE", "COMMON_CLOCK_PHASE_VARIES")
                  if any(p["verdict"] == v for p in per.values())), "SYNCHRONIZED")
    return {"per_rate": per, "verdict": worst, "correction_permitted": ok,
            "meaning": S["verdicts"][worst]}


def _st(ok: bool | None, measured: bool = True) -> str:
    if not measured:
        return "NOT_MEASURED"
    return "PASS" if ok else "FAIL"


def evaluate_sequence(runs: list, sync_records: list[dict] | None, la0: dict | None = None, scope: dict | None = None,
                      G: dict | None = None, spec: dict | None = None, loopback_p95_s: float | None = None,
                      drdy: dict | None = None, rates: list | None = None, f_sclk_hz: float = 4e6,
                      sustained_records: list[dict] | None = None) -> dict:
    """The directive's eight timing steps, in order, for one device configuration.

    runs: skew.TimingRun list (T2 calibration/evaluation, T3 sustained). sync_records: logic-analyser DRDY records of the
    calibration restarts (see sync_assessment). drdy: {rate: skew.drdy_analysis(...)} (readout, BG14f). la0: instrument
    acceptance record. sustained_records: optional logic-analyser records of sustained runs (clock relation over time).
    The M11b evaluator runs unchanged except that its correction is BLOCKED unless the architecture is SYNCHRONIZED."""
    S = spec or load_sequence_spec()
    G = G or K.load_timing_gates()
    rates = sorted(rates or G["protocol"]["rates_hz"])
    scope = scope or acquisition_scope(16, 2, 16)
    out = {"schema": "gesture-os/timing-sequence-report@1", "status": S["status"], "scope": scope, "steps": []}
    if not scope["inter_chip_timing_applicable"]:
        for st in S["steps"]:
            status = "NOT_APPLICABLE" if st["step"] < 8 else None
            ev = {"why": "single chip: no inter-chip timing; nothing about multi-chip synchronization is demonstrated"}
            if st["step"] == 8:
                ds = {r.run_id: dropped_samples(r.sample_index) for r in runs if r.sample_index is not None}
                status = _st(bool(ds) and all(v["pass"] for v in ds.values()), bool(ds))
                ev = {"dropped_samples": ds}
            out["steps"].append({"step": st["step"], "id": st["id"], "title": st["title"], "status": status, "evidence": ev})
        out["bench_timing_pass"] = None
        out["multi_chip_timing_demonstrated"] = False
        out["summary"] = f"{scope['label']}: inter-chip timing not applicable; never counts towards the 12- or 16-channel requirement"
        return out
    inst = la0_acceptance(la0, S, f_sclk_hz)
    sa = sync_assessment(sync_records or [], rates, inst["pass"], S)
    rep = K.evaluate_timing(runs, G, loopback_p95_s=loopback_p95_s, drdy=drdy if inst["pass"] else None, rates=rates,
                            correction_permitted=sa["correction_permitted"],
                            correction_block_reason=f"synchronization architecture {sa['verdict']} (steps 1-2): constant-skew correction not permitted")
    sub = rep["BG14"]["subchecks"]
    measured = inst["pass"] and bool(sync_records)
    # step 1
    clk = {k: ({rs: c["class"] for rs, c in v["clock_relation"].items()} if "clock_relation" in v else v["verdict"])
           for k, v in sa["per_rate"].items()}
    s1 = measured and all("clock_relation" in v for v in sa["per_rate"].values())
    ok1 = s1 and all(all(c["class"] == "COMMON_CLOCK" for c in v["clock_relation"].values()) for v in sa["per_rate"].values())
    rel = {k: {rs: c["relative_ppm"] for rs, c in v["clock_relation"].items()} for k, v in sa["per_rate"].items() if "clock_relation" in v}
    steps = [(1, _st(ok1, s1), {"instrument_LA0": inst, "clock_class": clk, "relative_ppm": rel})]
    # step 2
    stc = {k: v["start_relation"] for k, v in sa["per_rate"].items() if "start_relation" in v}
    ok2 = s1 and len(stc) == len(rates) and all(v["class"] == "DETERMINISTIC" for v in stc.values())
    steps.append((2, _st(ok2, s1 and len(stc) == len(rates)),
                  {"start_relation": stc, "start_opcodes": {k: v.get("start_opcodes") for k, v in sa["per_rate"].items()},
                   "start_opcodes_follow_gap": {k: v.get("start_opcodes_follow_gap") for k, v in sa["per_rate"].items()},
                   "start_pin": {k: v.get("start_pin") for k, v in sa["per_rate"].items()}}))
    # step 3
    f = sub["f_adc_conversion_timing"]["per_rate"]
    have3 = inst["pass"] and all("readout_overruns" in f.get(str(int(r)), {}) for r in rates)
    ok3 = have3 and all(f[str(int(r))]["readout_overruns"] == 0 and len(f[str(int(r))]["readout_measured"]) == 2 for r in rates)
    steps.append((3, _st(ok3, have3), {"per_rate": {k: {kk: v.get(kk) for kk in ("readout_overruns", "readout_measured", "conversion_offset_span_us")}
                                                    for k, v in f.items()}}))
    # step 4
    have4 = bool(rep["calibration"]) and have3
    ok4 = have4 and sub["a_raw_offset_determined"]["pass"] and all(
        abs(f[str(int(r))].get("phase_minus_drdy_us", float("inf"))) <= G["tolerances"]["drdy_consistency_us"] for r in rates)
    steps.append((4, _st(ok4, have4), {
        "constants": {k: {kk: c[kk] for kk in ("constant_us", "whole_samples", "subsample_us")} for k, c in rep["calibration"].items()},
        "BG14a": sub["a_raw_offset_determined"]["pass"], "phase_minus_drdy_us": {k: v.get("phase_minus_drdy_us") for k, v in f.items()}}))
    # step 5
    # stability is judged on the protocol (would the calibration be valid?), independent of the step-1/2 block (step 6)
    b = sub["b_correction_validity"]
    vp = {k: c.get("valid_protocol", c["valid"]) for k, c in rep["calibration"].items()}
    ok5 = (all(vp.get(str(int(r)), False) for r in rates) and all(b["calibration_disjoint_from_evaluation"].values())
           and b["single_device_config"] and all(n >= G["protocol"]["evaluation"]["min_restarts_per_rate"] for n in b["evaluation_restarts_per_rate"].values())
           and sub["c_stability_restarts_rates"]["pass"])
    steps.append((5, _st(ok5, bool(rep["calibration"])), {"calibration_valid_by_protocol": vp, "independence": b["calibration_disjoint_from_evaluation"],
                                                          "BG14b_as_reported": b["pass"], "BG14c": sub["c_stability_restarts_rates"]["pass"]}))
    # step 6
    applied = {k: c["correction"] for k, c in rep["calibration"].items() if c.get("correction")}
    raw_kept = all(rid in rep["BG7"]["per_run"] for rid in rep["runs"])
    if not sa["correction_permitted"]:
        s6 = "BLOCKED"
        ev6 = {"why": f"no correction applied: architecture {sa['verdict']}", "raw_offset_reported_for_every_run": raw_kept}
    else:
        s6 = _st(raw_kept and ok5 and len(applied) == len(rates))
        ev6 = {"corrections": applied, "raw_offset_reported_for_every_run": raw_kept}
    steps.append((6, s6, ev6))
    # step 7
    bg = rep["BG7b"]
    steps.append((7, _st(bg["pass"], bg["value_us"] is not None), {"BG7b": {k: bg[k] for k in ("value_us", "limit_us", "corrected", "per_run")},
                                                                     "on_raw_offset": not bg["corrected"]}))
    # step 8
    d = sub["d_sustained"]
    ds = {r.run_id: dropped_samples(r.sample_index) for r in runs if r.sample_index is not None}
    sus_clk = {r["restart"]: clock_relation(r["drdy_a_ns"], r["drdy_b_ns"], r["rate_hz"], S)["class"] for r in (sustained_records or [])}
    ok8 = d["pass"] and bool(ds) and all(v["pass"] for v in ds.values()) and all(v == "COMMON_CLOCK" for v in sus_clk.values())
    steps.append((8, _st(ok8, d.get("why") is None), {"BG14d": d["pass"], "dropped_samples": ds, "sustained_clock_relation": sus_clk or None,
                                                       "drift_ppm_upper": {k: v["drift_ppm_upper"] for k, v in d.get("runs", {}).items()}}))
    for (n, status, ev), st in zip(steps, S["steps"]):
        out["steps"].append({"step": n, "id": st["id"], "title": st["title"], "status": status, "evidence": ev})
    out["sync"] = sa
    out["raw_offset_BG7"] = rep["BG7"]
    out["m11b_report"] = rep
    out["correction_applied"] = bool(applied) and sa["correction_permitted"]
    out["bench_timing_pass"] = all(s["status"] == "PASS" for s in out["steps"])
    out["multi_chip_timing_demonstrated"] = out["bench_timing_pass"]
    first = next((s for s in out["steps"] if s["status"] != "PASS"), None)
    out["summary"] = (f"{scope['label']}: all eight steps pass" if first is None else
                      f"{scope['label']}: stops at step {first['step']} ({first['status']}: {first['title']}); sync verdict {sa['verdict']}")
    return out


# ============================================================================ simulation helpers (R0, tests and self-test)
def sim_drdy_edges(fs: float, seconds: float, phase_us: float = 0.0, ppm: float = 0.0, t0_s: float = 0.0) -> np.ndarray:
    """DRDY falling edges (ns) of one simulated chip: conversions every 1/(fs (1 + ppm)) starting at t0 + phase."""
    n = int(seconds * fs)
    return np.round((t0_s + phase_us * 1e-6 + np.arange(n) / (fs * (1 + ppm * 1e-6))) * 1e9).astype(np.int64)


def quantize_to_analyser(e_ns, la_rate_hz: float, phase_s: float = 0.0) -> np.ndarray:
    """An analyser sampling at la_rate_hz reports an edge at its first sample at or after the true edge."""
    q = 1e9 / la_rate_hz
    return (np.ceil((np.asarray(e_ns, np.float64) - phase_s * 1e9) / q) * q + phase_s * 1e9).astype(np.int64)


def sim_spi_waveform(transfers: list[tuple[float, list[int]]], f_sclk_hz: float, cs_setup_s: float = 1e-6, duty: float = 0.5,
                     jitter_s: float = 0.0, data_delay_s: float = 0.0, rng=None) -> dict:
    """SPI mode-1 waveform (CPOL 0, CPHA 1: data launched after the rising edge, sampled on the falling edge) for
    [(t_start_s, [bytes...]), ...] -> {signal: [(t_s, level), ...]} transition lists for CS, SCLK, MOSI. duty = SCLK high
    fraction (duty-cycle distortion), jitter_s = Gaussian edge jitter, data_delay_s = MOSI change after the rising edge."""
    rng = rng if rng is not None else np.random.default_rng(0)
    per = 1.0 / f_sclk_hz
    j = (lambda: float(rng.normal(0.0, jitter_s))) if jitter_s > 0 else (lambda: 0.0)   # noqa: E731
    cs, sclk, mosi = [(0.0, 1)], [(0.0, 0)], [(0.0, 0)]
    for t0, data in transfers:
        cs.append((t0, 0))
        t = t0 + cs_setup_s
        for byte in data:
            for i in range(7, -1, -1):
                sclk.append((t + j(), 1))
                mosi.append((t + data_delay_s + j(), (byte >> i) & 1))
                sclk.append((t + duty * per + j(), 0))
                t += per
        cs.append((t + cs_setup_s, 1))
    return {k: sorted(v) for k, v in {"CS": cs, "SCLK": sclk, "MOSI": mosi}.items()}


def decode_sweep(f_sclk_hz: float = 4e6, ratios=(2.0, 2.5, 3.0, 4.0, 6.0, 8.0), duties=(0.5, 0.4), jitter_s: float = 2e-9,
                 data_delay_s: float = 10e-9, trials: int = 100, seed: int = 0) -> list[dict]:
    """R0: byte-error rate of `decode_spi` on simulated SPI start-up traffic sampled at ratio x SCLK, over random analyser
    sampling phases. Idealised (no thresholds, ringing, crosstalk or USB drops): a LOWER bound on the rate needed."""
    rng = np.random.default_rng(seed)
    payload = [(10e-6 + i * 20e-6, [b]) for i, b in enumerate([0x02, 0x0A, 0x11, ADS1299_START, 0x10])]
    payload.append((140e-6, [0x55, 0xAA, 0x0F, 0xF0, 0x96, 0xD4]))
    truth = [d for _, d in payload]
    out = []
    for duty in duties:
        for r in ratios:
            la = r * f_sclk_hz
            err = amb = tot = 0
            for _ in range(trials):
                w = sim_spi_waveform(payload, f_sclk_hz, duty=duty, jitter_s=jitter_s, data_delay_s=data_delay_s, rng=rng)
                smp = sample_waveform(w, la, 220e-6, float(rng.uniform(0, 1 / la)))
                dec = decode_spi(smp["t_ns"], smp["CS"], smp["SCLK"], smp["MOSI"])
                got = [d.get("mosi", []) for d in dec]
                for i, tb in enumerate(truth):
                    g = got[i] if i < len(got) else []
                    err += sum(1 for k, b in enumerate(tb) if k >= len(g) or g[k] != b)
                    tot += len(tb)
                amb += sum(d.get("mosi_ambiguous_bits", 0) for d in dec)
            out.append({"samples_per_sclk": r, "la_rate_hz": la, "duty": duty, "jitter_ns": jitter_s * 1e9, "trials": trials,
                        "bytes": tot, "byte_errors": err, "byte_error_rate": err / tot, "ambiguous_bits": amb})
    return out


def sample_waveform(sig: dict, la_rate_hz: float, t_end_s: float, phase_s: float = 0.0) -> dict:
    """Sample transition lists at la_rate_hz (as an analyser would) and return aligned transition rows {t_ns, signal: levels}."""
    q = 1.0 / la_rate_hz
    ticks = {}
    for name, tr in sig.items():
        tt = np.array([t for t, _ in tr]); lv = np.array([v for _, v in tr])
        ticks[name] = (np.ceil((tt - phase_s) / q).astype(np.int64), lv)
    allk = np.unique(np.concatenate([k for k, _ in ticks.values()] + [np.array([0, int(t_end_s / q)])]))
    out = {"t_ns": np.round((allk * q + phase_s) * 1e9).astype(np.int64)}
    for name, (k, lv) in ticks.items():
        idx = np.searchsorted(k, allk, side="right") - 1          # last transition at or before each row (same tick: last wins)
        out[name] = np.where(idx >= 0, lv[np.clip(idx, 0, None)], lv[0]).astype(np.int8)
    return out


# ============================================================================ M13 §2: per-restart correction research
PER_RESTART_LIMITS = {"residual_p99_us": 50.0, "min_restarts": 3, "sustained_min_s": 600.0}   # 600 s: PROPOSED sustained length


def _circ_diff_us(a_us, b_us, T_us: float) -> np.ndarray:
    """Signed circular difference a - b in (-T/2, T/2]."""
    d = (np.asarray(a_us, float) - np.asarray(b_us, float)) % T_us
    return np.where(d > T_us / 2, d - T_us, d)


def per_restart_assessment(fs: float, sync_rate: dict, clock_verification: dict | None, restarts: list[dict],
                           spec: dict | None = None, limits: dict | None = None) -> dict:
    """Research evaluator for a PER-RESTART inter-chip offset correction (architect directive M13 §2: research authorized,
    not automatic acceptance). It never applies a correction: the most it returns is PROPOSE_FOR_APPROVAL, which needs a
    separate reviewed decision. Evidence level = that of the inputs (real logic-analyser records -> hardware evidence;
    anything simulated -> R0 software check only). It assumes no change to the board clock wiring.

    sync_rate: `sync_assessment(...)["per_rate"][rate]` for this rate.
    clock_verification: {"verified": bool, "method": "schematic" | "probe" | "supplier_written", "evidence_ref": str}, i.e.
        the shared conversion clock established INDEPENDENTLY of the DRDY frequency comparison (criterion 1).
    restarts: one entry per independent restart: {restart, duration_s, drdy_a_ns, drdy_b_ns, read_b_ns (SPI CS-low of each
        chip-B read, optional), sample_index (optional), validation_delay_us ([inter-chip delays measured from a common test
        signal on segments NOT used for the estimate]), validation_method, raw_preserved: {uncorrected_timestamps, raw_values}}.

    Criteria (directive §2 items 1-8): 1 shared clock verified independently; 2 phase measured across >= 3 restarts with
    sustained recordings; 3 ADC sampling offset (DRDY) distinguished from SPI readout delay; 4 DRDY edges determine the offset
    reliably (first vs second half agree); 5 offset uncertainty (p99 of per-sample deviation); 6 within-recording stability;
    7 correction tested on independent data (p99 residual <= 50 us); 8 uncorrected timestamps and raw values preserved and no
    dropouts concealed."""
    S = (spec or load_sequence_spec())["tolerances"]
    L = {**PER_RESTART_LIMITS, **(limits or {})}
    T_us = 1e6 / fs
    verdict = (sync_rate or {}).get("verdict")
    base = {"rate_hz": fs, "sync_verdict": verdict, "applied": False,
            "statement": "proposal only: a per-restart correction is never applied automatically; it needs a separate reviewed "
                         "decision, keeps uncorrected timestamps and raw values, and assumes no change to the board clock wiring"}
    if verdict == "SEPARATE_CLOCKS":
        return {**base, "status": "FAIL_SYNC_GATE",
                "why": "independently drifting clocks: the sync gate fails; investigate an alternative (F3 single chip reduced "
                       "scope, F4 borrowed research system); no per-restart correction"}
    if verdict == "SYNCHRONIZED":
        return {**base, "status": "NOT_APPLICABLE", "why": "phase is reproducible across restarts: the constant-skew path applies"}
    if verdict != "COMMON_CLOCK_PHASE_VARIES":
        return {**base, "status": "NOT_PROPOSABLE", "why": f"sync verdict {verdict!r}: the clock/phase relation is not established"}
    rows, crit = [], {}
    for r in restarts:
        a, b = np.asarray(r["drdy_a_ns"], np.int64), np.asarray(r["drdy_b_ns"], np.int64)
        p = np.clip(np.searchsorted(a, b, side="right") - 1, 0, len(a) - 1)
        off = ((b - a[p]).astype(float) / 1e3) % T_us                      # per-sample conversion offset, us
        phase = conversion_phase_us(a, b, fs)
        dev = np.abs(_circ_diff_us(off, phase, T_us))
        h = len(b) // 2
        ph1, ph2 = conversion_phase_us(a, b[:h], fs), conversion_phase_us(a, b[h:], fs)
        t_rel = (b - b[0]).astype(float) / 1e9
        slope = float(np.polyfit(t_rel, _circ_diff_us(off, phase, T_us), 1)[0]) if len(b) > 2 else math.nan
        drift = abs(slope) * float(r.get("duration_s", t_rel[-1] if len(t_rel) else 0.0))
        read = None
        if r.get("read_b_ns") is not None:
            rb = np.asarray(r["read_b_ns"], np.int64)
            q = np.clip(np.searchsorted(b, rb, side="right") - 1, 0, len(b) - 1)
            read = (rb - b[q]).astype(float) / 1e3
        val = np.asarray(r.get("validation_delay_us") or [], float)
        resid = np.abs(_circ_diff_us(val, phase, T_us)) if len(val) else np.array([])
        di = dropped_samples(r["sample_index"]) if r.get("sample_index") is not None else None
        rp = r.get("raw_preserved") or {}
        rows.append({"restart": r.get("restart"), "duration_s": float(r.get("duration_s", 0.0)), "phase_us": phase,
                     "halves_us": [ph1, ph2], "halves_diff_us": float(abs(_circ_diff_us(ph1, ph2, T_us))),
                     "offset_dev_p99_us": float(np.quantile(dev, 0.99)) if len(dev) else None,
                     "drift_us": drift,
                     "readout_delay_us": ({"p50": float(np.median(read)), "p99": float(np.quantile(read, 0.99)), "max": float(read.max())}
                                          if read is not None and len(read) else None),
                     "readout_minus_offset_note": "SPI readout delay is measured from chip-B DRDY to its read; it is not the ADC "
                                                  "sampling offset and never enters the correction",
                     "validation_n": int(len(val)), "validation_method": r.get("validation_method"),
                     "validation_residual_p99_us": float(np.quantile(resid, 0.99)) if len(resid) else None,
                     "dropouts": di, "raw_preserved": bool(rp.get("uncorrected_timestamps") and rp.get("raw_values"))})
    cv = clock_verification or {}
    tol = S["sustained_change_us"]
    sustained = [x for x in rows if x["duration_s"] >= L["sustained_min_s"]]
    crit["1_shared_clock_verified_independently"] = bool(cv.get("verified") and cv.get("method") in ("schematic", "probe", "supplier_written")
                                                         and cv.get("evidence_ref"))
    crit["2_restarts_and_sustained"] = len(rows) >= L["min_restarts"] and len(sustained) == len(rows)
    crit["3_sampling_offset_vs_readout"] = bool(rows) and all(x["readout_delay_us"] is not None for x in rows)
    crit["4_drdy_determines_offset"] = bool(rows) and all(x["halves_diff_us"] <= tol for x in rows)
    crit["5_offset_uncertainty"] = bool(rows) and all(x["offset_dev_p99_us"] is not None and x["offset_dev_p99_us"] <= L["residual_p99_us"] for x in rows)
    crit["6_within_recording_stability"] = bool(rows) and all(x["drift_us"] <= tol for x in rows)
    allres = [x["validation_residual_p99_us"] for x in rows]
    crit["7_independent_validation"] = bool(rows) and all(v is not None and v <= L["residual_p99_us"] for v in allres)
    crit["8_raw_preserved_no_concealed_dropouts"] = bool(rows) and all(x["raw_preserved"] and x["dropouts"] is not None
                                                                       and x["dropouts"]["pass"] for x in rows)
    failed = [k for k, v in crit.items() if not v]
    return {**base, "status": "NOT_PROPOSABLE" if failed else "PROPOSE_FOR_APPROVAL", "criteria": crit, "failed": failed,
            "limits": {**L, "stability_and_halves_tolerance_us": tol}, "restarts": rows,
            "phase_spread_us": (sync_rate.get("start_relation") or {}).get("spread_us")}
