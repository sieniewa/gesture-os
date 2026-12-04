"""Activation strategies for the interaction manager (M11; research only; external actions stay DISABLED).

The M10 selected configuration is not interaction-safe (M11 directive §4). A strategy replaces the DISARMED -> ARMED rule of
InteractionManager. Everything after arming is unchanged: one-shot discrete commands, clutch-gated continuous control, safe
stop and timeouts. Differences between strategies are therefore differences in activation only.

  A  SustainedConfirmActivation  the activation gesture is held >= hold_s (feedback "pending"), then sustained for confirm_s
                                 with >= confirm_frac matching windows (feedback "confirmed"), then RELEASED to rest within
                                 release_within_s. It arms on the release. Each of these cancels and locks out until rest:
                                 a posture held too long, a broken confirmation, a failed fraction, another gesture.
  B  TwoStageActivation          the first gesture is held >= hold1_s, released to rest for >= gap_min_s, then the second
                                 gesture is held >= hold2_s, all within window_s of the first release. The second gesture can
                                 be the same one ("double") or another one.
  C  ImuConfirmedActivation      the activation gesture is held >= hold_s AND an IMU confirmation event (e.g. a deliberate
                                 wrist flick detected by the band IMU) occurs within +/- window_s of hold completion. No data
                                 used so far contain an IMU. Event detection and false-event rates are ASSUMPTIONS in every
                                 study that uses C.
  D  (control)                   InteractionManager's built-in M9/M10 rule: the activation gesture held >= activation_hold_s.
                                 Use InteractionManager(cfg) without a strategy.

Rules common to all strategies:
  * A window "matches" when its label is the strategy's gesture and its confidence >= conf.
  * "Quiet" means rest or a rejected window.
  * Up to `tolerance_windows` consecutive non-matching windows inside a hold are tolerated (time keeps running).
  * Up to `transition_windows` consecutive windows of OTHER gestures are tolerated in the release and gap phases (A, B). A 200 ms
    window at a 50 ms hop straddles a gesture boundary for window/hop - 1 = 3 windows, and such windows are often labelled as
    an unrelated gesture. The M11 development pass showed that cancelling on them rejects ordinary releases.
  * "Released" means `quiet_windows` consecutive quiet windows (default 3, i.e. 150 ms more at a 50 ms hop), so one rejected
    window inside a hold is not a release.
  * After arming or cancelling, every strategy is locked out until released. A hold that is still running therefore cannot
    re-arm the system after the next disarm.
  * Feedback events are logged with device times (pending / confirmed / stage1 / candidate / cancelled:<why> / armed), so
    cancellations and near-misses can be audited.

Parameters are PROVISIONAL until E1b continuous recordings exist (docs/m11/e1b-activation-protocol.md).
"""
from __future__ import annotations


class ActivationStrategy:
    family = "?"
    states: tuple = ()
    movements = 1                               # distinct deliberate movements per activation (effort)

    def __init__(self):
        self.events: list[tuple[int, str]] = []
        self.reset()

    def reset(self) -> None:
        self.state, self.miss, self._qrun = "IDLE", 0, 0

    def _tick(self, quiet: bool) -> bool:
        """Advance the quiet-run counter; True when the gesture counts as released."""
        self._qrun = self._qrun + 1 if quiet else 0
        return self._qrun >= self.quiet_windows

    def _ev(self, d, what: str) -> None:
        self.events.append((int(d.t_window_end_device_ns), what))

    def _cancel(self, d, why: str) -> bool:
        self._ev(d, f"cancelled:{why}")
        self.state, self.miss = "LOCKOUT", 0
        return False

    def _arm(self, d) -> bool:
        self._ev(d, "armed")
        self.state, self.miss = "LOCKOUT", 0
        return True

    def update(self, d, quiet: bool, imu_event: bool = False) -> bool:   # True = arm now
        raise NotImplementedError

    def params(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k not in ("events", "state", "miss") and not k.startswith("_")}

    def designed_min_hold_s(self) -> float:
        raise NotImplementedError

    def describe(self) -> dict:
        return {"family": self.family, "class": type(self).__name__, "params": self.params(), "states": list(self.states),
                "n_states": len(self.states), "n_tunable_parameters": len(self.params()), "movements_per_activation": self.movements,
                "designed_min_sustained_contraction_s": self.designed_min_hold_s()}


