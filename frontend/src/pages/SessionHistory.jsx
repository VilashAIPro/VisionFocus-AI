import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { History, Clock, Eye, AlertTriangle, TrendingUp, ChevronDown, ChevronRight } from 'lucide-react'
import { useWebSocket } from '../hooks/useWebSocket'
import TimelineChart from '../components/TimelineChart'

function formatDuration(s) {
  if (!s) return '0:00'
  const m = Math.floor(s / 60)
  const sec = Math.floor(s % 60)
  return `${m}m ${sec}s`
}

function formatDate(ts) {
  return new Date(ts * 1000).toLocaleString('en-IN', {
    dateStyle: 'medium', timeStyle: 'short'
  })
}

function ScoreBadge({ score }) {
  const color = score >= 75 ? 'text-emerald-400 bg-emerald-400/10 border-emerald-500/20'
              : score >= 50 ? 'text-amber-400 bg-amber-400/10 border-amber-500/20'
              : 'text-rose-400 bg-rose-400/10 border-rose-500/20'
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold border ${color}`}>
      {score?.toFixed(1)}%
    </span>
  )
}

function SessionRow({ session, onExpand, expanded }) {
  return (
    <>
      <motion.tr
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="border-b border-white/5 hover:bg-white/3 transition-colors cursor-pointer"
        onClick={() => onExpand(session.session_id)}
      >
        <td className="px-4 py-3 text-xs font-mono text-cyan-400">{session.session_id}</td>
        <td className="px-4 py-3 text-xs text-slate-400">{formatDate(session.start_time)}</td>
        <td className="px-4 py-3 text-xs text-slate-300">{formatDuration(session.duration_seconds)}</td>
        <td className="px-4 py-3"><ScoreBadge score={session.focus_score} /></td>
        <td className="px-4 py-3 text-xs text-indigo-300">{session.blink_count}</td>
        <td className="px-4 py-3 text-xs text-amber-300">{session.distraction_count}</td>
        <td className="px-4 py-3 text-xs text-rose-300">{session.alert_count}</td>
        <td className="px-4 py-3 text-slate-500">
          {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </td>
      </motion.tr>

      {expanded && (
        <tr>
          <td colSpan={8} className="px-4 py-4 bg-navy-800/50">
            <div className="grid grid-cols-3 gap-4">
              {/* Mini stats */}
              <div className="space-y-2">
                <p className="text-[10px] text-slate-500 uppercase tracking-wider">Frame Breakdown</p>
                {[
                  ['Focused', session.focused_frames, '#34d399'],
                  ['Away', session.away_frames, '#fbbf24'],
                  ['No Face', session.no_face_frames, '#fb7185'],
                  ['Multi-Face', session.multi_face_frames, '#818cf8'],
                  ['Total', session.total_frames, '#94a3b8'],
                ].map(([label, val, color]) => (
                  <div key={label} className="flex items-center gap-2">
                    <span className="text-xs text-slate-400 w-20">{label}</span>
                    <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all"
                        style={{
                          width: `${session.total_frames ? (val / session.total_frames) * 100 : 0}%`,
                          backgroundColor: color,
                        }}
                      />
                    </div>
                    <span className="text-xs text-slate-500 w-10 text-right">{val}</span>
                  </div>
                ))}
              </div>

              {/* Alerts */}
              <div className="space-y-2">
                <p className="text-[10px] text-slate-500 uppercase tracking-wider">Alerts</p>
                <div className="space-y-1 max-h-40 overflow-y-auto">
                  {(!session.alerts || session.alerts.length === 0) && (
                    <p className="text-xs text-slate-600">No alerts recorded ✅</p>
                  )}
                  {(session.alerts || []).slice(0, 8).map((a, i) => (
                    <div key={i} className={`text-[10px] px-2 py-1 rounded border ${
                      a.level === 'HIGH'   ? 'border-rose-500/30 bg-rose-500/10 text-rose-300' :
                      a.level === 'MEDIUM' ? 'border-amber-500/30 bg-amber-500/10 text-amber-300' :
                      'border-cyan-500/20 bg-cyan-500/8 text-cyan-300'
                    }`}>
                      {a.message}
                    </div>
                  ))}
                </div>
              </div>

              {/* Timeline chart */}
              <div>
                <p className="text-[10px] text-slate-500 uppercase tracking-wider mb-2">Focus Timeline</p>
                <TimelineChart timeline={session.focus_timeline || []} height={130} />
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

export default function SessionHistory() {
  const { fetchSessions } = useWebSocket()
  const [sessions, setSessions] = useState([])
  const [loading, setLoading] = useState(true)
  const [expanded, setExpanded] = useState(null)

  useEffect(() => {
    const load = async () => {
      try {
        const data = await fetchSessions()
        setSessions(Array.isArray(data) ? data : [])
      } catch {
        setSessions([])
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [fetchSessions])

  const avgScore = sessions.length
    ? (sessions.reduce((sum, s) => sum + s.focus_score, 0) / sessions.length).toFixed(1)
    : 0

  const toggleExpand = (id) => setExpanded(prev => prev === id ? null : id)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-100">Session History</h2>
          <p className="text-sm text-slate-500 mt-1">All recorded focus sessions</p>
        </div>
        <button onClick={() => { setLoading(true); fetchSessions().then(d => { setSessions(d); setLoading(false) }) }}
          className="btn-ghost flex items-center gap-2">
          ↺ Refresh
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { icon: <History size={18} />, label: 'Total Sessions', value: sessions.length, color: 'cyan' },
          { icon: <TrendingUp size={18} />, label: 'Avg Focus Score', value: `${avgScore}%`, color: 'emerald' },
          { icon: <AlertTriangle size={18} />, label: 'Total Alerts', value: sessions.reduce((s, x) => s + x.alert_count, 0), color: 'amber' },
          { icon: <Eye size={18} />, label: 'Total Blinks', value: sessions.reduce((s, x) => s + x.blink_count, 0), color: 'indigo' },
        ].map(({ icon, label, value, color }) => (
          <div key={label} className="glass-card border border-white/8 p-5">
            <div className={`w-9 h-9 rounded-xl flex items-center justify-center mb-3 ${
              color === 'cyan' ? 'bg-cyan-400/10 text-cyan-400' :
              color === 'emerald' ? 'bg-emerald-400/10 text-emerald-400' :
              color === 'amber' ? 'bg-amber-400/10 text-amber-400' :
              'bg-indigo-400/10 text-indigo-400'
            }`}>{icon}</div>
            <p className="text-2xl font-bold text-slate-100">{value}</p>
            <p className="text-xs text-slate-500 mt-1">{label}</p>
          </div>
        ))}
      </div>

      {/* Table */}
      <div className="glass-card border border-white/8 overflow-hidden">
        {loading ? (
          <div className="py-16 text-center text-slate-500">
            <div className="w-8 h-8 border-2 border-cyan-500/30 border-t-cyan-400 rounded-full animate-spin mx-auto mb-3" />
            Loading sessions...
          </div>
        ) : sessions.length === 0 ? (
          <div className="py-16 text-center text-slate-500">
            <History size={40} className="mx-auto mb-3 text-slate-600" />
            <p>No sessions recorded yet.</p>
            <p className="text-xs mt-1">Go to Live Monitor and start a session!</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-white/8 bg-white/2">
                  {['Session ID', 'Date & Time', 'Duration', 'Focus Score', 'Blinks', 'Distractions', 'Alerts', ''].map(h => (
                    <th key={h} className="px-4 py-3 text-[10px] text-slate-500 uppercase tracking-widest font-semibold">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sessions.map(session => (
                  <SessionRow
                    key={session.session_id}
                    session={session}
                    onExpand={toggleExpand}
                    expanded={expanded === session.session_id}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
