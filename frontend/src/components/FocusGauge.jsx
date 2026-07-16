import { motion } from 'framer-motion'

const SIZE = 200
const STROKE = 14
const RADIUS = (SIZE - STROKE) / 2
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

function getColor(score) {
  if (score >= 75) return { stroke: '#34d399', glow: 'glow-green', label: 'Focused' }
  if (score >= 50) return { stroke: '#fbbf24', glow: 'glow-amber', label: 'Distracted' }
  return { stroke: '#fb7185', glow: 'glow-red', label: 'Away' }
}

export default function FocusGauge({ score = 0, status = 'Idle', animated = true }) {
  const clamped = Math.max(0, Math.min(100, score))
  const offset = CIRCUMFERENCE - (clamped / 100) * CIRCUMFERENCE
  const { stroke, glow, label } = getColor(clamped)

  return (
    <div className="flex flex-col items-center gap-4">
      <div className={`relative rounded-full p-3 ${glow} transition-all duration-700`}>
        <svg width={SIZE} height={SIZE} style={{ transform: 'rotate(-90deg)' }}>
          {/* Track */}
          <circle
            cx={SIZE / 2}
            cy={SIZE / 2}
            r={RADIUS}
            fill="none"
            strokeWidth={STROKE}
            stroke="rgba(34,211,238,0.1)"
          />
          {/* Animated fill */}
          <motion.circle
            cx={SIZE / 2}
            cy={SIZE / 2}
            r={RADIUS}
            fill="none"
            strokeWidth={STROKE}
            stroke={stroke}
            strokeLinecap="round"
            strokeDasharray={CIRCUMFERENCE}
            animate={{ strokeDashoffset: offset }}
            transition={{ duration: 0.8, ease: 'easeInOut' }}
            style={{ filter: `drop-shadow(0 0 6px ${stroke}88)` }}
          />
        </svg>

        {/* Center text */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <motion.span
            key={Math.round(clamped)}
            initial={{ scale: 0.9, opacity: 0.5 }}
            animate={{ scale: 1, opacity: 1 }}
            className="text-4xl font-black text-slate-100 leading-none"
          >
            {Math.round(clamped)}
          </motion.span>
          <span className="text-xs text-slate-400 mt-1 font-medium">%</span>
        </div>
      </div>

      {/* Status pill */}
      <div className="flex items-center gap-2 px-4 py-2 rounded-full border glass-card">
        <span
          className="status-dot"
          style={{
            background: stroke,
            boxShadow: `0 0 8px ${stroke}`,
            animation: 'pulse-dot 2s infinite',
          }}
        />
        <span className="text-sm font-semibold" style={{ color: stroke }}>
          {status || label}
        </span>
      </div>
    </div>
  )
}