class SustainedConfirmActivation(ActivationStrategy):
    """A: hold -> sustained confirmation -> release."""
    family = "A"
    states = ("IDLE", "HOLD", "CONFIRM", "RELEASE", "LOCKOUT")

    def __init__(self, label, hold_s: float = 1.0, confirm_s: float = 0.4, confirm_frac: float = 0.8, release_within_s: float = 1.5,
                 conf: float = 0.8, tolerance_windows: int = 1, quiet_windows: int = 3, transition_windows: int = 3):
        self.label, self.hold_s, self.confirm_s, self.confirm_frac = label, hold_s, confirm_s, confirm_frac
        self.quiet_windows, self.transition_windows = quiet_windows, transition_windows
        self.release_within_s, self.conf, self.tolerance_windows = release_within_s, conf, tolerance_windows
        self._t0 = self._t1 = self._t2 = 0.0
        self._n = self._hit = 0
        super().__init__()

    def designed_min_hold_s(self) -> float:
        return self.hold_s + self.confirm_s

    def update(self, d, quiet: bool, imu_event: bool = False) -> bool:
        t = d.t_window_end_device_ns / 1e9
        released = self._tick(quiet)
        m = d.label == self.label and d.confidence >= self.conf
        s = self.state
        if s == "LOCKOUT":
            if released:
                self.state = "IDLE"
            return False
        if s == "IDLE":
            if m:
                self.state, self._t0, self.miss = "HOLD", t, 0
            return False
        if s == "HOLD":
            if m:
                self.miss = 0
                if t - self._t0 >= self.hold_s:
                    self.state, self._t1, self._n, self._hit = "CONFIRM", t, 0, 0
                    self._ev(d, "pending")
            else:
                self.miss += 1
                if self.miss > self.tolerance_windows:
                    self.state, self.miss = "IDLE", 0              # hold never completed: no feedback was given
            return False
        if s == "CONFIRM":
            self._n += 1
            self._hit += int(m)
            self.miss = 0 if m else self.miss + 1
            if self.miss > self.tolerance_windows:
                return self._cancel(d, "confirmation broken")
            if t - self._t1 >= self.confirm_s:
                if self._hit / self._n < self.confirm_frac:
                    return self._cancel(d, "confirmation below fraction")
                self.state, self._t2, self.miss = "RELEASE", t, 0
                self._ev(d, "confirmed")
            return False
        # RELEASE: arm once released; still holding = wait; another gesture = tolerated briefly, then cancel
        if released:
            return self._arm(d)
        if t - self._t2 > self.release_within_s:
            return self._cancel(d, "held too long")
        if quiet:
            return False
        if not m:
            self.miss += 1
            if self.miss > self.transition_windows:
                return self._cancel(d, "other gesture before release")
        else:
            self.miss = 0
        return False


