# Runtime safety: fail-closed acquisition, independent supervision, final action boundary (M14a)

**Status:**

- Software only, evidence level R0. No physical measurement, no hardware, no external action enabled.
- The tests show software behaviour on synthetic inputs. They do **not** demonstrate physical safe-stop timing:
  receiver-side stop latency (A6) must be measured on real hardware.
- Deadlines marked PROPOSED are engineering defaults, not approved values.

## A. Invalid acquisition fails closed (`rt/continuity.py`, `rt/pipeline.py`, `rt/interaction.py`)

**Before M14a:**

- `Pipeline.process` filtered and windowed every block as it came.
- A missing, repeated or late block, a timestamp jump or a bad electrode silently entered the analysis windows.
- `RingBuffer` only counted sequence gaps.

**Now:** every block passes `ContinuityMonitor.check` before filtering. Evidence is used strongest first: per-sample
counter (`Block.sample_seq`), then block counter (`Block.seq`), then device timestamps. Nothing is interpolated.

| condition | detected by | verdict | effect |
|---|---|---|---|
| missing blocks | `seq` jump | discontinuity | filter + window state reset; block starts a new segment |
| frames lost between blocks | `sample_seq` jump (block counter may look fine) | discontinuity | as above |
| frames lost inside a block | `sample_seq` not consecutive | invalid | reset; block never analysed |
| timestamp jump | first sample ≠ expected by > 0.5 sample periods | discontinuity | reset |
| irregular timestamps inside a block | `t_device_ns` spacing | invalid | reset; not analysed |
| duplicate block | same `seq` or `sample_seq` already seen | drop | not analysed; no reset (no data lost) |
| late (out-of-order) block | `seq` backwards with earlier time | drop | the gap was already handled when the later block arrived |
| device counter restart | `seq` backwards with time moving forward | discontinuity | reset |
| reconnect | `Pipeline.reconnect(why)` from the adapter | discontinuity | reset |
| bad signal quality | `Block.quality["valid"] is not True` | invalid | reset; not analysed |
| unknown signal quality | no `Block.quality` under `LIVE_POLICY` | invalid | as above |
| NaN / inf samples | finite check | invalid | as above |
| channel count change | shape | invalid | as above |

**Recovery interval.** After a reset, windows are emitted as invalid decisions until the first window that starts after the
filter has settled.

- The settle time is the number of samples until the impulse response stays below 0.1 % of its peak (`settle_samples`).
- At 2 kHz with the 20–450 Hz, order-4 band-pass that is 207 samples, i.e. 0.104 s.
- With the 0.2 s window, the first valid window ends ≥ 0.304 s after the first clean sample (`Pipeline.recovery_s`).
- A fault also emits one invalid decision immediately, so the interaction layer reacts without waiting for a window.

**Propagation.** `WindowDecision` gains `valid` (default True) and `fault` (default None). Invalid decisions have label
None and confidence 0. The interaction manager treats them as signal loss:

- `force_disarm` if anything is armed, pending or engaged. The pending command is cancelled, continuous control is
  stopped, and the state returns to DISARMED.
- In every state it restarts the activation hold, the confirmation run, the quiet period required before activation, and
  the activation strategy. Nothing observed before a fault counts afterwards.
- Invalid decisions never confirm, start or complete anything.

**Compatibility:**

- On a clean, contiguous stream the output is identical to before M14a. The stream start is not treated as a fault unless
  `settle_on_start` is set (part of `LIVE_POLICY`).
- Replay data has no quality record, so the default policy accepts it.
- **Live sessions must use `LIVE_POLICY`**, under which unknown quality fails closed.
- The recording schema (`emg-session@2`) is unchanged and raw blocks are recorded as received. Persisting adapter quality
  records needs `emg-session@3` (ADR-001 Q1), deferred until a real adapter defines its quality fields.

## B. Supervision independent of incoming decisions (`rt/supervisor.py`)

**Before M14a:**

- The `InteractionManager` arm timeout ran only when a caller delivered a decision.
- `C1Guard.tick(t_device_ns)` could in principle be called periodically. However, it measured gaps in device time, which
  stops advancing when acquisition freezes, and only `update` called it.
- If decisions stopped, no watchdog fired.

**Now:** `Supervisor` is the single, locked entry point to the interaction target (an `InteractionManager` or a `C1Guard`).
It checks deadlines on the host monotonic clock, either in its own thread (`start()`) or through explicit `check(now)`
calls (deterministic tests).

