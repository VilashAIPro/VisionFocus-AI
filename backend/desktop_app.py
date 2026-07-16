"""
VisionFocus AI – Standalone Desktop Application
================================================
Full-screen Python GUI using CustomTkinter.
Runs eye tracking + shows live stats while you use any other software.

Run:  python desktop_app.py
"""

import sys
import io
import time
import threading
import queue
import datetime
import sqlite3
import json
import os

# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import cv2
import numpy as np
import customtkinter as ctk
from PIL import Image, ImageTk, ImageDraw, ImageFont

from eye_tracker import EyeTracker
from focus_score import FocusCalculator
from cheating_detection import CheatingDetector
import database as db

# ── Theme ────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

NAVY    = "#050d1a"
NAVY2   = "#0a1628"
CARD    = "#0f2040"
BORDER  = "#152a52"
CYAN    = "#22d3ee"
CYAN2   = "#06b6d4"
EMERALD = "#34d399"
AMBER   = "#fbbf24"
ROSE    = "#fb7185"
INDIGO  = "#818cf8"
TEXT    = "#e2e8f0"
MUTED   = "#64748b"

# ── Data queue from tracking thread → UI ─────────────────────────────────────
data_queue: queue.Queue = queue.Queue(maxsize=5)


# ─────────────────────────────────────────────────────────────────────────────
#  Tracking Thread
# ─────────────────────────────────────────────────────────────────────────────