class TwoStageActivation(ActivationStrategy):
    """B: first gesture -> rest gap -> second gesture, within a time window."""
    family = "B"
    states = ("IDLE", "HOLD1", "HELD1", "GAP", "HOLD2", "LOCKOUT")
    movements = 2

    def __init__(self, first_label, second_label, hold1_s: float = 0.4, hold2_s: float = 0.4, gap_min_s: float = 0.15,
                 window_s: float = 2.0, max_hold1_s: float = 3.0, conf: float = 0.8, tolerance_windows: int = 1, quiet_windows: int = 3,
                 transition_windows: int = 3):
        self.quiet_windows, self.transition_windows = quiet_windows, transition_windows
        self.first_label, self.second_label, self.hold1_s, self.hold2_s = first_label, second_label, hold1_s, hold2_s
        self.gap_min_s, self.window_s, self.max_hold1_s, self.conf, self.tolerance_windows = gap_min_s, window_s, max_hold1_s, conf, tolerance_windows
        self._t0 = self._q0 = self._t2 = 0.0
        super().__init__()

    def designed_min_hold_s(self) -> float:
        return self.hold1_s + self.hold2_s

    def update(self, d, quiet: bool, imu_event: bool = False) -> bool:
        t = d.t_window_end_device_ns / 1e9
        released = self._tick(quiet)
        ok = d.confidence >= self.conf
        m1, m2 = ok and d.label == self.first_label, ok and d.label == self.second_label
        s = self.state
        if s == "LOCKOUT":
            if released:
                self.state = "IDLE"
            return False
        if s == "IDLE":
            if m1:
                self.state, self._t0, self.miss = "HOLD1", t, 0
            return False
        if s == "HOLD1":
            if m1:
                self.miss = 0
                if t - self._t0 >= self.hold1_s:
                    self.state = "HELD1"
                    self._ev(d, "stage1")
            else:
                self.miss += 1
                if self.miss > self.tolerance_windows:
                    self.state, self.miss = "IDLE", 0
            return False
        if s == "HELD1":                                            # stage 1 complete; waiting for the release to rest
            if quiet:
                self.state, self._q0, self.miss = "GAP", t, 0
            elif m1:
                self.miss = 0
                if t - self._t0 > self.max_hold1_s:
                    return self._cancel(d, "first stage held too long")
            else:
                self.miss += 1
                if self.miss > self.transition_windows:
                    return self._cancel(d, "other gesture after first stage")
            return False
        if s == "GAP":
            if quiet:
                self.miss = 0
                if t - self._q0 > self.window_s:
                    return self._cancel(d, "second stage not started")
                return False
            if m2:
                if t - self._q0 >= self.gap_min_s:
                    self.state, self._t2, self.miss = "HOLD2", t, 0
                elif self.second_label == self.first_label:
                    self.state, self.miss = "HELD1", 0                 # rest flicker inside the first hold
                else:
                    return self._cancel(d, "no rest gap")
                return False
            self.miss += 1
            if self.miss > self.transition_windows:
                return self._cancel(d, "unexpected gesture in gap")
            return False
        # HOLD2
        if t - self._q0 > self.window_s:
            return self._cancel(d, "second stage too slow")
        if m2:
            self.miss = 0
            if t - self._t2 >= self.hold2_s:
                return self._arm(d)
        else:
            self.miss += 1
            if self.miss > self.tolerance_windows:
                return self._cancel(d, "second stage broken")
        return False


class ImuConfirmedActivation(ActivationStrategy):
    """C: EMG hold AND an IMU confirmation event within +/- window_s of hold completion."""
    family = "C"
    states = ("IDLE", "HOLD", "WAIT_IMU", "LOCKOUT")
    movements = 2

    def __init__(self, label, hold_s: float = 0.4, window_s: float = 0.5, conf: float = 0.8, tolerance_windows: int = 1,
                 quiet_windows: int = 3):
        self.label, self.hold_s, self.window_s, self.conf, self.tolerance_windows = label, hold_s, window_s, conf, tolerance_windows
        self.quiet_windows = quiet_windows
        self._t0 = self._tc = 0.0
        self._last_imu: float | None = None
        super().__init__()

    def designed_min_hold_s(self) -> float:
        return self.hold_s

    def update(self, d, quiet: bool, imu_event: bool = False) -> bool:
        t = d.t_window_end_device_ns / 1e9
        released = self._tick(quiet)
        if imu_event:
            self._last_imu = t
        m = d.label == self.label and d.confidence >= self.conf
        s = self.state
        if s == "LOCKOUT":
            if released:
                self.state = "IDLE"
            return False
        if s == "IDLE":
            if m:
                self.state, self._t0, self.miss = "HOLD", t, 0
            return False
        if s == "HOLD":
            if m:
                self.miss = 0
                if t - self._t0 >= self.hold_s:
                    self._tc = t
                    self._ev(d, "candidate")
                    if self._last_imu is not None and t - self._last_imu <= self.window_s:
                        return self._arm(d)
                    self.state = "WAIT_IMU"
            else:
                self.miss += 1
                if self.miss > self.tolerance_windows:
                    self.state, self.miss = "IDLE", 0
            return False
        # WAIT_IMU
        if imu_event:
            return self._arm(d)
        if t - self._tc > self.window_s:
            return self._cancel(d, "no IMU confirmation")
        return False


def builtin_hold_description(activation_hold_s: float, activation_conf: float) -> dict:
    """D: InteractionManager's built-in rule, described in the same terms as the strategies."""
    return {"family": "D", "class": "InteractionManager (built-in)", "params": {"activation_hold_s": activation_hold_s,
            "activation_conf": activation_conf}, "states": ["counting hold"], "n_states": 1, "n_tunable_parameters": 2,
            "movements_per_activation": 1, "designed_min_sustained_contraction_s": activation_hold_s}
