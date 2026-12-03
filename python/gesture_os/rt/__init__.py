"""Gesture OS real-time core (M9): sensors -> acquisition -> causal processing -> decoding -> interaction -> actions/feedback.

Research-rig software only. External actions are DISABLED by default; nothing here drives hardware or injects OS input
unless a handler is explicitly registered and the dispatcher mode is set to 'enabled' (E1b, after E1a sign-off).
Clock: all host-side timing uses time.perf_counter_ns() (monotonic); device clocks are mapped with ClockSync.
"""
from .streams import StreamInfo, Block, RingBuffer, ClockSync, now_ns  # noqa: F401
