"""
eye_tracker.py
--------------
Core eye tracking engine using MediaPipe FaceLandmarker (Tasks API v0.10.x+)
and OpenCV.

Detects:
- Gaze direction (left / right / up / down / center)
- Blink detection via Eye Aspect Ratio (EAR)
- Head pose estimation (yaw / pitch)
- Number of faces in frame
"""

import cv2
import mediapipe as mp
import numpy as np
import time
import os
from dataclasses import dataclass
from typing import Optional

from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision as mp_vision
from mediapipe.tasks.python.vision import RunningMode

# ── Landmark indices (same as FaceMesh 478-point model) ──────────────────────
# Left eye outline
LEFT_EYE  = [362,382,381,380,374,373,390,249,263,466,388,387,386,385,384,398]
RIGHT_EYE = [33,  7,163,144,145,153,154,155,133,173,157,158,159,160,161,246]

# Iris landmarks (indices 468-477 in the 478-point model)
LEFT_IRIS  = [474, 475, 476, 477]
RIGHT_IRIS = [469, 470, 471, 472]

# 6-point EAR landmarks per eye
LEFT_EAR_POINTS  = [362, 385, 387, 263, 373, 380]
RIGHT_EAR_POINTS = [33,  160, 158, 133, 153, 144]

# 6-point head pose landmarks
HEAD_POSE_POINTS = [1, 152, 33, 263, 61, 291]

# EAR blink threshold
EAR_THRESHOLD      = 0.20
BLINK_CONSEC_FRAMES = 2

# Path to model file
MODEL_PATH = os.path.join(os.path.dirname(__file__), "face_landmarker.task")


@dataclass
class GazeFrame:
    timestamp:       float
    gaze_direction:  str    # center | left | right | up | down | away
    blink_detected:  bool
    face_count:      int
    head_yaw:        float
    head_pitch:      float
    left_ear:        float
    right_ear:       float
    iris_x_ratio:    float  # 0=left, 1=right within eye
    iris_y_ratio:    float  # 0=top,  1=bottom within eye
    looking_away:    bool


