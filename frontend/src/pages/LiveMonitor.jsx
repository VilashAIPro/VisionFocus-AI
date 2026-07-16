import { useState, useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Play, Square, Wifi, WifiOff, Eye, Clock, AlertTriangle, Activity } from 'lucide-react'
import toast from 'react-hot-toast'

import { useWebSocket } from '../hooks/useWebSocket'
import FocusGauge from '../components/FocusGauge'
import GazeMap from '../components/GazeMap'
import StatCard from '../components/StatCard'
import AlertBanner from '../components/AlertBanner'
import TimelineChart from '../components/TimelineChart'

function formatDuration(s) {
  const m = Math.floor(s / 60)
  const sec = Math.floor(s % 60)
  return `${m}:${String(sec).padStart(2, '0')}`
}

export default function LiveMonitor() {
  const { connected, liveData, startSession, stopSession } = useWebSocket()
  const [isRunning, setIsRunning] = useState(false)
  const [sessionInfo, setSessionInfo] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [timeline, setTimeline] = useState([])
  const [loading, setLoading] = useState(false)
  const timelineRef = useRef([])
  const lastScoreRef = useRef(null)

  // Accumulate timeline locally from live data every 5 s
  useEffect(() => {
    if (!liveData || !isRunning) return

    // Push to local timeline every 5 seconds
    const now = liveData.duration_seconds
    const last = timelineRef.current[timelineRef.current.length - 1]
    if (!last || now - last.t >= 5) {
      const point = { t: now, score: liveData.focus_score, short: liveData.focus_score }
      timelineRef.current = [...timelineRef.current, point]
      setTimeline([...timelineRef.current])
    }

    // Collect alerts
    if (liveData.alert) {
      setAlerts(prev => [...prev, liveData.alert])
    }

    lastScoreRef.current = liveData.focus_score
  }, [liveData, isRunning])

  const handleStart = async () => {
    if (!connected) {
      toast.error('Cannot connect to backend. Is the Python server running?')
      return
    }
    setLoading(true)
    try {
      const res = await startSession()
      if (res.error) { toast.error(res.error); return }
      setSessionInfo(res)
      setAlerts([])
      setTimeline([])
      timelineRef.current = []
      setIsRunning(true)
      toast.success(`Session started! ID: ${res.session_id}`)
    } catch (e) {
      toast.error('Failed to start session. Check backend connection.')
    } finally {
      setLoading(false)
    }
  }

  const handleStop = async () => {
    setLoading(true)
    try {
      const res = await stopSession()
      setIsRunning(false)
      if (res.stats) {
        toast.success(`Session saved! Final score: ${res.stats.focus_score}%`)
      }
    } catch (e) {
      toast.error('Failed to stop session.')
      setIsRunning(false)
    } finally {
      setLoading(false)
    }
  }

  const data = liveData || {}
  const score = isRunning ? (data.focus_score ?? 0) : 0
  const status = isRunning ? (data.status ?? 'Starting...') : 'Idle'

  return (
    <div className="space-y-6">
      {/* ── Header row ── */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-100">Live Monitor</h2>
          <p className="text-sm text-slate-500 mt-1">Real-time eye movement & focus tracking</p>
        </div>

        <div className="flex items-center gap-3">
          {/* Connection badge */}
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs font-medium ${
            connected
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400'
              : 'border-rose-500/30 bg-rose-500/10 text-rose-400'
          }`}>
            {connected ? <Wifi size={12} /> : <WifiOff size={12} />}
            {connected ? 'Backend Online' : 'Backend Offline'}
          </div>

          {/* Start / Stop */}
          {!isRunning ? (
            <motion.button
              whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.96 }}
              onClick={handleStart}
              disabled={loading}
              className="btn-primary flex items-center gap-2"
            >
              <Play size={15} />
              {loading ? 'Starting…' : 'Start Session'}
            </motion.button>
          ) : (
            <motion.button
              whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.96 }}
              onClick={handleStop}
              disabled={loading}
              className="btn-danger flex items-center gap-2"
            >
              <Square size={15} />
              {loading ? 'Stopping…' : 'Stop Session'}
            </motion.button>
          )}
        </div>
      </div>

      {/* ── Session ID banner ── */}
      <AnimatePresence>
        {sessionInfo && isRunning && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="glass-card border border-cyan-500/20 px-5 py-3 flex items-center gap-3"
          >
            <div className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
            <span className="text-xs text-slate-400">Session ID:</span>
            <code className="text-xs text-cyan-300 font-mono">{sessionInfo.session_id}</code>
            <span className="ml-auto text-xs text-slate-500">
              Duration: <span className="text-slate-300 font-medium">{formatDuration(data.duration_seconds ?? 0)}</span>
            </span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Main grid ── */}
      <div className="grid grid-cols-12 gap-5">

        {/* Left: Focus gauge + gaze map */}
        <div className="col-span-12 lg:col-span-4 space-y-5">

          {/* Gauge card */}
          <div className="glass-card border border-white/8 p-6 flex flex-col items-center gap-4">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest self-start">Focus Score</h3>
            <FocusGauge score={score} status={status} />
          </div>

          {/* Gaze map card */}
          <div className="glass-card border border-white/8 p-5">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-4">Gaze Map</h3>
            <GazeMap
              gazeDirection={data.gaze_direction}
              irisX={data.iris_x ?? 0.5}
              irisY={data.iris_y ?? 0.5}
            />
          </div>
        </div>

        {/* Right: Stats + timeline + alerts */}
        <div className="col-span-12 lg:col-span-8 space-y-5">

          {/* Stat cards row */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <StatCard
              icon={<Clock size={18} />}
              label="Attention Time"
              value={formatDuration(data.duration_seconds ?? 0)}
              color="cyan"
            />
            <StatCard
              icon={<Eye size={18} />}
              label="Blink Count"
              value={data.blink_count ?? 0}
              color="indigo"
            />
            <StatCard
              icon={<AlertTriangle size={18} />}
              label="Distractions"
              value={data.distraction_count ?? 0}
              color="amber"
            />
            <StatCard
              icon={<Activity size={18} />}
              label="Alerts Fired"
              value={data.alert_count ?? 0}
              color="rose"
            />
          </div>

          {/* Head pose + face info */}
          {isRunning && (
            <div className="grid grid-cols-3 gap-4">
              {[
                { label: 'Head Yaw', value: `${data.head_yaw?.toFixed(1) ?? '0.0'}°`, desc: 'Left/Right turn' },
                { label: 'Head Pitch', value: `${data.head_pitch?.toFixed(1) ?? '0.0'}°`, desc: 'Up/Down tilt' },
                { label: 'Faces Detected', value: data.face_count ?? 0, desc: data.face_count > 1 ? '⚠️ Multiple!' : 'Normal' },
              ].map(({ label, value, desc }) => (
                <div key={label} className="glass-card border border-white/6 p-4">
                  <p className="text-[10px] text-slate-500 uppercase tracking-widest">{label}</p>
                  <p className="text-xl font-bold text-slate-100 mt-1">{value}</p>
                  <p className="text-[10px] text-slate-500 mt-0.5">{desc}</p>
                </div>
              ))}
            </div>
          )}

          {/* Focus Timeline */}
          <div className="glass-card border border-white/8 p-5">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest mb-4">Focus Timeline</h3>
            <TimelineChart timeline={timeline} height={180} />
          </div>

          {/* Alerts */}
          <div className="glass-card border border-white/8 p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-widest">Alert Log</h3>
              {alerts.length > 0 && (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-400 border border-rose-500/25">
                  {alerts.length} alert{alerts.length !== 1 ? 's' : ''}
                </span>
              )}
            </div>
            <AlertBanner alerts={alerts} />
          </div>
        </div>
      </div>

      {/* ── Instructions (when idle) ── */}
      {!isRunning && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="glass-card border border-cyan-500/10 p-8 text-center"
        >
          <div className="w-16 h-16 rounded-2xl bg-cyan-500/10 flex items-center justify-center mx-auto mb-4">
            <Eye size={32} className="text-cyan-400" />
          </div>
          <h3 className="text-lg font-semibold text-slate-200 mb-2">Ready to Track</h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto mb-4">
            Make sure your Python backend is running (<code className="text-cyan-400">python backend/app.py</code>),
            then click <strong className="text-slate-300">Start Session</strong> to begin real-time eye tracking.
          </p>
          <div className="flex items-center justify-center gap-6 text-xs text-slate-500">
            {['👁️ Gaze Direction', '🧠 Focus Score', '⚠️ Cheat Detection', '📊 Live Analytics'].map(f => (
              <span key={f}>{f}</span>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  )
}
