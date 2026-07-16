"""
cheating_detection.py
---------------------
Analyses GazeFrame data to raise cheating / integrity alerts.

Alert levels:
  INFO   – informational, no action needed
  LOW    – minor distraction
  MEDIUM – potential cheating behaviour
  HIGH   – strong cheating signal
"""

import time
from collections import deque
from dataclasses import dataclass, asdict
from typing import List, Deque, Optional


@dataclass
class Alert:
    timestamp: float
    level: str          # INFO | LOW | MEDIUM | HIGH
    code: str           # e.g. "MULTI_FACE", "FREQUENT_GAZE_SHIFT"
    message: str
    duration: float = 0.0   # seconds the condition has been active


class CheatingDetector:
    """
    Stateful detector that ingests GazeFrames and emits Alert objects.
    """

    # ── Thresholds ────────────────────────────────────────────────────────────
    MULTI_FACE_FRAMES     = 3      # consecutive frames with >1 face = alert
    NO_FACE_SECONDS       = 3.0    # seconds with no face before "left screen"
    GAZE_SHIFT_WINDOW     = 60     # frames (~2 s)  window for shift counting
    GAZE_SHIFT_THRESHOLD  = 18     # direction changes in window = HIGH alert
    LOOK_SIDE_WINDOW      = 90     # frames (~3 s)
    LOOK_SIDE_THRESHOLD   = 60     # % of frames looking left/right

    def __init__(self):
        self._alerts: List[Alert] = []
        self._gaze_history: Deque[str] = deque(maxlen=self.GAZE_SHIFT_WINDOW)
        self._side_history: Deque[bool] = deque(maxlen=self.LOOK_SIDE_WINDOW)

        # State tracking
        self._consec_multi_face    = 0
        self._no_face_since: Optional[float] = None
        self._last_direction       = None

        # Cooldowns to avoid alert spam (seconds)
        self._last_alert_time: dict = {}
        self._COOLDOWN = {
            "MULTI_FACE":         5.0,
            "LEFT_SCREEN":        5.0,
            "FREQUENT_GAZE":      8.0,
            "SUSTAINED_SIDE":     8.0,
            "HIGH_BLINK_RATE":   15.0,
        }

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def all_alerts(self) -> List[dict]:
        return [asdict(a) for a in self._alerts]

    @property
    def alert_count(self) -> int:
        return len(self._alerts)

    @property
    def recent_alerts(self) -> List[dict]:
        """Last 10 alerts."""
        return [asdict(a) for a in self._alerts[-10:]]

    def analyze(self, gaze_frame, blink_count: int, session_elapsed: float) -> Optional[Alert]:
        """
        Analyse one GazeFrame and return a new Alert if triggered, else None.
        """
        direction = gaze_frame.gaze_direction
        face_count = gaze_frame.face_count
        now = time.time()

        alert: Optional[Alert] = None

        # ── 1. Multiple faces ─────────────────────────────────────────────────
        if face_count > 1:
            self._consec_multi_face += 1
            self._no_face_since = None
            if self._consec_multi_face >= self.MULTI_FACE_FRAMES:
                alert = self._emit("MULTI_FACE", "HIGH",
                    f"⚠️ Multiple faces detected ({face_count}) — possible cheating!", now)
        else:
            self._consec_multi_face = 0

        # ── 2. No face / left screen ──────────────────────────────────────────
        if face_count == 0:
            if self._no_face_since is None:
                self._no_face_since = now
            elif (now - self._no_face_since) >= self.NO_FACE_SECONDS:
                alert = alert or self._emit("LEFT_SCREEN", "MEDIUM",
                    "🚶 User left the screen or covered camera.", now)
        else:
            self._no_face_since = None

        # ── 3. Frequent gaze shifts ───────────────────────────────────────────
        if direction != "away":
            if self._last_direction and direction != self._last_direction:
                self._gaze_history.append("SHIFT")
            else:
                self._gaze_history.append("SAME")
            self._last_direction = direction

            shift_count = self._gaze_history.count("SHIFT")
            if shift_count >= self.GAZE_SHIFT_THRESHOLD:
                alert = alert or self._emit("FREQUENT_GAZE", "MEDIUM",
                    f"👀 Frequent gaze shifts ({shift_count}) — suspected reference lookup.", now)

        # ── 4. Sustained side-looking ─────────────────────────────────────────
        self._side_history.append(direction in ("left", "right"))
        if len(self._side_history) == self.LOOK_SIDE_WINDOW:
            side_pct = sum(self._side_history) / self.LOOK_SIDE_WINDOW * 100
            if side_pct >= self.LOOK_SIDE_THRESHOLD:
                alert = alert or self._emit("SUSTAINED_SIDE", "HIGH",
                    f"📋 Looking sideways {side_pct:.0f}% of the time — possible reference sheet.", now)

        # ── 5. Blink rate anomaly (fatigue) ───────────────────────────────────
        if session_elapsed > 60:
            bpm = blink_count / (session_elapsed / 60.0)
            if bpm > 35:
                alert = alert or self._emit("HIGH_BLINK_RATE", "LOW",
                    f"😴 High blink rate ({bpm:.0f}/min) — possible fatigue.", now)

        return alert

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _emit(self, code: str, level: str, message: str, now: float) -> Optional[Alert]:
        """Emit an alert respecting cooldown windows."""
        cooldown = self._COOLDOWN.get(code, 5.0)
        last = self._last_alert_time.get(code, 0.0)
        if now - last < cooldown:
            return None   # still in cooldown

        alert = Alert(
            timestamp=now,
            level=level,
            code=code,
            message=message,
        )
        self._alerts.append(alert)
        self._last_alert_time[code] = now
        return alert
