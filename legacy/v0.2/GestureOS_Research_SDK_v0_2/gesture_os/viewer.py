"""Offline native desktop 3D hand visualizer for the GOS-Hand-1 reference model.

Run: python -m gesture_os.viewer
Dependencies: numpy, matplotlib, Python's Tkinter (included with official Windows Python).
This is a synthetic, uncalibrated kinematic model: no sensor tracking is claimed.
"""
from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from .adapters import CanonicalNPZAdapter
from .demo import generate
from .schema import FINGER_NAMES, FINGERTIPS, JOINT_NAMES, HandPose
from .visualization import (
    FINGER_CHAINS, FINGER_COLORS, JOINT_RANGES_DEG, WRIST_RANGES_DEG,
    export_pose_json, frame_error_summary, import_pose_json, make_hand_pose,
    pose_preset,
)

BG = "#0d1119"
PANEL = "#151b26"
PANEL2 = "#1c2533"
FG = "#eef3fa"
MUTED = "#9ba9ba"
ACCENT = "#64ddc5"
BORDER = "#263347"


class HandViewer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("GESTURE OS  |  Hand Lab v0.2")
        self.root.geometry("1440x900")
        self.root.minsize(1100, 690)
        self.root.configure(bg=BG)
        self._configure_styles()

        self.q_vars = [tk.DoubleVar(value=0.0) for _ in range(20)]
        self.wrist_vars = [tk.DoubleVar(value=0.0) for _ in range(2)]
        self.handedness_var = tk.StringVar(value="right")
        self.show_labels = tk.BooleanVar(value=False)
        self.show_ghost = tk.BooleanVar(value=True)
        self.show_axes = tk.BooleanVar(value=True)
        self.status_text = tk.StringVar(value="Ready · Synthetic hand model · No sensors connected")
        self.dataset_source = tk.StringVar(value="Bundled synthetic reference + prediction")
        self.dataset_note = tk.StringVar(value="Load synthetic samples or open a canonical GOS .npz dataset.")
        self.frame_index = tk.IntVar(value=0)
        self.frame_details = tk.StringVar(value="")
        self._ignore_changes = False
        self._pending_draw = None
        self._play_job = None
        self.reference = []
        self.prediction = []
        self.reference_label = ""
        self.prediction_label = ""
        self._build_layout()
        self.load_synthetic()
        self.draw()

    def _configure_styles(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("Lab.TNotebook", background=BG, borderwidth=0)
        s.configure("Lab.TNotebook.Tab", background=PANEL, foreground=MUTED,
                    font=("Segoe UI", 10, "bold"), padding=(15, 10), borderwidth=0)
        s.map("Lab.TNotebook.Tab", background=[("selected", PANEL2)], foreground=[("selected", FG)])
        s.configure("Lab.TFrame", background=PANEL)
        s.configure("Lab.TLabel", background=PANEL, foreground=FG, font=("Segoe UI", 10))
        s.configure("Lab.TScrollbar", background=PANEL2, troughcolor=BG)
        s.configure("Lab.TRadiobutton", background=PANEL, foreground=FG, font=("Segoe UI", 9))
        s.map("Lab.TRadiobutton", background=[("active", PANEL)], foreground=[("active", ACCENT)])

    def _label(self, parent, text, *, size=10, fg=FG, bold=False, bg=PANEL, **kwargs):
        return tk.Label(parent, text=text, bg=bg, fg=fg,
                        font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs)

    def _button(self, parent, text, command, *, accent=False, width=None):
        return tk.Button(parent, text=text, command=command, width=width,
                         bg=ACCENT if accent else PANEL2, fg=BG if accent else FG,
                         activebackground="#82e6d2" if accent else "#2a3850",
                         activeforeground=BG if accent else FG,
                         font=("Segoe UI", 10, "bold"), bd=0, padx=11, pady=8, cursor="hand2")

    def _build_layout(self):
        header = tk.Frame(self.root, bg=BG, padx=22, pady=14)
        header.pack(fill="x")
        left = tk.Frame(header, bg=BG)
        left.pack(side="left")
        self._label(left, "GESTURE", size=21, fg=FG, bold=True, bg=BG).pack(side="left")
        self._label(left, " / OS", size=21, fg=ACCENT, bold=True, bg=BG).pack(side="left")
        self._label(left, "HAND LAB   •   v0.2", size=11, fg=MUTED, bg=BG).pack(side="left", padx=(20, 0), pady=(7, 0))
        self._label(header, "RESEARCH VIEWER  |  NO LIVE SENSOR LINK", size=10, fg="#e1bc7b", bg=BG).pack(side="right")

        controls = tk.Frame(self.root, bg=BG, padx=22, pady=4)
        controls.pack(fill="x")
        self._label(controls, "PRESETS", size=9, fg=MUTED, bold=True, bg=BG).pack(side="left", padx=(0, 8))
        for name in ("Open", "Fist", "Point", "Pinch", "Spread"):
            self._button(controls, name, lambda n=name: self.set_preset(n)).pack(side="left", padx=3)
        tk.Frame(controls, bg=BG, width=15).pack(side="left")
        self._label(controls, "HAND", size=9, fg=MUTED, bold=True, bg=BG).pack(side="left", padx=(5, 7))
        for name in ("right", "left"):
            ttk.Radiobutton(controls, text=name.title(), value=name,
                            variable=self.handedness_var, command=self.schedule_draw,
                            style="Lab.TRadiobutton").pack(side="left", padx=2)
        self._button(controls, "Reset view", self.reset_camera).pack(side="right", padx=4)
        self._button(controls, "Save PNG", self.save_png).pack(side="right", padx=4)

        main = tk.Frame(self.root, bg=BG, padx=19, pady=12)
        main.pack(fill="both", expand=True)

        sidebar = tk.Frame(main, bg=PANEL, width=386, highlightbackground=BORDER, highlightthickness=1)
        sidebar.pack(side="left", fill="y", padx=(0, 14))
        sidebar.pack_propagate(False)

        self.tabs = ttk.Notebook(sidebar, style="Lab.TNotebook")
        self.tabs.pack(fill="both", expand=True)
        self.editor_tab = tk.Frame(self.tabs, bg=PANEL)
        self.dataset_tab = tk.Frame(self.tabs, bg=PANEL)
        self.tabs.add(self.editor_tab, text="Pose editor")
        self.tabs.add(self.dataset_tab, text="Dataset explorer")
        self.tabs.bind("<<NotebookTabChanged>>", self._tab_changed)
        self._make_editor_tab()
        self._make_dataset_tab()

        right = tk.Frame(main, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        right.pack(side="left", fill="both", expand=True)
        plot_head = tk.Frame(right, bg=PANEL, padx=17, pady=10)
        plot_head.pack(fill="x")
        self._label(plot_head, "3D HAND VIEW", size=12, bold=True).pack(side="left")
        self._label(plot_head, "Drag to rotate  ·  Scroll to zoom", size=9, fg=MUTED).pack(side="right")
        self.fig = Figure(figsize=(9, 7), dpi=95, facecolor=PANEL)
        self.ax = self.fig.add_subplot(111, projection="3d")
        self.camera = (20, -67)
        self.chart = FigureCanvasTkAgg(self.fig, master=right)
        self.chart.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
        self.chart.get_tk_widget().pack(fill="both", expand=True, padx=5)
        bar = tk.Frame(right, bg=PANEL)
        bar.pack(fill="x", padx=12, pady=(0, 5))
        NavigationToolbar2Tk(self.chart, bar, pack_toolbar=False).pack(side="left")
        self._label(bar, "m / rad internally · illustrative anatomy", size=9, fg=MUTED).pack(side="right")
        opts = tk.Frame(right, bg=PANEL, padx=14, pady=9)
        opts.pack(fill="x")
        tk.Checkbutton(opts, text="Landmark IDs", variable=self.show_labels, command=self.schedule_draw,
                       bg=PANEL, fg=FG, selectcolor=PANEL2, activebackground=PANEL, activeforeground=FG).pack(side="left")
        tk.Checkbutton(opts, text="Axes", variable=self.show_axes, command=self.schedule_draw,
                       bg=PANEL, fg=FG, selectcolor=PANEL2, activebackground=PANEL, activeforeground=FG).pack(side="left", padx=12)
        tk.Checkbutton(opts, text="Comparison overlay", variable=self.show_ghost, command=self.schedule_draw,
                       bg=PANEL, fg=FG, selectcolor=PANEL2, activebackground=PANEL, activeforeground=FG).pack(side="left")
        self._label(right, "Gesture OS / GOS-Hand-1 · Not anatomically validated · No body measurements inferred",
                    size=9, fg=MUTED).pack(anchor="w", padx=14, pady=(0, 12))

        status = tk.Frame(self.root, bg=BG, padx=23, pady=8)
        status.pack(fill="x")
        tk.Label(status, textvariable=self.status_text, bg=BG, fg=ACCENT,
                 font=("Segoe UI", 9)).pack(side="left")
        self._label(status, "20 joint parameters  ·  2 wrist angles  ·  21 landmarks", size=9, fg=MUTED, bg=BG).pack(side="right")

    def _scroll_area(self, parent):
        outer = tk.Frame(parent, bg=PANEL)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=PANEL, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview, style="Vertical.TScrollbar")
        inner = tk.Frame(canvas, bg=PANEL)
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(window_id, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        # Mouse wheel is bound on hover only; avoid stealing wheel from the 3D canvas.
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", lambda ev: canvas.yview_scroll(-int(ev.delta/120), "units")))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))
        return inner

    def _make_editor_tab(self):
        panel = self._scroll_area(self.editor_tab)
        self._label(panel, "Adjust hand articulation", size=13, bold=True).pack(anchor="w", padx=17, pady=(17, 3))
        self._label(panel, "Angle sliders are illustrative—not validated human ROM limits.", size=9, fg=MUTED, wraplength=335, justify="left").pack(anchor="w", padx=17, pady=(0, 10))
        for finger_idx, finger in enumerate(FINGER_NAMES):
            card = tk.Frame(panel, bg=PANEL2, padx=12, pady=9)
            card.pack(fill="x", padx=12, pady=6)
            self._label(card, finger.upper(), size=10, fg=FINGER_COLORS[finger], bold=True, bg=PANEL2).pack(anchor="w", pady=(0, 5))
            for local_idx in range(4):
                idx = finger_idx * 4 + local_idx
                self._add_slider(card, JOINT_NAMES[idx].split(finger+'_')[-1].replace('_',' ').title(), self.q_vars[idx], JOINT_RANGES_DEG[idx])
        card = tk.Frame(panel, bg=PANEL2, padx=12, pady=9)
        card.pack(fill="x", padx=12, pady=6)
        self._label(card, "WRIST ARTICULATION", size=10, fg=ACCENT, bold=True, bg=PANEL2).pack(anchor="w")
        for label, var, bounds in zip(("Flexion / extension", "Radial / ulnar deviation"), self.wrist_vars, WRIST_RANGES_DEG):
            self._add_slider(card, label, var, bounds)
        footer = tk.Frame(panel, bg=PANEL, padx=12, pady=11)
        footer.pack(fill="x")
        self._button(footer, "Export JSON", self.save_pose_json, accent=True).pack(side="left", padx=(0, 6))
        self._button(footer, "Import JSON", self.open_pose_json).pack(side="left")
        footer2 = tk.Frame(panel, bg=PANEL, padx=12, pady=0)
        footer2.pack(fill="x")
        self._button(footer2, "Save canonical .npz", self.save_pose_npz).pack(side="left")

    def _add_slider(self, parent, name, var, bounds):
        top = tk.Frame(parent, bg=PANEL2)
        top.pack(fill="x", pady=(4, 0))
        self._label(top, name, size=9, bg=PANEL2).pack(side="left")
        val_label = self._label(top, "0°", size=9, fg=ACCENT, bg=PANEL2)
        val_label.pack(side="right")
        def update(*_):
            val_label.config(text=f"{var.get():+.0f}°")
            self.schedule_draw()
        var.trace_add("write", update)
        update()
        scale = tk.Scale(parent, variable=var, from_=bounds[0], to=bounds[1], orient="horizontal",
                         resolution=1, length=310, showvalue=False, bg=PANEL2, fg=FG,
                         troughcolor="#314056", activebackground=ACCENT,
                         highlightthickness=0, bd=0, sliderlength=13,
                         command=lambda _: None)
        scale.pack(fill="x")

    def _make_dataset_tab(self):
        panel = tk.Frame(self.dataset_tab, bg=PANEL, padx=16, pady=14)
        panel.pack(fill="both", expand=True)
        self._label(panel, "Inspect recorded pose sequences", size=13, bold=True).pack(anchor="w")
        self._label(panel, "Default data is synthetic; imported .npz may be measured or modeled. Frame and provenance are not inferred.",
                    size=9, fg=MUTED, wraplength=325, justify="left").pack(anchor="w", pady=(4, 16))
        self._button(panel, "Load bundled synthetic pair", self.load_synthetic, accent=True).pack(fill="x", pady=4)
        self._button(panel, "Open canonical .npz file…", self.open_npz).pack(fill="x", pady=4)
        self._label(panel, "DATA SOURCE", size=9, fg=MUTED, bold=True).pack(anchor="w", pady=(18, 5))
        tk.Label(panel, textvariable=self.dataset_note, bg=PANEL, fg=FG,
                 font=("Segoe UI", 10), wraplength=315, justify="left").pack(anchor="w")
        self._label(panel, "SAMPLE INDEX", size=9, fg=MUTED, bold=True).pack(anchor="w", pady=(20, 0))
        self.frame_scale = tk.Scale(panel, from_=0, to=119, orient="horizontal", variable=self.frame_index,
                                    command=lambda _: self._frame_changed(), resolution=1, showvalue=True,
                                    bg=PANEL, fg=ACCENT, troughcolor="#314056",
                                    highlightthickness=0, bd=0)
        self.frame_scale.pack(fill="x", pady=4)
        controls = tk.Frame(panel, bg=PANEL)
        controls.pack(fill="x", pady=7)
        self.play_button = self._button(controls, "▶ Play sequence", self.toggle_play)
        self.play_button.pack(side="left", padx=(0, 8))
        self._button(controls, "Previous", lambda: self.step_frame(-1)).pack(side="left", padx=2)
        self._button(controls, "Next", lambda: self.step_frame(1)).pack(side="left", padx=2)
        self._label(panel, "FRAME DETAILS", size=9, fg=MUTED, bold=True).pack(anchor="w", pady=(20, 8))
        tk.Label(panel, textvariable=self.frame_details, bg=PANEL2, fg=FG, justify="left",
                 font=("Consolas", 10), padx=12, pady=12,
                 wraplength=315).pack(fill="x", anchor="w")
        self._label(panel, "A JSON evaluation summary has no 3D poses. Import the generated synthetic_reference.npz instead.",
                    size=9, fg=MUTED, wraplength=320, justify="left").pack(anchor="w", pady=(22, 0))

    def _tab_changed(self, _event=None):
        self.stop_play()
        self.schedule_draw()

    def is_dataset_tab(self):
        return self.tabs.index(self.tabs.select()) == 1

    def schedule_draw(self, *_):
        if self._ignore_changes:
            return
        if self._pending_draw is not None:
            self.root.after_cancel(self._pending_draw)
        self._pending_draw = self.root.after(45, self.draw)

    def set_preset(self, name):
        self.stop_play()
        self.tabs.select(self.editor_tab)
        self._ignore_changes = True
        q = np.rad2deg(pose_preset(name))
        for var, angle in zip(self.q_vars, q):
            var.set(float(angle))
        self._ignore_changes = False
        self.status_text.set(f"{name} preset loaded · Illustrative forward kinematics")
        self.schedule_draw()

    def get_current_pose(self):
        q = np.deg2rad([v.get() for v in self.q_vars])
        w = np.deg2rad([v.get() for v in self.wrist_vars])
        return make_hand_pose(q, w, self.handedness_var.get())

    def reset_camera(self):
        self.camera = (20, -67)
        self.ax.view_init(elev=self.camera[0], azim=self.camera[1])
        self.schedule_draw()

    def load_synthetic(self):
        self.stop_play()
        try:
            # Regenerate deterministically, not trusting unknown native dataset paths.
            self.reference, self.prediction = generate()
            self.reference_label = "Synthetic truth"
            self.prediction_label = "Perturbed synthetic prediction"
            self.dataset_source.set("Bundled synthetic reference + prediction")
            self.dataset_note.set("Synthetic FK example · 120 frames · 60 Hz. Not measured sensor tracking.")
            self.frame_index.set(0)
            self.frame_scale.configure(to=len(self.reference)-1)
            self.schedule_draw()
        except Exception as exc:
            messagebox.showerror("Dataset error", str(exc))

    def open_npz(self):
        self.stop_play()
        path = filedialog.askopenfilename(title="Open canonical GOS pose sequence", filetypes=[("Canonical NPZ", "*.npz")])
        if not path:
            return
        try:
            if Path(path).stat().st_size > 40_000_000:
                raise ValueError("For this viewer, please use an NPZ sequence under 40 MB")
            poses = CanonicalNPZAdapter.read(path)
            if not poses:
                raise ValueError("No hand poses in file")
            if any(p.handedness != poses[0].handedness or p.frame != poses[0].frame for p in poses):
                raise ValueError("Dataset must have a consistent frame and handedness")
            if len(poses) > 50_000:
                raise ValueError("Viewer accepts at most 50,000 poses per sequence")
        except Exception as exc:
            messagebox.showerror("Cannot open dataset", str(exc))
            return
        self.reference = poses
        self.prediction = []
        self.reference_label = "Loaded canonical pose"
        self.prediction_label = ""
        self.frame_index.set(0)
        self.frame_scale.configure(to=len(self.reference)-1)
        self.dataset_source.set(Path(path).name)
        self.dataset_note.set(f"{Path(path).name} · {len(poses)} samples · frame={poses[0].frame!r} · provenance not verified")
        self.tabs.select(self.dataset_tab)
        self.status_text.set("Loaded canonical NPZ · Origin and accuracy are not independently verified")
        self.schedule_draw()

    def _frame_changed(self):
        self.schedule_draw()

    def step_frame(self, direction):
        if not self.reference:
            return
        self.frame_index.set(max(0, min(len(self.reference)-1, self.frame_index.get()+direction)))
        self.schedule_draw()

    def toggle_play(self):
        if self._play_job is not None:
            self.stop_play()
        elif self.reference:
            self.play_button.configure(text="❚❚ Pause")
            self._advance_play()

    def _advance_play(self):
        self._play_job = None
        if not self.is_dataset_tab() or not self.reference:
            self.stop_play()
            return
        if self.frame_index.get() >= len(self.reference)-1:
            self.frame_index.set(0)
        else:
            self.frame_index.set(self.frame_index.get()+1)
        self.schedule_draw()
        self._play_job = self.root.after(75, self._advance_play)

    def stop_play(self):
        if self._play_job is not None:
            self.root.after_cancel(self._play_job)
            self._play_job = None
        if hasattr(self, "play_button"):
            self.play_button.configure(text="▶ Play sequence")

    def save_pose_json(self):
        path = filedialog.asksaveasfilename(title="Export synthetic pose", defaultextension=".json",
                                             filetypes=[("JSON", "*.json")], initialfile="gesture_os_pose.json")
        if not path:
            return
        try:
            q = np.deg2rad([v.get() for v in self.q_vars])
            w = np.deg2rad([v.get() for v in self.wrist_vars])
            Path(path).write_text(export_pose_json(q, w, self.handedness_var.get()), encoding="utf-8")
            self.status_text.set(f"Exported synthetic pose: {Path(path).name}")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def save_pose_npz(self):
        path = filedialog.asksaveasfilename(title="Save canonical NPZ pose", defaultextension=".npz",
                                             filetypes=[("Canonical NPZ", "*.npz")], initialfile="gesture_os_pose.npz")
        if not path:
            return
        try:
            CanonicalNPZAdapter.write(path, [self.get_current_pose()])
            self.status_text.set(f"Saved one synthetic canonical NPZ sample: {Path(path).name}")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def open_pose_json(self):
        path = filedialog.askopenfilename(title="Import a visualizer pose JSON", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            if Path(path).stat().st_size > 500_000:
                raise ValueError("Pose JSON exceeds 500 KB")
            q, w, hand = import_pose_json(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            messagebox.showerror("Cannot import pose", str(exc))
            return
        self._ignore_changes = True
        for var, angle in zip(self.q_vars, np.rad2deg(q)):
            var.set(float(angle))
        for var, angle in zip(self.wrist_vars, np.rad2deg(w)):
            var.set(float(angle))
        self.handedness_var.set(hand)
        self._ignore_changes = False
        self.tabs.select(self.editor_tab)
        self.status_text.set("Imported GOS-Hand-1 synthetic pose; geometry remains illustrative")
        self.schedule_draw()

    def save_png(self):
        path = filedialog.asksaveasfilename(title="Export current 3D view", defaultextension=".png",
                                             filetypes=[("PNG image", "*.png")], initialfile="gesture_os_hand_view.png")
        if path:
            try:
                self.fig.savefig(path, dpi=160, facecolor=self.fig.get_facecolor(), bbox_inches="tight")
                self.status_text.set(f"Saved screenshot: {Path(path).name}")
            except Exception as exc:
                messagebox.showerror("Image export failed", str(exc))

    def _plot_pose(self, pose: HandPose, *, ghost=False, label=""):
        xyz = pose.landmarks_m * 1000
        valid = pose.landmark_valid
        for finger, chain in FINGER_CHAINS.items():
            color = FINGER_COLORS[finger] if not ghost else "#9aaac0"
            for a, b in zip(chain[:-1], chain[1:]):
                if valid[a] and valid[b]:
                    pts = xyz[[a, b]]
                    self.ax.plot(pts[:,0], pts[:,1], pts[:,2],
                                 color=color, linewidth=1.9 if ghost else 3.8,
                                 alpha=0.33 if ghost else 0.99)
            indices = [j for j in chain if valid[j]]
            if indices:
                pts = xyz[indices]
                self.ax.scatter(pts[:,0], pts[:,1], pts[:,2],
                                color=color, s=16 if ghost else 43,
                                depthshade=False, alpha=0.40 if ghost else 0.98)
        if not ghost and all(valid[j] for j in (0, 5, 9, 13, 17)):
            # A translucent polygon clarifies the palm; it is schematic, not a surface mesh.
            palm = xyz[[0, 5, 9, 13, 17]]
            self.ax.add_collection3d(Poly3DCollection(
                [palm], facecolors="#46738a", edgecolors="#658297",
                alpha=0.12, linewidths=0.65))
        if self.show_labels.get() and not ghost:
            for i, point in enumerate(xyz):
                if valid[i]:
                    self.ax.text(*(point + np.array([3, 4, 3])), str(i), color="#d7deeb", fontsize=8)

    def draw(self):
        self._pending_draw = None
        # Retain manual 3D rotation while changing joint sliders.
        try:
            elev, azim = float(self.ax.elev), float(self.ax.azim)
        except (AttributeError, ValueError):
            elev, azim = self.camera
        if not np.isfinite(elev) or not np.isfinite(azim):
            elev, azim = self.camera
        self.ax.clear()
        self.ax.set_facecolor(PANEL)
        self.ax.view_init(elev=elev, azim=azim)
        self.ax.set_proj_type("persp")
        self.ax.set_box_aspect((1.2, 1.5, 0.85), zoom=1.23)
        self.ax.set_xlim(-118, 118)
        self.ax.set_ylim(-25, 220)
        self.ax.set_zlim(-110, 85)
        self.ax.tick_params(axis="both", colors=MUTED, labelsize=7)
        if self.show_axes.get():
            self.ax.set_xlabel("x · lateral (mm)", color=MUTED, labelpad=8, fontsize=9)
            self.ax.set_ylabel("y · distal (mm)", color=MUTED, labelpad=8, fontsize=9)
            self.ax.set_zlabel("z · dorsal (mm)", color=MUTED, labelpad=8, fontsize=9)
        else:
            self.ax.set_axis_off()
        for axis in (self.ax.xaxis, self.ax.yaxis, self.ax.zaxis):
            axis.pane.fill = False
            axis.pane.set_edgecolor(BORDER)
            axis.line.set_color(BORDER)
        self.ax.grid(False)
        if self.is_dataset_tab() and self.reference:
            i = min(max(int(self.frame_index.get()), 0), len(self.reference)-1)
            ref = self.reference[i]
            self._plot_pose(ref)
            details = [f"Frame: {i+1}/{len(self.reference)}", f"Timestamp: {ref.timestamp_ns} ns",
                       f"Frame coordinates: {ref.frame}", f"Hand: {ref.handedness}",
                       f"Valid landmarks: {int(ref.landmark_valid.sum())}/21",
                       f"Joint angles: {int(ref.joint_valid.sum())}/20"]
            if self.prediction and i < len(self.prediction) and self.show_ghost.get():
                pred = self.prediction[i]
                try:
                    metrics = frame_error_summary(ref, pred)
                    self._plot_pose(pred, ghost=True)
                    details.extend(["", "Synthetic comparison:",
                                    f"Landmark: {metrics['landmark_error_mm']:.2f} mm",
                                    f"Fingertip: {metrics['fingertip_error_mm']:.2f} mm",
                                    f"Angle MAE: {metrics['angle_mae_deg']:.2f}°"])
                except (ValueError, TypeError) as exc:
                    details.append(f"Comparison not valid: {exc}")
            self.frame_details.set("\n".join(details))
            title = f"Dataset pose · {i+1}/{len(self.reference)} · {ref.frame} frame"
        else:
            pose = self.get_current_pose()
            self._plot_pose(pose)
            title = f"GOS-Hand-1 | {pose.handedness.title()} | Synthetic FK"
        self.ax.set_title(title, color=FG, fontsize=12, pad=18)
        self.chart.draw_idle()


def main():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise SystemExit("A desktop display and Tkinter are required. On Windows install Python from python.org. " + str(exc))
    HandViewer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