class EyeTracker:
    def __init__(self):
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                f"Model file not found: {MODEL_PATH}\n"
                "Download it with:\n"
                "  curl -o face_landmarker.task https://storage.googleapis.com/mediapipe-models/"
                "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
            )

        base_options = mp_tasks.BaseOptions(model_asset_path=MODEL_PATH)
        options = mp_vision.FaceLandmarkerOptions(
            base_options=base_options,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
            num_faces=3,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            running_mode=RunningMode.IMAGE,
        )
        self._landmarker = mp_vision.FaceLandmarker.create_from_options(options)
        self._blink_total = 0
        self._ear_below   = 0
        self._last_landmarks = None

    # ── Geometry helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _ear(landmarks, indices, img_w, img_h):
        pts = np.array([
            [landmarks[i].x * img_w, landmarks[i].y * img_h]
            for i in indices
        ], dtype=np.float32)
        v1 = np.linalg.norm(pts[1] - pts[5])
        v2 = np.linalg.norm(pts[2] - pts[4])
        h  = np.linalg.norm(pts[0] - pts[3])
        return (v1 + v2) / (2.0 * h + 1e-6)

    @staticmethod
    def _iris_pos(landmarks, iris_idx, eye_idx, img_w, img_h):
        iris = np.array([[landmarks[i].x * img_w, landmarks[i].y * img_h]
                          for i in iris_idx])
        eye  = np.array([[landmarks[i].x * img_w, landmarks[i].y * img_h]
                          for i in eye_idx])
        cx, cy   = iris.mean(axis=0)
        eye_min  = eye.min(axis=0)
        eye_max  = eye.max(axis=0)
        eye_w    = eye_max[0] - eye_min[0] + 1e-6
        eye_h    = eye_max[1] - eye_min[1] + 1e-6
        return float(np.clip((cx - eye_min[0]) / eye_w, 0, 1)), \
               float(np.clip((cy - eye_min[1]) / eye_h, 0, 1))

    @staticmethod
    def _head_pose(landmarks, img_w, img_h):
        model_pts = np.array([
            [0.0,    0.0,    0.0   ],
            [0.0,  -330.0, -65.0  ],
            [-225.0, 170.0,-135.0 ],
            [ 225.0, 170.0,-135.0 ],
            [-150.0,-150.0,-125.0 ],
            [ 150.0,-150.0,-125.0 ],
        ], dtype=np.float64)

        img_pts = np.array([
            [landmarks[i].x * img_w, landmarks[i].y * img_h]
            for i in HEAD_POSE_POINTS
        ], dtype=np.float64)

        focal = img_w
        cam   = np.array([[focal,0,img_w/2],[0,focal,img_h/2],[0,0,1]], dtype=np.float64)
        ok, rvec, _ = cv2.solvePnP(model_pts, img_pts, cam, np.zeros((4,1)),
                                    flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok:
            return 0.0, 0.0
        rmat, _ = cv2.Rodrigues(rvec)
        sy    = np.sqrt(rmat[0,0]**2 + rmat[1,0]**2)
        pitch = float(np.degrees(np.arctan2(-rmat[2,0], sy)))
        yaw   = float(np.degrees(np.arctan2( rmat[1,0], rmat[0,0])))
        return yaw, pitch

    @staticmethod
    def _classify(iris_x, iris_y, yaw, pitch):
        if abs(yaw) > 20:
            return "left" if yaw < 0 else "right"
        if pitch < -15: return "up"
        if pitch >  10: return "down"
        if iris_x < 0.38: return "left"
        if iris_x > 0.62: return "right"
        if iris_y < 0.35: return "up"
        if iris_y > 0.70: return "down"
        return "center"

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def blink_count(self): return self._blink_total

    def reset_blink_count(self): self._blink_total = 0

    def process_frame(self, frame: np.ndarray) -> GazeFrame:
        h, w = frame.shape[:2]
        rgb  = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result   = self._landmarker.detect(mp_image)

        face_count = len(result.face_landmarks) if result.face_landmarks else 0

        if face_count == 0:
            self._ear_below = 0
            self._last_landmarks = None
            return GazeFrame(
                timestamp=time.time(), gaze_direction="away",
                blink_detected=False, face_count=0,
                head_yaw=0.0, head_pitch=0.0,
                left_ear=0.0, right_ear=0.0,
                iris_x_ratio=0.5, iris_y_ratio=0.5,
                looking_away=True,
            )

        self._last_landmarks = result.face_landmarks
        lm = result.face_landmarks[0]

        # EAR & blink
        l_ear = self._ear(lm, LEFT_EAR_POINTS,  w, h)
        r_ear = self._ear(lm, RIGHT_EAR_POINTS, w, h)
        avg   = (l_ear + r_ear) / 2.0
        blink = False
        if avg < EAR_THRESHOLD:
            self._ear_below += 1
        else:
            if self._ear_below >= BLINK_CONSEC_FRAMES:
                self._blink_total += 1
                blink = True
            self._ear_below = 0

        # Iris position — use left iris landmarks if available (indices 468-477)
        # The 478-point model includes iris landmarks at indices 468-477
        try:
            iris_x, iris_y = self._iris_pos(lm, LEFT_IRIS, LEFT_EYE, w, h)
        except Exception:
            iris_x, iris_y = 0.5, 0.5

        # Head pose
        yaw, pitch = self._head_pose(lm, w, h)

        direction    = self._classify(iris_x, iris_y, yaw, pitch)
        looking_away = direction != "center"

        return GazeFrame(
            timestamp=time.time(),
            gaze_direction=direction,
            blink_detected=blink,
            face_count=face_count,
            head_yaw=round(yaw, 2),
            head_pitch=round(pitch, 2),
            left_ear=round(l_ear, 4),
            right_ear=round(r_ear, 4),
            iris_x_ratio=round(iris_x, 4),
            iris_y_ratio=round(iris_y, 4),
            looking_away=looking_away,
        )

    def draw_debug(self, frame: np.ndarray, gaze: GazeFrame) -> np.ndarray:
        out = frame.copy()
        h, w = out.shape[:2]
        
        # Draw face mesh connections and contours if face detected
        if self._last_landmarks and len(self._last_landmarks) > 0:
            for face_lms in self._last_landmarks:
                # 1. Draw generic face mesh as tiny grey dots
                for idx, lm_pt in enumerate(face_lms):
                    cx, cy = int(lm_pt.x * w), int(lm_pt.y * h)
                    # Ignore eyes/iris in general dots to highlight them separately
                    if idx not in LEFT_EYE and idx not in RIGHT_EYE and idx not in LEFT_IRIS and idx not in RIGHT_IRIS:
                        cv2.circle(out, (cx, cy), 1, (180, 180, 180), -1)
                
                # 2. Draw eye contours as glowing green lines
                for eye_indices in [LEFT_EYE, RIGHT_EYE]:
                    pts = np.array([[int(face_lms[i].x * w), int(face_lms[i].y * h)] for i in eye_indices], np.int32)
                    cv2.polylines(out, [pts], True, (50, 255, 50), 1)
                
                # 3. Draw iris boundary circles in glowing cyan
                for iris_indices in [LEFT_IRIS, RIGHT_IRIS]:
                    pts = np.array([[int(face_lms[i].x * w), int(face_lms[i].y * h)] for i in iris_indices], np.int32)
                    center_x, center_y = pts.mean(axis=0).astype(int)
                    # Use radius from center to one of the boundary points
                    radius = int(np.linalg.norm(pts[0] - [center_x, center_y]))
                    cv2.circle(out, (center_x, center_y), max(2, radius), (255, 255, 0), 1)
                    cv2.circle(out, (center_x, center_y), 1, (255, 255, 0), -1) # center point

        color = (0,255,120) if gaze.gaze_direction == "center" else (0,100,255)
        cv2.putText(out, f"Gaze: {gaze.gaze_direction.upper()}", (10,30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        cv2.putText(out, f"Blinks: {self._blink_total}", (10,60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,0), 2)
        cv2.putText(out, f"Yaw:{gaze.head_yaw:.1f} Pitch:{gaze.head_pitch:.1f}",
                    (10,90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200,200,200), 1)
        cv2.putText(out, f"Faces:{gaze.face_count}", (10,115),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0,80,255) if gaze.face_count > 1 else (200,200,200), 2)
        return out

    def release(self):
        self._landmarker.close()
