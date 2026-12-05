# C1 bounded discrete steps: interaction safety specification (M13)

**Status:**

- C1 is the APPROVED default E1b research strategy (directive "M12 Review / M13 Authorization" §1).
- The caps and rate values below are PROPOSED engineering defaults, not approved product values.
- **C1 enables nothing.** External actions stay disabled until a separately reviewed E1b gate
  (`safeguards.e1b_permitted`). The directive says: "No external actions may be enabled in M13 merely because C1 is bounded."
- C1 is temporary and does not replace the Full requirement for continuous interaction.

**Code and tests:**

- `python/gesture_os/rt/bounded.py`: `C1_ALLOWED`, `BoundedStep`, `C1Policy`, `check_c1_config`, `C1Guard`.
- Hooks in `rt/interaction.py`: `pending_cancel_on_reject` and `force_disarm`; `Command.params`.
- `rt/actions.py`: `ActionDispatcher(require_bounded=True)`.
- Tests: `python/tests/test_m13_c1_bounded.py` (14, R0 software tests on synthetic decision streams).

## 1. What a bounded step is

A step is one action of a fixed size, issued only after a deliberate activation and a confirmed, released gesture. Each step
carries `Command.params = {"bounded": True, "magnitude": m, "unit": u[, "direction": d]}`.

| action | unit | hard cap per step (PROPOSED) | note |
|---|---|---|---|
| `scroll_up`, `scroll_down` | lines | 5 | |
| `next_slide`, `previous_slide` | slides | 1 | |
| `volume_up`, `volume_down` | steps | 1 | |
| `pointer_step` | px | 50 | one direction: left, right, up or down |

Excluded by construction:

- toggles (`media_play_pause`);
- notifications;
- continuous `pointer_move`;
- anything destructive or open-ended.

The C1 allowlist is a subset of the dispatcher's non-destructive allowlist (tested).

## 2. Requirements and enforcement

| # | directive requirement | enforcement | test |
|---|---|---|---|
| R1 | at most one bounded action per confirmed activation | `auto_disarm_after_actions = 1` (one-shot). `C1Guard` also refuses a second action before a new activation and disarms, even if the manager were misconfigured | `test_one_bounded_step_per_activation_then_disarmed`, `test_second_action_in_one_activation_refused_even_if_manager_misconfigured` |
| R2 | explicit command allowlist | `C1_ALLOWED` (action → unit, cap). `C1Policy` validates every gesture → step mapping. The dispatcher re-checks the name, unit and cap and refuses everything else | `test_c1_allowlist_is_non_destructive_and_policy_validates`, `test_dispatcher_require_bounded_refuses_unbounded_and_continuous` |
| R3 | rate limits and automatic disarm | minimum interval between steps (1 s) and a maximum per rolling minute (12). A violation is refused and the session disarms. Arm timeout (8 s) | `test_rate_limits_refuse_and_disarm`, `test_arm_timeout_disarms` |
| R4 | no uncontrolled repeated command generation | no clutch, so no continuous start exists. One-shot. A quiet period (≥ 0.5 s) before every activation. `post_activation_quiet`: the activation hold cannot run into a step. Holding a gesture never repeats it | `test_holding_a_gesture_never_repeats`, `test_activation_hold_cannot_run_straight_into_a_step` |
| R5 | cancellation before execution where possible | release confirmation: a confirmed gesture becomes PENDING and is issued only on a clean rest window. It is cancelled if held > 1.5 s, if another gesture follows, or by the operator's `cancel()` | `test_operator_cancel_before_execution` |
| R6 | default-deny after uncertainty, signal loss or timeout | `pending_cancel_on_reject`: a rejected (uncertain) window cancels the pending step. Watchdog: no decision for > 0.25 s while armed means `force_disarm`, which also works from `tick()` with no data arriving. Arm timeout | `test_rejected_window_cancels_pending_step`, `test_signal_loss_cancels_pending_and_disarms` |
| R7 | transparent logging of activation, rejection and cancellation | `C1Guard.log` records activation, pending, rejection, cancellation, refusal, default_deny, signal_loss, step and disarm (with the reason), each with a device time; `audit()` counts them. The dispatcher logs every refusal as `refused_unbounded` | `test_audit_log_is_complete_and_ordered` |
| – | no external actions because of C1 | `ActionDispatcher("enabled")` still raises without a reviewed E1b gate | `test_c1_end_to_end_shadow_only_no_external_actions` |

## 3. Sequence of one step

1. **Activation.**
   - DISARMED → ARMED requires rest/reject ≥ 0.5 s, then `hand_open` held ≥ 0.4 s at confidence ≥ 0.8.
   - It is logged as `activation`.
2. **Release after activation.** While ARMED, everything is ignored until a rest window (`post_activation_quiet`).
3. **Command gesture.**
   - The gesture must be confirmed on 3 consecutive windows, outside the 0.8 s refractory period after activation.
   - The step then becomes PENDING (logged as `pending`).
4. **Release confirmation.**
   - The first clean rest window issues the step.
   - A rejected window cancels it. So does a hold > 1.5 s, more than 3 windows of another label, signal loss or operator
     cancel.
5. **One-shot.**
   - The step is issued with its bound and the session returns to DISARMED.
   - The next step needs a new deliberate activation.
6. **Rate check** (guard).
   - A step is refused, and the session disarms, if it comes < 1 s after the previous step or is the 13th in a rolling minute.

Fast resume (C3) is not implemented: every step needs a new activation, and nothing resumes after an uncertain release.

## 4. Other clutch strategies (directive §1)

| strategy | status | what the code does |
|---|---|---|
| C1 bounded steps | APPROVED default for E1b research | this document |
| C2 timed lease | approved for investigation; timing and receiver behaviour to be evaluated independently | nothing implemented |
| C3 fast resume | only after explicit renewed activation | C1 requires a new activation for every step; no automatic resume |
| C4 independent dead-man | optional research; an external lab control does not demonstrate the wearable | nothing implemented |
| C0 hold-to-control | long-term target; not enabled until release and false-stop performance are demonstrated | the M12 separability gate refuses the clutch without a separable release detector; `check_c1_config` rejects any clutch |

## 5. Limits of this evidence

- The tests are R0. They show that the state machine and the dispatcher enforce the rules on synthetic decision streams.
- They say nothing about:
  - recognition accuracy;
  - false activations in daily life;
  - U1 or A6;
  - receiver behaviour;
  - physical safety.
- A false activation followed by a misread gesture can still produce one bounded step. C1 bounds the size and rate of such an
  error; it does not prevent it. U1 (statistics revision 5) measures this rate.
- The 0.25 s signal timeout assumes a 50 ms decision hop. With another hop it must be re-set: it should exceed a few hops.
