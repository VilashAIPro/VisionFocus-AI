import { Routes, Route, NavLink } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import { Eye, LayoutDashboard, History, Zap } from 'lucide-react'
import LiveMonitor from './pages/LiveMonitor'
import SessionHistory from './pages/SessionHistory'

export default function App() {
  return (
    <div className="min-h-screen bg-navy-900 bg-grid text-slate-100">
      {/* Ambient background glows */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-[-20%] left-[-10%] w-[600px] h-[600px] rounded-full bg-cyan-500/5 blur-[120px]" />
        <div className="absolute bottom-[-20%] right-[-10%] w-[500px] h-[500px] rounded-full bg-indigo-500/5 blur-[120px]" />
        <div className="absolute top-[40%] left-[50%] w-[300px] h-[300px] rounded-full bg-emerald-500/3 blur-[80px]" />
      </div>

      {/* ── Navbar ── */}
      <nav className="relative z-50 border-b border-white/5 bg-navy-900/80 backdrop-blur-xl sticky top-0">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          {/* Logo */}
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 to-cyan-600 flex items-center justify-center shadow-lg shadow-cyan-500/30">
              <Eye size={18} className="text-navy-900" />
            </div>
            <div>
              <h1 className="text-base font-bold gradient-text leading-none">VisionFocus AI</h1>
              <p className="text-[10px] text-slate-500 mt-0.5">Eye Movement & Focus Tracker</p>
            </div>
          </div>

          {/* Nav links */}
          <div className="flex items-center gap-2">
            <NavLink
              to="/"
              end
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            >
              <span className="flex items-center gap-2">
                <LayoutDashboard size={14} />
                Live Monitor
              </span>
            </NavLink>
            <NavLink
              to="/history"
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            >
              <span className="flex items-center gap-2">
                <History size={14} />
                Session History
              </span>
            </NavLink>
          </div>

          {/* Status badge */}
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-cyan-500/20 bg-cyan-500/5">
            <Zap size={12} className="text-cyan-400" />
            <span className="text-xs text-cyan-300 font-medium">AI Powered</span>
          </div>
        </div>
      </nav>

      {/* ── Pages ── */}
      <main className="relative z-10 max-w-7xl mx-auto px-6 py-8">
        <Routes>
          <Route path="/" element={<LiveMonitor />} />
          <Route path="/history" element={<SessionHistory />} />
        </Routes>
      </main>

      {/* Toast notifications */}
      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: '#0a1628',
            border: '1px solid rgba(34,211,238,0.2)',
            color: '#e2e8f0',
            borderRadius: '12px',
            fontSize: '13px',
          },
        }}
      />
    </div>
  )
}