class TrackingThread(threading.Thread):
    def __init__(self, session_id: str):
        super().__init__(daemon=True)
        self.session_id   = session_id
        self.running      = True
        self.tracker      = EyeTracker()
        self.calculator   = FocusCalculator(session_id)
        self.detector     = CheatingDetector()
        self.cap          = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        self.last_frame   = None
        self.last_alert   = None

    def run(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            frame = cv2.flip(frame, 1)

            try:
                gaze  = self.tracker.process_frame(frame)
                stats = self.calculator.update(gaze)
                stats.blink_count      = self.tracker.blink_count
                stats.duration_seconds = time.time() - stats.start_time
                alert = self.detector.analyze(
                    gaze, self.tracker.blink_count, stats.duration_seconds
                )
                if alert:
                    stats.alert_count  = self.detector.alert_count
                    self.last_alert    = alert

                debug_frame = self.tracker.draw_debug(frame, gaze)
                self.last_frame = debug_frame

                payload = {
                    "gaze":    gaze,
                    "stats":   self.calculator.to_dict(),
                    "alert":   alert,
                    "frame":   debug_frame.copy(),
                    "blinks":  self.tracker.blink_count,
                    "alerts":  self.detector.alert_count,
                }
                payload["stats"]["blink_count"]  = self.tracker.blink_count
                payload["stats"]["alert_count"]  = self.detector.alert_count

                # Push to queue (non-blocking, drop frame if full)
                try:
                    data_queue.put_nowait(payload)
                except queue.Full:
                    pass

            except Exception as e:
                print(f"[Tracker] Error: {e}")

            time.sleep(1 / 20)   # ~20 FPS

    def stop(self) -> dict:
        self.running = False
        time.sleep(0.3)
        stats_dict = self.calculator.to_dict()
        stats_dict["blink_count"] = self.tracker.blink_count
        stats_dict["alert_count"] = self.detector.alert_count
        alerts = self.detector.all_alerts
        db.save_session(stats_dict, alerts)
        self.tracker.release()
        self.cap.release()
        return stats_dict


# ─────────────────────────────────────────────────────────────────────────────
#  Helper widgets
# ─────────────────────────────────────────────────────────────────────────────

class GaugeCanvas(ctk.CTkCanvas):
    """Circular SVG-style focus gauge drawn on a CTkCanvas."""
    def __init__(self, master, size=200, **kw):
        super().__init__(master, width=size, height=size,
                         bg=NAVY, highlightthickness=0, **kw)
        self.size   = size
        self.cx     = size // 2
        self.cy     = size // 2
        self.radius = size // 2 - 18
        self._score = 0
        self._draw(0)

    def _score_color(self, s):
        if s >= 75: return EMERALD
        if s >= 50: return AMBER
        return ROSE

    def _draw(self, score):
        self.delete("all")
        s = self.size
        cx, cy, r = self.cx, self.cy, self.radius
        color = self._score_color(score)

        # Track ring
        self.create_oval(cx-r, cy-r, cx+r, cy+r,
                         outline="#1e3a5f", width=14)

        # Score arc  (start=-90 = top, extent = fraction * 360)
        extent = (score / 100) * 359.9
        if extent > 0:
            self.create_arc(cx-r, cy-r, cx+r, cy+r,
                            start=90, extent=-extent,
                            outline=color, width=14,
                            style="arc")

        # Glow dot at arc tip
        import math
        angle_rad = math.radians(90 - extent)
        dx = cx + r * math.cos(angle_rad)
        dy = cy - r * math.sin(angle_rad)
        if extent > 2:
            self.create_oval(dx-7, dy-7, dx+7, dy+7,
                             fill=color, outline="")

        # Center text
        self.create_text(cx, cy - 10,
                         text=f"{int(score)}",
                         font=("Inter", 38, "bold"),
                         fill=TEXT)
        self.create_text(cx, cy + 22,
                         text="FOCUS %",
                         font=("Inter", 10),
                         fill=MUTED)

    def set_score(self, score):
        if int(score) != int(self._score):
            self._score = score
            self._draw(score)


class StatBox(ctk.CTkFrame):
    """A labelled metric card."""
    def __init__(self, master, label, value="--", color=CYAN, **kw):
        super().__init__(master, fg_color=CARD,
                         corner_radius=12,
                         border_width=1, border_color=BORDER, **kw)
        self._color = color
        self.lbl_val = ctk.CTkLabel(self, text=value,
                                     font=("Inter", 26, "bold"),
                                     text_color=color)
        self.lbl_val.pack(pady=(14, 2))
        ctk.CTkLabel(self, text=label,
                     font=("Inter", 11),
                     text_color=MUTED).pack(pady=(0, 14))

    def set(self, value, color=None):
        self.lbl_val.configure(text=str(value))
        if color:
            self.lbl_val.configure(text_color=color)


class AlertBox(ctk.CTkFrame):
    """Scrollable alert log."""
    def __init__(self, master, **kw):
        super().__init__(master, fg_color=CARD,
                         corner_radius=12,
                         border_width=1, border_color=BORDER, **kw)
        ctk.CTkLabel(self, text="  ALERT LOG",
                     font=("Inter", 11, "bold"),
                     text_color=MUTED,
                     anchor="w").pack(fill="x", padx=12, pady=(12, 6))
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=NAVY2,
                                              corner_radius=8)
        self.scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._empty = ctk.CTkLabel(self.scroll,
                                    text="No alerts yet  ✓",
                                    font=("Inter", 12),
                                    text_color=EMERALD)
        self._empty.pack(pady=20)
        self._count = 0

    def add(self, alert):
        if self._count == 0:
            self._empty.destroy()

        colors = {"HIGH": ROSE, "MEDIUM": AMBER, "LOW": CYAN, "INFO": INDIGO}
        c = colors.get(alert.level, MUTED)
        ts = datetime.datetime.fromtimestamp(alert.timestamp).strftime("%H:%M:%S")

        row = ctk.CTkFrame(self.scroll, fg_color=NAVY, corner_radius=8)
        row.pack(fill="x", pady=2, padx=2)

        ctk.CTkLabel(row, text=f"[{alert.level}]",
                     font=("Inter", 10, "bold"),
                     text_color=c, width=60).pack(side="left", padx=(8, 4), pady=6)
        ctk.CTkLabel(row, text=alert.message,
                     font=("Inter", 11),
                     text_color=TEXT,
                     wraplength=340, justify="left").pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(row, text=ts,
                     font=("Inter", 9),
                     text_color=MUTED).pack(side="right", padx=8)

        self._count += 1
        # Keep last 30
        children = self.scroll.winfo_children()
        if len(children) > 30:
            children[0].destroy()


# ─────────────────────────────────────────────────────────────────────────────
#  Main Application Window
# ─────────────────────────────────────────────────────────────────────────────

class VisionFocusApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VisionFocus AI  |  Eye Movement & Focus Tracker")
        self.geometry("1280x800")
        self.minsize(1100, 700)
        self.configure(fg_color=NAVY)

        db.init_db()

        self._thread: TrackingThread | None = None
        self._running = False
        self._session_alerts = []

        self._build_ui()
        self._poll()   # start polling queue

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Top bar ──────────────────────────────────────────────────────────
        topbar = ctk.CTkFrame(self, fg_color=NAVY2,
                               corner_radius=0, height=64)
        topbar.pack(fill="x", side="top")
        topbar.pack_propagate(False)

        # Logo
        logo_frame = ctk.CTkFrame(topbar, fg_color=CYAN2,
                                   corner_radius=10, width=40, height=40)
        logo_frame.pack(side="left", padx=(20, 10), pady=12)
        logo_frame.pack_propagate(False)
        ctk.CTkLabel(logo_frame, text="V", font=("Inter", 20, "bold"),
                     text_color=NAVY).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(topbar, text="VisionFocus AI",
                     font=("Inter", 20, "bold"),
                     text_color=TEXT).pack(side="left")
        ctk.CTkLabel(topbar, text="  Eye Movement & Focus Tracking System",
                     font=("Inter", 12),
                     text_color=MUTED).pack(side="left", pady=5)

        # Status indicator
        self.lbl_status_dot = ctk.CTkLabel(topbar, text="●",
                                            font=("Inter", 14),
                                            text_color=MUTED)
        self.lbl_status_dot.pack(side="right", padx=(0, 6))
        self.lbl_status_text = ctk.CTkLabel(topbar, text="IDLE",
                                             font=("Inter", 11, "bold"),
                                             text_color=MUTED)
        self.lbl_status_text.pack(side="right", padx=(0, 20))

        # ── Tab view ─────────────────────────────────────────────────────────
        self.tabs = ctk.CTkTabview(self, fg_color=NAVY,
                                    segmented_button_fg_color=NAVY2,
                                    segmented_button_selected_color=CYAN2,
                                    segmented_button_selected_hover_color=CYAN,
                                    segmented_button_unselected_hover_color=BORDER)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=(8, 16))

        self.tabs.add("Live Monitor")
        self.tabs.add("Session History")

        self._build_live_tab(self.tabs.tab("Live Monitor"))
        self._build_history_tab(self.tabs.tab("Session History"))

    # ── Live Monitor tab ──────────────────────────────────────────────────────

    def _build_live_tab(self, parent):
        parent.configure(fg_color=NAVY)

        # ── Control bar ──────────────────────────────────────────────────────
        ctrl = ctk.CTkFrame(parent, fg_color=NAVY2, corner_radius=12)
        ctrl.pack(fill="x", pady=(0, 12))

        self.btn_start = ctk.CTkButton(
            ctrl, text="▶  Start Session",
            font=("Inter", 13, "bold"),
            fg_color=CYAN2, hover_color=CYAN,
            text_color=NAVY, corner_radius=10,
            width=160, height=40,
            command=self._start_session
        )
        self.btn_start.pack(side="left", padx=16, pady=12)

        self.btn_stop = ctk.CTkButton(
            ctrl, text="■  Stop Session",
            font=("Inter", 13, "bold"),
            fg_color=ROSE, hover_color="#f43f5e",
            text_color="white", corner_radius=10,
            width=160, height=40,
            state="disabled",
            command=self._stop_session
        )
        self.btn_stop.pack(side="left", padx=(0, 16), pady=12)

        self.lbl_session = ctk.CTkLabel(ctrl, text="No active session",
                                         font=("Inter", 11),
                                         text_color=MUTED)
        self.lbl_session.pack(side="left", padx=8)

        self.lbl_duration = ctk.CTkLabel(ctrl, text="",
                                          font=("Inter", 13, "bold"),
                                          text_color=CYAN)
        self.lbl_duration.pack(side="right", padx=20)

        # ── Main content: left + right ────────────────────────────────────────
        content = ctk.CTkFrame(parent, fg_color=NAVY)
        content.pack(fill="both", expand=True)

        # Left column
        left = ctk.CTkFrame(content, fg_color=NAVY, width=320)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)

        # Gauge
        gauge_card = ctk.CTkFrame(left, fg_color=CARD,
                                   corner_radius=16,
                                   border_width=1, border_color=BORDER)
        gauge_card.pack(fill="x", pady=(0, 10))
        self.gauge = GaugeCanvas(gauge_card, size=220)
        self.gauge.pack(pady=20)

        self.lbl_focus_status = ctk.CTkLabel(
            gauge_card, text="Idle",
            font=("Inter", 15, "bold"),
            text_color=MUTED
        )
        self.lbl_focus_status.pack(pady=(0, 16))

        # Gaze direction indicator
        gaze_card = ctk.CTkFrame(left, fg_color=CARD,
                                  corner_radius=16,
                                  border_width=1, border_color=BORDER)
        gaze_card.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(gaze_card, text="GAZE DIRECTION",
                     font=("Inter", 10, "bold"),
                     text_color=MUTED).pack(pady=(12, 4))

        # 3x3 direction grid
        self._dir_labels = {}
        arrows = [
            ("", None), ("Up", "↑"), ("", None),
            ("Left", "←"), ("Center", "●"), ("Right", "→"),
            ("", None), ("Down", "↓"), ("", None),
        ]
        grid_frame = ctk.CTkFrame(gaze_card, fg_color=NAVY2, corner_radius=8)
        grid_frame.pack(padx=16, pady=8, fill="x")
        for i, (d, sym) in enumerate(arrows):
            row, col = divmod(i, 3)
            if sym:
                lbl = ctk.CTkLabel(grid_frame, text=sym,
                                    font=("Inter", 20),
                                    text_color=MUTED,
                                    width=60, height=44)
                lbl.grid(row=row, column=col, padx=4, pady=4)
                self._dir_labels[d] = lbl
            else:
                ctk.CTkFrame(grid_frame, fg_color="transparent",
                              width=60, height=44).grid(row=row, column=col)

        self.lbl_gaze_text = ctk.CTkLabel(gaze_card, text="—",
                                           font=("Inter", 13, "bold"),
                                           text_color=MUTED)
        self.lbl_gaze_text.pack(pady=(0, 12))

        # Webcam preview
        cam_card = ctk.CTkFrame(left, fg_color=CARD,
                                 corner_radius=16,
                                 border_width=1, border_color=BORDER)
        cam_card.pack(fill="both", expand=True)
        ctk.CTkLabel(cam_card, text="WEBCAM PREVIEW",
                     font=("Inter", 10, "bold"),
                     text_color=MUTED).pack(pady=(12, 4))
        self.cam_label = ctk.CTkLabel(cam_card, text="Webcam off",
                                       font=("Inter", 12),
                                       text_color=MUTED)
        self.cam_label.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # ── Right column ──────────────────────────────────────────────────────
        right = ctk.CTkFrame(content, fg_color=NAVY)
        right.pack(side="left", fill="both", expand=True)

        # Stat cards row
        stats_row = ctk.CTkFrame(right, fg_color=NAVY)
        stats_row.pack(fill="x", pady=(0, 10))

        self.stat_time       = StatBox(stats_row, "Attention Time",   color=CYAN)
        self.stat_blinks     = StatBox(stats_row, "Blink Count",      color=INDIGO)
        self.stat_distracts  = StatBox(stats_row, "Distractions",     color=AMBER)
        self.stat_alerts     = StatBox(stats_row, "Alerts Fired",     color=ROSE)
        self.stat_faces      = StatBox(stats_row, "Faces Detected",   color=EMERALD)

        for s in [self.stat_time, self.stat_blinks, self.stat_distracts,
                   self.stat_alerts, self.stat_faces]:
            s.pack(side="left", fill="both", expand=True, padx=4)

        # Head pose row
        pose_row = ctk.CTkFrame(right, fg_color=NAVY)
        pose_row.pack(fill="x", pady=(0, 10))

        for label, attr, color in [
            ("Head Yaw (L/R°)", "_pose_yaw",   CYAN),
            ("Head Pitch (U/D°)", "_pose_pitch", INDIGO),
            ("Left EAR",  "_ear_left",  EMERALD),
            ("Right EAR", "_ear_right", EMERALD),
        ]:
            box = StatBox(pose_row, label, "0.0", color)
            box.pack(side="left", fill="both", expand=True, padx=4)
            setattr(self, attr, box)

        # Alert log
        self.alert_box = AlertBox(right)
        self.alert_box.pack(fill="both", expand=True)

    # ── Session History tab ───────────────────────────────────────────────────

    def _build_history_tab(self, parent):
        parent.configure(fg_color=NAVY)

        top = ctk.CTkFrame(parent, fg_color=NAVY)
        top.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(top, text="Past Sessions",
                     font=("Inter", 16, "bold"),
                     text_color=TEXT).pack(side="left")
        ctk.CTkButton(top, text="Refresh", width=100, height=34,
                       fg_color=BORDER, hover_color=CARD,
                       text_color=CYAN, corner_radius=8,
                       command=self._load_history).pack(side="right")

        # Summary cards
        summ = ctk.CTkFrame(parent, fg_color=NAVY)
        summ.pack(fill="x", pady=(0, 12))
        self.h_total   = StatBox(summ, "Total Sessions",   "0", CYAN)
        self.h_avg     = StatBox(summ, "Avg Focus Score",  "0%", EMERALD)
        self.h_alerts  = StatBox(summ, "Total Alerts",     "0", ROSE)
        self.h_blinks  = StatBox(summ, "Total Blinks",     "0", INDIGO)
        for w in [self.h_total, self.h_avg, self.h_alerts, self.h_blinks]:
            w.pack(side="left", fill="both", expand=True, padx=4)

        # Table header
        header = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=8, height=36)
        header.pack(fill="x", pady=(0, 4))
        header.pack_propagate(False)
        for col, w in zip(
            ["Session ID", "Date & Time", "Duration", "Focus Score",
             "Blinks", "Distractions", "Alerts"],
            [120, 200, 100, 110, 80, 110, 80]
        ):
            ctk.CTkLabel(header, text=col.upper(),
                         font=("Inter", 10, "bold"),
                         text_color=MUTED,
                         width=w, anchor="w").pack(side="left", padx=6)

        # Scrollable table body
        self.history_frame = ctk.CTkScrollableFrame(parent, fg_color=NAVY2,
                                                     corner_radius=12)
        self.history_frame.pack(fill="both", expand=True)
        self._load_history()

    def _load_history(self):
        for w in self.history_frame.winfo_children():
            w.destroy()
        sessions = db.get_all_sessions()

        if not sessions:
            ctk.CTkLabel(self.history_frame,
                          text="No sessions recorded yet. Start a session!",
                          font=("Inter", 13),
                          text_color=MUTED).pack(pady=40)
            return

        # Update summary cards
        avg_score = sum(s["focus_score"] for s in sessions) / len(sessions)
        self.h_total.set(len(sessions))
        self.h_avg.set(f"{avg_score:.1f}%")
        self.h_alerts.set(sum(s["alert_count"] for s in sessions))
        self.h_blinks.set(sum(s["blink_count"] for s in sessions))

        for s in sessions:
            row = ctk.CTkFrame(self.history_frame, fg_color=CARD,
                                corner_radius=8, height=44)
            row.pack(fill="x", pady=2)
            row.pack_propagate(False)

            score = s["focus_score"]
            sc = EMERALD if score >= 75 else (AMBER if score >= 50 else ROSE)

            dt  = datetime.datetime.fromtimestamp(s["start_time"]).strftime("%d %b %Y  %H:%M")
            dur = f"{int(s['duration_seconds']//60)}m {int(s['duration_seconds']%60)}s"

            for val, w, color in [
                (s["session_id"],          120, CYAN),
                (dt,                        200, TEXT),
                (dur,                       100, TEXT),
                (f"{score:.1f}%",           110, sc),
                (str(s["blink_count"]),      80, INDIGO),
                (str(s["distraction_count"]),110, AMBER),
                (str(s["alert_count"]),       80, ROSE),
            ]:
                ctk.CTkLabel(row, text=str(val),
                             font=("Inter", 12),
                             text_color=color,
                             width=w, anchor="w").pack(side="left", padx=6)

    # ── Session control ───────────────────────────────────────────────────────

    def _start_session(self):
        if self._running:
            return
        import uuid
        sid = str(uuid.uuid4())[:8]
        self._thread  = TrackingThread(sid)
        self._thread.start()
        self._running = True

        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.lbl_session.configure(text=f"Session: {sid}", text_color=CYAN)
        self._set_status("LIVE", ROSE)
        self._session_alerts = []
        self.alert_box = AlertBox.__new__(AlertBox)   # reset handled in poll

    def _stop_session(self):
        if not self._running:
            return
        self._running = False
        self.btn_stop.configure(state="disabled")
        self.btn_start.configure(state="normal")
        self._set_status("STOPPED", AMBER)

        def _do_stop():
            if self._thread:
                stats = self._thread.stop()
                self.lbl_session.configure(
                    text=f"Saved | Score: {stats.get('focus_score',0):.1f}%",
                    text_color=EMERALD
                )
                self._thread = None
                self._load_history()
                self._set_status("IDLE", MUTED)
        threading.Thread(target=_do_stop, daemon=True).start()

        # Reset camera label
        self.cam_label.configure(image=None, text="Webcam off")
        self.gauge.set_score(0)
        self.lbl_focus_status.configure(text="Idle", text_color=MUTED)

    def _set_status(self, text, color):
        self.lbl_status_text.configure(text=text, text_color=color)
        self.lbl_status_dot.configure(text_color=color)

    # ── Poll queue & update UI ────────────────────────────────────────────────

    def _poll(self):
        try:
            while True:
                payload = data_queue.get_nowait()
                self._update_ui(payload)
        except queue.Empty:
            pass

        self.after(40, self._poll)   # ~25 Hz UI refresh

    def _update_ui(self, payload):
        if not self._running:
            return

        stats = payload["stats"]
        gaze  = payload["gaze"]
        alert = payload["alert"]
        frame = payload["frame"]

        # ── Gauge & status ────────────────────────────────────────────────────
        score = stats.get("focus_score", 0)
        self.gauge.set_score(score)

        status = stats.get("status", "—")
        sc = EMERALD if score >= 75 else (AMBER if score >= 50 else ROSE)
        self.lbl_focus_status.configure(text=status, text_color=sc)

        # ── Duration ─────────────────────────────────────────────────────────
        dur = stats.get("duration_seconds", 0)
        m, s = divmod(int(dur), 60)
        self.lbl_duration.configure(text=f"  {m:02d}:{s:02d}")

        # ── Stat cards ────────────────────────────────────────────────────────
        self.stat_time.set(f"{m:02d}:{s:02d}")
        self.stat_blinks.set(stats.get("blink_count", 0))
        self.stat_distracts.set(stats.get("distraction_count", 0),
                                color=ROSE if stats.get("distraction_count", 0) > 3 else AMBER)
        self.stat_alerts.set(stats.get("alert_count", 0),
                              color=ROSE if stats.get("alert_count", 0) > 0 else EMERALD)
        face_c = gaze.face_count
        self.stat_faces.set(face_c,
                             color=ROSE if face_c > 1 else (MUTED if face_c == 0 else EMERALD))

        # ── Head pose ─────────────────────────────────────────────────────────
        self._pose_yaw.set(f"{gaze.head_yaw:.1f}")
        self._pose_pitch.set(f"{gaze.head_pitch:.1f}")
        self._ear_left.set(f"{gaze.left_ear:.3f}")
        self._ear_right.set(f"{gaze.right_ear:.3f}")

        # ── Gaze direction grid ───────────────────────────────────────────────
        dir_map = {"Up":"↑","Left":"←","Center":"●","Right":"→","Down":"↓"}
        d = gaze.gaze_direction.capitalize()
        for name, lbl in self._dir_labels.items():
            if name == d:
                lbl.configure(text_color=CYAN)
                lbl.configure(font=("Inter", 24, "bold"))
            else:
                lbl.configure(text_color=MUTED)
                lbl.configure(font=("Inter", 20))
        self.lbl_gaze_text.configure(
            text=d if d else "—",
            text_color=CYAN if d == "Center" else (ROSE if d == "Away" else AMBER)
        )

        # ── Webcam frame ──────────────────────────────────────────────────────
        try:
            rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil   = Image.fromarray(rgb).resize((290, 210))
            ctk_img = ctk.CTkImage(light_image=pil, dark_image=pil, size=(290, 210))
            self.cam_label.configure(image=ctk_img, text="")
            self.cam_label._image = ctk_img   # hold reference
        except Exception:
            pass

        # ── Alert ─────────────────────────────────────────────────────────────
        if alert:
            self.alert_box.add(alert)
            self._set_status(f"ALERT: {alert.level}", ROSE)


# ─────────────────────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = VisionFocusApp()
    app.mainloop()
