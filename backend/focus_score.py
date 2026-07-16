"""
focus_score.py
--------------
Calculates real-time focus score and session-level analytics.

Focus Score = (focused_frames / total_frames) × 100
Adjusted for:
  - No-face penalty
  - Multi-face cheating penalty
  - High blink-rate fatigue flag
"""

import time
from collections import deque
from dataclasses import dataclass, field, asdict
from typing import Deque, List, Dict


@dataclass
class SessionStats:
    session_id: str
    start_time: float
    total_frames: int = 0
    focused_frames: int = 0
    away_frames: int = 0
    no_face_frames: int = 0
    multi_face_frames: int = 0
    blink_count: int = 0
    distraction_count: int = 0
    alert_count: int = 0
    focus_score: float = 100.0
    status: str = "Focused"           # Focused | Distracted | Away | Alert
    duration_seconds: float = 0.0
    focus_timeline: List[Dict] = field(default_factory=list)  # [{t, score}]


class FocusCalculator:
    """
    Maintains rolling focus state across frames and computes analytics.
    """

    # Gaze directions that count as "focused" (on screen)
    FOCUSED_DIRECTIONS = {"center"}
    # Gaze directions that count as distraction but not "away"
    DISTRACTED_DIRECTIONS = {"up", "down", "left", "right"}

    # Rolling window for short-term focus (last N frames)
    ROLLING_WINDOW = 150   # ~5 s at 30 fps

    # Consecutive away-frames before incrementing distraction_count
    DISTRACTION_THRESHOLD = 30   # ~1 s

    def __init__(self, session_id: str):
        self.stats = SessionStats(
            session_id=session_id,
            start_time=time.time(),
        )
        self._rolling: Deque[bool] = deque(maxlen=self.ROLLING_WINDOW)
        self._consec_away = 0
        self._last_timeline_t = time.time()
        self._timeline_interval = 5.0   # record every 5 s

    # ── Frame update ──────────────────────────────────────────────────────────

    def update(self, gaze_frame) -> SessionStats:
        """
        Feed a GazeFrame and get updated SessionStats back.
        """
        s = self.stats
        s.total_frames += 1
        s.blink_count = gaze_frame.blink_detected  # cumulative tracked in EyeTracker
        s.duration_seconds = time.time() - s.start_time

        direction = gaze_frame.gaze_direction
        face_count = gaze_frame.face_count

        # ── Face count logic ────────────────────────────────────────────────
        if face_count == 0:
            s.no_face_frames += 1
            focused = False
        elif face_count > 1:
            s.multi_face_frames += 1
            focused = False
        else:
            # Single face — check gaze
            focused = direction in self.FOCUSED_DIRECTIONS

        # ── Away / distraction counting ─────────────────────────────────────
        if focused:
            s.focused_frames += 1
            self._consec_away = 0
            self._rolling.append(True)
        else:
            s.away_frames += 1
            self._consec_away += 1
            self._rolling.append(False)
            # Count as distraction event after threshold
            if self._consec_away == self.DISTRACTION_THRESHOLD:
                s.distraction_count += 1

        # ── Focus score ─────────────────────────────────────────────────────
        if s.total_frames > 0:
            raw_score = (s.focused_frames / s.total_frames) * 100
            # Apply multi-face penalty (5 pts per frame up to -20)
            mf_penalty = min(s.multi_face_frames / max(s.total_frames, 1) * 100, 20)
            s.focus_score = round(max(0.0, raw_score - mf_penalty), 1)

        # ── Status label ─────────────────────────────────────────────────────
        if face_count == 0:
            s.status = "No Face Detected"
        elif face_count > 1:
            s.status = "⚠️ Multiple Faces!"
        elif s.focus_score >= 75:
            s.status = "Focused"
        elif s.focus_score >= 50:
            s.status = "Distracted"
        else:
            s.status = "Away"

        # ── Rolling score for short-term view ───────────────────────────────
        if len(self._rolling) == self.ROLLING_WINDOW:
            short_focus = sum(self._rolling) / self.ROLLING_WINDOW * 100
        else:
            short_focus = s.focus_score

        # ── Timeline snapshot ────────────────────────────────────────────────
        now = time.time()
        if now - self._last_timeline_t >= self._timeline_interval:
            s.focus_timeline.append({
                "t": round(now - s.start_time, 1),
                "score": s.focus_score,
                "short": round(short_focus, 1),
            })
            self._last_timeline_t = now
            # Keep only last 200 snapshots (≈16 min)
            if len(s.focus_timeline) > 200:
                s.focus_timeline = s.focus_timeline[-200:]

        return s

    # ── Helpers ───────────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        s = self.stats
        return {
            "session_id":       s.session_id,
            "start_time":       s.start_time,
            "duration_seconds": round(s.duration_seconds, 1),
            "focus_score":      s.focus_score,
            "status":           s.status,
            "blink_count":      s.blink_count,
            "distraction_count":s.distraction_count,
            "alert_count":      s.alert_count,
            "focused_frames":   s.focused_frames,
            "away_frames":      s.away_frames,
            "no_face_frames":   s.no_face_frames,
            "multi_face_frames":s.multi_face_frames,
            "total_frames":     s.total_frames,
            "focus_timeline":   s.focus_timeline,
        }