| fault | condition (PROPOSED deadline) | class | effect |
|---|---|---|---|
| acquisition freeze | no `note_block()` for > 0.25 s | transient | force disarm; decisions not forwarded until blocks and a valid decision return |
| decoder freeze / missing or invalid decisions | no valid decision for > 0.25 s while armed, pending or engaged | transient | force disarm |
| pending command during disconnect | either of the above while a command is pending | transient | pending command cancelled; it never completes after reconnection |
| receiver timeout | an action registered with `sent()` not acknowledged within 0.1 s | latched | force disarm; dispatcher kill switch; decisions ignored until `operator_reset(by)` |
| lost STOP acknowledgement | a stop registered with `sent()` not acknowledged within 0.1 s | latched | as above; a late acknowledgement does not clear it |
| kill switch | `kill(why)` | latched | as above |
| reconnection after a fault | blocks and valid decisions resume | – | transient fault clears; the target stays DISARMED |

**No automatic reactivation.**

- Every fault calls `force_disarm`, which restarts all timing runs, so arming again needs a new deliberate activation with
  its preceding quiet period.
- While a fault is latched, no decision reaches the target at all, so nothing can arm until a person resets it.

## C. Final action boundary (`rt/actions.py`, `rt/bounded.py`)

**Before M14a:**

- `require_bounded=True` checked only name, unit and cap, and it was optional.
- `'enabled'` checked only a gate record whose `interaction_config_id` string matched. Nothing tied the gate to the
  configuration actually running.

**Now:** with `ActionDispatcher(c1_policy=..., interaction_config=...)`, the dispatcher itself re-checks every command,
independently of the guard and manager.

| requirement | check in `_boundary` |
|---|---|
| approved allowlist | the label maps to a configured step; action name equal to it; on `C1_ALLOWED` |
| bounds, units, directions | `bounded=True`; unit of `C1_ALLOWED`; magnitude equal to the configured step and ≤ cap; direction equal to the configured one (pointer_step only, valid direction); no direction elsewhere |
| one action per activation | an `ARMED` state command precedes it and no action has passed since; any refusal drops the activation |
| rate limits | policy `min_interval_s` and `max_per_minute`, on the dispatcher's own host clock |
| target / session permission and expiry | `open_session(target, actions, duration_s)`; required in `'enabled'` (and whenever opened); action permitted and session unexpired |
| kill switch and fail-closed state | `kill(why)` latches (also called by the supervisor); a raising handler latches it; continuous starts always refused; stops always pass |
| binding to the reviewed configuration | `'enabled'` requires `c1_policy` + `interaction_config`, a C1 configuration, and `scope.interaction_config_sha256 == c1_config_fingerprint(policy, config)`, which hashes the policy, the interaction configuration and the compiled `C1_ALLOWED` caps |

**Migration:**

- The unbounded `'enabled'` path of M10–M13 is refused from M14a on. It had never been used: no reviewed gate exists.
- `'disabled'` and `'dry_run'` without `c1_policy`, and the M13 `require_bounded` check, behave as before.
- Two older tests that exercised the unbounded enabled path now assert that it is refused.

**No external action is enabled** by this work. A real E1b gate record (human-signed review) still does not exist.

## Test map

| file | covers |
|---|---|
| `tests/test_m14a_fail_closed.py` (20) | A: clean stream unchanged; missing block; sample gaps between and inside blocks; timestamp jump; duplicate; out-of-order; reconnect; counter restart; bad / unknown quality; NaN; irregular timestamps. Propagation: pending command cancelled by a fault and never completed; activation hold and quiet period restart; continuous control stopped; end-to-end gap through the pipeline. B: acquisition freeze; decoder freeze; invalid decisions; stale backlog during a fault; lost STOP acknowledgement latched until operator reset; receiver timeout; real supervisor thread disarming on the host clock; kill switch never re-arming |
| `tests/test_m14a_dispatch_boundary.py` (10) | C: fingerprint sensitivity; enabled binding; session and handler requirements; allowlist, bounds, units, directions; one per activation; rate limits; session permission and expiry; kill switch and stops; failing handler; guard + boundary together; legacy paths unchanged |
| `tests/test_m14a_stats_labels.py` (2) | D: APPROXIMATE labels, unchanged values, report `@7`, revision 4 untouched |
