# -*- coding: utf-8 -*-
"""
app.py
------
Flask REST API + SocketIO server for VisionFocus AI.

Endpoints:
  POST /api/session/start   - start a new tracking session
  POST /api/session/stop    - stop session, save to DB
  GET  /api/session/stats   - current live stats
  GET  /api/sessions        - all past sessions
  GET  /api/sessions/<id>   - single session detail
  WS   /ws/live             - SocketIO live gaze stream
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import uuid
import time
import threading
import cv2
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit

from eye_tracker import EyeTracker
from focus_score import FocusCalculator
from cheating_detection import CheatingDetector
import database as db

# ── App setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config["SECRET_KEY"] = "visionfocus-secret-2024"
CORS(app, origins="*")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading",
                    logger=False, engineio_logger=False)

db.init_db()

# ── Global session state ──────────────────────────────────────────────────────
session_active   = False
session_id:  str = None
tracker:  EyeTracker        = None
calculator: FocusCalculator  = None
detector:  CheatingDetector  = None
cap:      cv2.VideoCapture   = None
bg_thread: threading.Thread  = None
_thread_lock = threading.Lock()


# ── Background tracking thread ────────────────────────────────────────────────

def tracking_loop():
    """
    Runs in a background thread while a session is active.
    Reads webcam frames, runs eye tracking, and emits SocketIO events.
    """
    global session_active, tracker, calculator, detector, cap

    TARGET_FPS = 20
    frame_delay = 1.0 / TARGET_FPS

    while session_active:
        t0 = time.time()
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        # Flip frame horizontally (mirror)
        frame = cv2.flip(frame, 1)

        # Eye tracking
        gaze = tracker.process_frame(frame)
        if gaze is None:
            time.sleep(frame_delay)
            continue

        # Update focus score
        stats = calculator.update(gaze)
        stats.blink_count = tracker.blink_count
        stats.duration_seconds = time.time() - stats.start_time

        # Cheating detection
        alert = detector.analyze(gaze, tracker.blink_count, stats.duration_seconds)
        if alert:
            stats.alert_count = detector.alert_count

        # Emit to all connected SocketIO clients
        payload = {
            "gaze_direction":   gaze.gaze_direction,
            "iris_x":           gaze.iris_x_ratio,
            "iris_y":           gaze.iris_y_ratio,
            "head_yaw":         gaze.head_yaw,
            "head_pitch":       gaze.head_pitch,
            "blink":            gaze.blink_detected,
            "face_count":       gaze.face_count,
            "focus_score":      stats.focus_score,
            "status":           stats.status,
            "blink_count":      stats.blink_count,
            "distraction_count":stats.distraction_count,
            "alert_count":      stats.alert_count,
            "duration_seconds": round(stats.duration_seconds, 1),
            "alert":            {
                "level":   alert.level,
                "code":    alert.code,
                "message": alert.message,
            } if alert else None,
        }
        socketio.emit("gaze_update", payload)

        # Sleep to maintain target FPS
        elapsed = time.time() - t0
        sleep_t = max(0, frame_delay - elapsed)
        time.sleep(sleep_t)


# ── REST Endpoints ────────────────────────────────────────────────────────────

@app.route("/api/session/start", methods=["POST"])
def start_session():
    global session_active, session_id, tracker, calculator, detector, cap, bg_thread

    with _thread_lock:
        if session_active:
            return jsonify({"error": "Session already active"}), 400

        # Open webcam
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return jsonify({"error": "Cannot open webcam"}), 500
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)

        session_id  = str(uuid.uuid4())[:8]
        tracker     = EyeTracker()
        calculator  = FocusCalculator(session_id)
        detector    = CheatingDetector()
        session_active = True

        bg_thread = threading.Thread(target=tracking_loop, daemon=True)
        bg_thread.start()

    return jsonify({
        "session_id": session_id,
        "started_at": time.time(),
        "message":    "Session started",
    })


@app.route("/api/session/stop", methods=["POST"])
def stop_session():
    global session_active, tracker, cap

    with _thread_lock:
        if not session_active:
            return jsonify({"error": "No active session"}), 400

        session_active = False

    # Wait for thread to finish
    if bg_thread and bg_thread.is_alive():
        bg_thread.join(timeout=3)

    stats_dict = calculator.to_dict()
    stats_dict["blink_count"] = tracker.blink_count
    stats_dict["alert_count"] = detector.alert_count
    alerts = detector.all_alerts

    # Save to DB
    db.save_session(stats_dict, alerts)

    # Release resources
    tracker.release()
    cap.release()

    return jsonify({
        "message":   "Session stopped",
        "session_id": session_id,
        "stats":     stats_dict,
        "alerts":    alerts,
    })


@app.route("/api/session/stats", methods=["GET"])
def current_stats():
    if not session_active or calculator is None:
        return jsonify({"active": False}), 200
    stats_dict = calculator.to_dict()
    stats_dict["blink_count"]  = tracker.blink_count if tracker else 0
    stats_dict["alert_count"]  = detector.alert_count if detector else 0
    stats_dict["active"]       = True
    stats_dict["recent_alerts"] = detector.recent_alerts if detector else []
    return jsonify(stats_dict)


@app.route("/api/sessions", methods=["GET"])
def list_sessions():
    sessions = db.get_all_sessions()
    return jsonify(sessions)


@app.route("/api/sessions/<sid>", methods=["GET"])
def get_session(sid: str):
    session = db.get_session(sid)
    if not session:
        return jsonify({"error": "Not found"}), 404
    return jsonify(session)


# ── SocketIO events ───────────────────────────────────────────────────────────

@socketio.on("connect")
def on_connect():
    print(f"[SocketIO] Client connected: {request.sid}")
    emit("connected", {"message": "VisionFocus AI connected"})


@socketio.on("disconnect")
def on_disconnect():
    print(f"[SocketIO] Client disconnected: {request.sid}")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("[VisionFocus AI] Backend starting on http://localhost:5000")
    socketio.run(app, host="0.0.0.0", port=5000, debug=False,
                 use_reloader=False, allow_unsafe_werkzeug=True)
