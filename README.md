# VisionFocus AI 👁️ – Intelligent Eye Movement & Focus Tracking System

[![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0-lightgrey?logo=flask)](https://flask.palletsprojects.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react)](https://react.dev)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-FaceMesh-orange)](https://mediapipe.dev)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.9-green)](https://opencv.org)

> **Internship Final Project** – A real-time AI-powered focus tracking system that monitors eye movement, detects distractions, calculates focus scores, and detects potential cheating during online assessments.

---

## 🎯 Features

| Feature | Description |
|---------|-------------|
| 👁️ **Real-time Gaze Tracking** | MediaPipe FaceMesh tracks iris position (468 landmarks) |
| 🧠 **Focus Score** | Rolling focus score updated every frame |
| 😑 **Blink Detection** | Eye Aspect Ratio (EAR) algorithm |
| 🗺️ **Gaze Heatmap** | Visual heatmap of where user looked |
| ⚠️ **Cheating Detection** | Multi-face, gaze shifts, sustained side-looking |
| 📊 **Analytics Dashboard** | React dashboard with live charts and session history |
| 💾 **Session Storage** | SQLite database for historical analytics |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Browser (React)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐  │
│  │ Live Monitor │  │  Gaze Map    │  │ Sessions  │  │
│  │ (Focus Gauge)│  │  Heatmap     │  │ History   │  │
│  └──────┬───────┘  └──────────────┘  └───────────┘  │
└─────────┼───────────────────────────────────────────┘
          │ WebSocket (live) + REST (sessions)
┌─────────▼───────────────────────────────────────────┐
│              Flask API  (app.py)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐  │
│  │ eye_tracker  │  │ focus_score  │  │ cheating  │  │
│  │ (MediaPipe)  │  │ calculator   │  │ detector  │  │
│  └──────────────┘  └──────────────┘  └───────────┘  │
│                   SQLite (sessions)                  │
└─────────────────────────────────────────────────────┘
          │ OpenCV / MediaPipe (webcam)
┌─────────▼───────────────────────────────────────────┐
│                  Webcam Hardware                     │
└─────────────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
VisionFocus-AI/
├── backend/
│   ├── app.py               ← Flask REST API + SocketIO
│   ├── eye_tracker.py       ← MediaPipe FaceMesh tracking
│   ├── focus_score.py       ← Focus score calculator
│   ├── cheating_detection.py← Alert system
│   ├── database.py          ← SQLite session storage
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── LiveMonitor.jsx
│   │   │   └── SessionHistory.jsx
│   │   ├── components/
│   │   │   ├── FocusGauge.jsx
│   │   │   ├── GazeMap.jsx
│   │   │   ├── AlertBanner.jsx
│   │   │   ├── StatCard.jsx
│   │   │   └── TimelineChart.jsx
│   │   ├── hooks/
│   │   │   └── useWebSocket.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── tailwind.config.js
│   └── package.json
├── docs/
│   └── PROJECT_REPORT.md
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- Webcam

### 1. Clone / open the project
```bash
cd VisionFocus-AI
```

### 2. Set up Python backend
```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Start the backend server
```bash
python app.py
# → Running on http://localhost:5000
```

### 4. Start the React dashboard (new terminal)
```bash
cd frontend
npm install   # (already done if you ran setup)
npm run dev
# → Running on http://localhost:5173
```

### 5. Open the dashboard
Navigate to **http://localhost:5173** and click **Start Session**!

---

## 📡 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/session/start` | Start webcam + tracking |
| `POST` | `/api/session/stop`  | Stop session, save to DB |
| `GET`  | `/api/session/stats` | Current live stats |
| `GET`  | `/api/sessions`      | All past sessions |
| `GET`  | `/api/sessions/<id>` | Single session detail |
| `WS`   | `/ws/live`           | Real-time gaze stream |

---

## 🧠 Algorithm Details

### Focus Score
```
Focus Score = (Focused Frames / Total Frames) × 100
           − Multi-Face Penalty (up to 20 pts)
```

### Blink Detection (EAR)
```
EAR = (|P2-P6| + |P3-P5|) / (2 × |P1-P4|)
Blink if EAR < 0.20 for ≥ 2 consecutive frames
```

### Cheating Detection Rules
| Rule | Threshold | Severity |
|------|-----------|----------|
| Multiple faces | 3+ consecutive frames | HIGH |
| No face / left screen | 3+ seconds | MEDIUM |
| Frequent gaze shifts | 18+ shifts / 2 seconds | MEDIUM |
| Sustained side-looking | 60%+ frames sideways | HIGH |
| High blink rate | >35 blinks/min | LOW |

---

## 🛠️ Tech Stack

**Backend**: Python 3.10 · Flask 3.0 · Flask-SocketIO · OpenCV 4.9 · MediaPipe 0.10 · SQLAlchemy · SQLite

**Frontend**: React 18 · Vite · Tailwind CSS 3 · Chart.js · Framer Motion · Socket.IO Client · Lucide Icons

---

## 👨‍💻 Author

Built for internship final submission — AI/Computer Vision domain.

**Project**: VisionFocus AI  
**Tech**: Python + React + MediaPipe  
**Duration**: 8 weeks development plan
