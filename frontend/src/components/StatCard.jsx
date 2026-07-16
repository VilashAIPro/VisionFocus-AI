import { motion } from 'framer-motion'

export default function StatCard({ icon, label, value, unit = '', color = 'cyan', trend }) {
  const colors = {
    cyan:    { text: 'text-cyan-400',    bg: 'bg-cyan-400/10',    border: 'border-cyan-500/20' },
    emerald: { text: 'text-emerald-400', bg: 'bg-emerald-400/10', border: 'border-emerald-500/20' },
    amber:   { text: 'text-amber-400',   bg: 'bg-amber-400/10',   border: 'border-amber-500/20' },
    rose:    { text: 'text-rose-400',    bg: 'bg-rose-400/10',    border: 'border-rose-500/20' },
    indigo:  { text: 'text-indigo-400',  bg: 'bg-indigo-400/10',  border: 'border-indigo-500/20' },
  }
  const c = colors[color] || colors.cyan

  return (
    <motion.div
      className={`glass-card p-5 border ${c.border} hover:border-opacity-50 transition-all duration-300 group`}
      whileHover={{ scale: 1.02, y: -2 }}
      transition={{ type: 'spring', stiffness: 300, damping: 20 }}
    >
      {/* Icon */}
      <div className={`w-10 h-10 rounded-xl ${c.bg} flex items-center justify-center mb-3 group-hover:scale-110 transition-transform duration-300`}>
        <span className={c.text}>{icon}</span>
      </div>

      {/* Value */}
      <motion.div
        key={value}
        initial={{ opacity: 0.6, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className={`text-3xl font-black ${c.text} leading-none`}
      >
        {value}
        {unit && <span className="text-base font-medium text-slate-400 ml-1">{unit}</span>}
      </motion.div>

      {/* Label */}
      <p className="text-xs text-slate-500 mt-1.5 font-medium">{label}</p>

      {/* Trend */}
      {trend !== undefined && (
        <p className={`text-[10px] mt-1 ${trend >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
          {trend >= 0 ? '▲' : '▼'} {Math.abs(trend)}% vs last session
        </p>
      )}
    </motion.div>
  )
}
